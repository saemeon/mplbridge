"""A thin Plotly client: plotir to a Plotly figure dict."""

from __future__ import annotations

import datetime
from typing import TYPE_CHECKING, Any

from plotbridge.client import ChartClient, Unsupported

if TYPE_CHECKING:
    from typing_extensions import Self

__all__ = ["PlotlyChart"]

#: matplotlib line style -> Plotly dash.
DASHES = {"-": "solid", "--": "dash", ":": "dot", "-.": "dashdot"}
#: matplotlib marker -> Plotly marker symbol.
SYMBOLS = {
    "o": "circle",
    "s": "square",
    "D": "diamond",
    "^": "triangle-up",
    "v": "triangle-down",
    "+": "cross",
}
#: Points to CSS pixels.
PX_PER_PT = 96 / 72


class PlotlyChart(ChartClient):
    """Build a Plotly figure dict: `to_config()` is what `go.Figure.to_dict()` gives.

    The data is inside the config (in the traces), so `to_data()` is None.
    """

    def __init__(self) -> None:
        super().__init__()
        self._traces: list[dict[str, Any]] = []
        self._layout: dict[str, Any] = {}

    def line(self, x: Any, y: Any, **style: Any) -> Self:
        """Add a scatter trace with lines; see `Target.line`."""
        linestyle = style.get("linestyle", "-")
        if linestyle not in DASHES:
            raise Unsupported(f"PlotlyChart cannot show line style {linestyle!r}")
        trace: dict[str, Any] = {
            "type": "scatter",
            "mode": "lines",
            "x": _values(x),
            "y": list(y),
            "line": {
                "color": style.get("color"),
                "width": round(style.get("linewidth", 1.5) * PX_PER_PT, 3),
                "dash": DASHES[linestyle],
            },
        }
        marker = style.get("marker")
        if marker is not None:
            if marker not in SYMBOLS:
                raise Unsupported(f"PlotlyChart cannot show marker {marker!r}")
            trace["mode"] = "lines+markers"
            trace["marker"] = {"symbol": SYMBOLS[marker], "color": style.get("color")}
        self._add(trace, style.get("label"))
        return self

    def bar(self, x: Any, height: Any, **style: Any) -> Self:
        """Add a bar trace; see `Target.bar`."""
        trace: dict[str, Any] = {
            "type": "bar",
            "x": _values(x),
            "y": list(height),
            "marker": {"color": style.get("color")},
        }
        bottom = style.get("bottom")
        if bottom is not None and any(b != 0 for b in bottom):
            trace["base"] = list(bottom)
        if style.get("orient", "vertical") == "horizontal":
            trace["orientation"] = "h"
            trace["x"], trace["y"] = trace["y"], trace["x"]
        self._add(trace, style.get("label"))
        return self

    def area(self, x: Any, height: Any, **style: Any) -> Self:
        """Add a filled scatter trace; a bottom edge not at 0 gets its own trace."""
        bottom = list(style.get("bottom", [0.0] * len(height)))
        top = [b + h for b, h in zip(bottom, height, strict=True)]
        trace = self._area_trace(x, top, style)
        if any(b != 0 for b in bottom):
            edge = {"type": "scatter", "mode": "lines", "x": _values(x), "y": bottom}
            edge.update(line={"width": 0}, showlegend=False, hoverinfo="skip")
            self._traces.append(edge)
            trace["fill"] = "tonexty"
        else:
            trace["fill"] = "tozeroy"
        self._add(trace, style.get("label"))
        return self

    def point(self, x: Any, y: Any, **style: Any) -> Self:
        """Add a scatter trace with markers; sizes become diameters in pixels."""
        marker_code = style.get("marker", "o")
        if marker_code not in SYMBOLS:
            raise Unsupported(f"PlotlyChart cannot show marker {marker_code!r}")
        sizes = style.get("sizes") or [style.get("size", 36.0)]
        diameters = [round(s**0.5 * PX_PER_PT, 3) for s in sizes]
        colors = style.get("colors") or ()
        marker: dict[str, Any] = {
            "symbol": SYMBOLS[marker_code],
            "size": diameters if len(diameters) > 1 else diameters[0],
            "color": [_rgba(c[:7], int(c[7:9], 16) / 255) for c in colors]
            if colors
            else _rgba(style.get("color", "#000000"), style.get("alpha")),
        }
        trace = {"type": "scatter", "mode": "markers", "x": _values(x), "y": _values(y)}
        trace["marker"] = marker
        self._add(trace, style.get("label"))
        return self

    def errorbar(self, x: Any, y: Any, **style: Any) -> Self:
        """Add error bars as a trace with hidden markers at the centres."""
        trace = {"type": "scatter", "mode": "markers", "x": _values(x), "y": list(y)}
        trace["marker"] = {"opacity": 0}
        trace.update(_error_dicts(style))
        self._add(trace, style.get("label"))
        return self

    def with_errors(self, parts: list[tuple[str, Any]]) -> Self:
        """Add the mark, then put the error bars on its trace."""
        (host, call), (_, errors) = parts
        getattr(self, host)(**call)
        self._traces[-1].update(_error_dicts(errors))
        return self

    def stack(self, parts: list[tuple[str, Any]]) -> Self:
        """Add bars that Plotly stacks (`barmode="relative"`), or stacked areas."""
        methods = {_host(part) for part in parts}
        if methods == {"bar"}:
            for part in parts:
                self._draw(part)
            self._layout["barmode"] = "relative"
        elif methods == {"area"} and all(method == "area" for method, _ in parts):
            group = f"stack{len(self._traces)}"
            for _, call in parts:
                trace = self._area_trace(call["x"], list(call["height"]), call)
                trace["stackgroup"] = group
                self._add(trace, call.get("label"))
        else:
            raise Unsupported("PlotlyChart cannot stack these series")
        return self

    def dodge(self, parts: list[tuple[str, Any]]) -> Self:
        """Add bar traces that Plotly sets side by side (`barmode="group"`).

        Each trace gets the middle of its group as x, so Plotly places the bars.
        """
        hosts = [part if part[0] == "bar" else part[1][0] for part in parts]
        try:
            xs = zip(*(call["x"] for _, call in hosts), strict=True)
            middle = [sum(x) / len(x) for x in xs]
        except TypeError as error:  # names or dates have no middle
            msg = "PlotlyChart cannot dodge bars without numeric x"
            raise Unsupported(msg) from error
        for part in parts:
            self._draw(part, x=middle)
        self._layout["barmode"] = "group"
        return self

    def _draw(self, part: tuple[str, Any], **override: Any) -> None:
        method, call = part
        if method == "with_errors":
            (host, host_call), errors = call
            self.with_errors([(host, {**host_call, **override}), errors])
        else:
            getattr(self, method)(**{**call, **override})

    def _area_trace(
        self, x: Any, y: list[float], style: dict[str, Any]
    ) -> dict[str, Any]:
        trace: dict[str, Any] = {
            "type": "scatter",
            "mode": "lines",
            "x": _values(x),
            "y": y,
            "line": {
                "width": 0,
                "shape": "hv" if style.get("step") == "post" else "linear",
            },
            "fillcolor": _rgba(style.get("color", "#000000"), style.get("alpha")),
        }
        return trace

    def set_title(self, title: str) -> Self:
        """Set `layout.title.text`."""
        self._layout.setdefault("title", {})["text"] = title
        return self

    def set_xlabel(self, label: str) -> Self:
        """Set `layout.xaxis.title.text`."""
        self._layout.setdefault("xaxis", {}).setdefault("title", {})["text"] = label
        return self

    def set_ylabel(self, label: str) -> Self:
        """Set `layout.yaxis.title.text`."""
        self._layout.setdefault("yaxis", {}).setdefault("title", {})["text"] = label
        return self

    def set_xlim(self, left: Any, right: Any) -> Self:
        """Set `layout.xaxis.range`; on a category axis, in positions."""
        self._layout.setdefault("xaxis", {})["range"] = _values([left, right])
        return self

    def set_ylim(self, bottom: Any, top: Any) -> Self:
        """Set `layout.yaxis.range`."""
        self._layout.setdefault("yaxis", {})["range"] = [bottom, top]
        return self

    def legend(self) -> Self:
        """Show the legend."""
        self._layout["showlegend"] = True
        return self

    def to_figure(self) -> Any:
        """Return a `plotly.graph_objects.Figure`, validated by Plotly."""
        import plotly.graph_objects as go

        return go.Figure(self.to_config())

    def show(self) -> None:
        """Show the figure with Plotly."""
        self.to_figure().show()

    def _add(self, trace: dict[str, Any], label: str | None) -> None:
        if label is None:
            trace["showlegend"] = False
        else:
            trace["name"] = label
        self._traces.append(trace)

    def _config(self) -> dict[str, Any]:
        return {"data": [dict(t) for t in self._traces], "layout": dict(self._layout)}

    def _data(self) -> None:
        return None


def _host(part: tuple[str, Any]) -> str:
    method, call = part
    return call[0][0] if method == "with_errors" else method


def _error_dicts(errors: dict[str, Any]) -> dict[str, Any]:
    """Return Plotly's `error_x` and `error_y` for an `ir.ErrorBar`'s arguments."""
    dicts: dict[str, Any] = {}
    color = errors.get("color", "#000000ff")
    style = {
        "color": _rgba(color[:7], int(color[7:9] or "ff", 16) / 255),
        "thickness": round(errors.get("linewidth", 1.5) * PX_PER_PT, 3),
        "width": round(errors.get("capsize", 0.0) * PX_PER_PT, 3),
    }
    for axis in ("x", "y"):
        low, high = errors.get(f"{axis}low"), errors.get(f"{axis}high")
        if low and high:
            centre = errors[axis]
            dicts[f"error_{axis}"] = {
                "type": "data",
                "symmetric": False,
                "array": [h - c for c, h in zip(centre, high, strict=True)],
                "arrayminus": [c - lo for c, lo in zip(centre, low, strict=True)],
                **style,
            }
    return dicts


def _rgba(color: str, alpha: float | None) -> str:
    red, green, blue = (int(color[i : i + 2], 16) for i in (1, 3, 5))
    return f"rgba({red}, {green}, {blue}, {1.0 if alpha is None else alpha:g})"


def _values(values: Any) -> list[Any]:
    return [v.isoformat() if isinstance(v, datetime.datetime) else v for v in values]
