"""A thin Plotly client: chartir to a Plotly figure dict."""

from __future__ import annotations

import datetime
import math
import re
from typing import TYPE_CHECKING, Any

from chartbridge.client import ChartClient, Unsupported

if TYPE_CHECKING:
    from collections.abc import Sequence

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
#: `ir.Line.step` -> Plotly line shape.
SHAPES = {"pre": "vh", "mid": "hvh", "post": "hv"}
#: `ir.Axis.time_unit` -> Plotly `xperiod`: months as "M<n>", else milliseconds.
XPERIODS = {
    "year": "M12",
    "quarter": "M3",
    "month": "M1",
    "week": 7 * 86_400_000,
    "day": 86_400_000,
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
        if style.get("step") is not None:
            trace["line"]["shape"] = SHAPES[style["step"]]
        marker = style.get("marker")
        if marker is not None:
            if marker not in SYMBOLS:
                raise Unsupported(f"PlotlyChart cannot show marker {marker!r}")
            trace["mode"] = "lines+markers"
            trace["marker"] = {"symbol": SYMBOLS[marker], "color": style.get("color")}
        self._add(trace, style)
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
        self._add(trace, style)
        return self

    def area(self, x: Any, height: Any, **style: Any) -> Self:
        """Add a filled scatter trace; a bottom edge not at 0 gets its own trace."""
        bottom = list(style.get("bottom", [0.0] * len(height)))
        top = [b + h for b, h in zip(bottom, height, strict=True)]
        trace = self._area_trace(x, top, style)
        if any(b != 0 for b in bottom):
            edge = {"type": "scatter", "mode": "lines", "x": _values(x), "y": bottom}
            edge.update(line={"width": 0}, showlegend=False, hoverinfo="skip")
            self._add(edge, {**style, "label": None})
            trace["fill"] = "tonexty"
        else:
            trace["fill"] = "tozeroy"
        self._add(trace, style)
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
        self._add(trace, style)
        return self

    def errorbar(self, x: Any, y: Any, **style: Any) -> Self:
        """Add error bars as a trace with hidden markers at the centres."""
        trace = {"type": "scatter", "mode": "markers", "x": _values(x), "y": list(y)}
        trace["marker"] = {"opacity": 0}
        trace.update(_error_dicts(style))
        self._add(trace, style)
        return self

    def with_errors(self, parts: list[tuple[str, Any]]) -> Self:
        """Add the mark, then put the error bars on its trace."""
        (host, call), (_, errors) = parts
        getattr(self, host)(**call)
        self._traces[-1].update(_error_dicts(errors))
        return self

    def rule(self, x: Any, x2: Any, y: Any, y2: Any, **style: Any) -> Self:
        """Add a line shape to the layout."""
        dash = DASHES.get(style.get("linestyle", "-"), "solid")
        shape = self._shape("line", x, x2, y, y2, style)
        shape["line"] = {
            "color": _rgba(style.get("color", "#000000"), style.get("alpha")),
            "width": round(style.get("linewidth", 1.5) * PX_PER_PT, 3),
            "dash": dash,
        }
        return self

    def rect(self, x: Any, x2: Any, y: Any, y2: Any, **style: Any) -> Self:
        """Add a rectangle shape to the layout."""
        shape = self._shape("rect", x, x2, y, y2, style)
        color = style.get("color")
        shape["fillcolor"] = (
            _rgba(color, style.get("alpha")) if color else "rgba(0,0,0,0)"
        )
        edge = style.get("edgecolor")
        width = style.get("linewidth", 1.0) if edge else 0
        line: dict[str, Any] = {"width": round(width * PX_PER_PT, 3)}
        shape["line"] = line
        if edge:
            line["color"] = _rgba(edge[:7], int(edge[7:9], 16) / 255)
        return self

    def text(self, x: Any, y: Any, text: str, **style: Any) -> Self:
        """Add an annotation to the layout; an arrow points to (arrow_x, arrow_y)."""
        color = style.get("color", "#000000ff")
        note: dict[str, Any] = {
            "text": text,
            "xref": _ref("x", style.get("xref", "data")),
            "yref": _ref(self._yid(style), style.get("yref", "data")),
            "font": {
                "color": _rgba(color[:7], int(color[7:9], 16) / 255),
                "size": round(style.get("fontsize", 10.0) * PX_PER_PT, 3),
            },
            "xanchor": style.get("ha", "left"),
            "yanchor": VANCHORS.get(style.get("va", "baseline"), "bottom"),
            "textangle": -style.get("rotation", 0.0),
            "showarrow": False,
        }
        if style.get("arrowstyle"):
            note.update(x=_value(style["arrow_x"]), y=_value(style["arrow_y"]))
            note.update(ax=_value(x), ay=_value(y), axref="x", ayref=self._yid(style))
            note.update(showarrow=True, arrowcolor=style.get("arrowcolor"))
        else:
            note.update(x=_value(x), y=_value(y))
        self._layout.setdefault("annotations", []).append(note)
        return self

    def _yid(self, style: dict[str, Any]) -> str:
        return "y" if style.get("yaxis", "y") == "y" else self._twin()

    def _shape(
        self, kind: str, x: Any, x2: Any, y: Any, y2: Any, style: dict[str, Any]
    ) -> dict[str, Any]:
        shape: dict[str, Any] = {
            "type": kind,
            "xref": _ref("x", style.get("xref", "data")),
            "yref": _ref(self._yid(style), style.get("yref", "data")),
            "x0": _value(x),
            "x1": _value(x2),
            "y0": _value(y),
            "y1": _value(y2),
            "layer": "above" if style.get("zorder", 2.0) >= 2 else "below",
        }
        if style.get("label") is not None:
            shape.update(showlegend=True, name=style["label"])
        self._layout.setdefault("shapes", []).append(shape)
        return shape

    def box(self, x: Any, **style: Any) -> Self:
        """Add a box trace from the numbers, and the outliers as markers."""
        horizontal = style.get("orient", "vertical") == "horizontal"
        trace: dict[str, Any] = {
            "type": "box",
            "y" if horizontal else "x": _values(x),
            "q1": list(style["q1"]),
            "median": list(style["median"]),
            "q3": list(style["q3"]),
            "lowerfence": list(style["lowerfence"]),
            "upperfence": list(style["upperfence"]),
            "line": {"color": style.get("color", "#000000")},
            "fillcolor": _hex_rgba(style["facecolor"])
            if style.get("facecolor")
            else "rgba(0, 0, 0, 0)",
            "boxpoints": False,
        }
        if horizontal:
            trace["orientation"] = "h"
        if style.get("mean"):
            trace["mean"] = list(style["mean"])
        self._add(trace, style)
        outliers = style.get("outliers") or ()
        if any(outliers):
            at = [p for p, values in zip(x, outliers, strict=True) for _ in values]
            values = [v for row in outliers for v in row]
            points = {"type": "scatter", "mode": "markers"}
            points.update(
                {"x": values, "y": at} if horizontal else {"x": at, "y": values}
            )
            points["marker"] = {
                "color": style.get("color", "#000000"),
                "symbol": "circle-open",
            }
            self._add(points, {**style, "label": None})
        return self

    def heatmap(self, x: Any, y: Any, values: Any, **style: Any) -> Self:
        """Add a heatmap trace; classes become a colour scale with steps."""
        scale = style.get("scale")
        if scale is None:
            raise Unsupported("PlotlyChart needs the colour scale of a heatmap")
        domain, colors = list(scale["domain"]), [_hex_rgba(c) for c in scale["range"]]
        if scale["type"] == "threshold":
            low, high = domain[0], domain[-1]
            stops = [(d - low) / (high - low) for d in domain]
            colorscale = [
                [round(t, 9), color]
                for i, color in enumerate(colors)
                for t in (stops[i], stops[i + 1])
            ]
        else:
            low, high = domain
            n = len(colors) - 1
            colorscale = [[round(i / n, 9), color] for i, color in enumerate(colors)]
        trace = {
            "type": "heatmap",
            "x": _values(x),
            "y": _values(y),
            "z": [list(row) for row in values],
            "colorscale": colorscale,
            "zmin": low,
            "zmax": high,
        }
        self._add(trace, style)
        return self

    def pie(self, parts: list[tuple[str, Any]]) -> Self:
        """Add a pie trace over the whole plot area, and hide the axes."""
        arcs = [call for _, call in parts]
        first = arcs[0]
        clockwise = len(arcs) > 1 and abs(arcs[1]["theta2"] - first["theta"]) < 1e-9
        start = first["theta2"] if clockwise else first["theta"]
        trace = {
            "type": "pie",
            "values": [round((a["theta2"] - a["theta"]) / 360, 9) for a in arcs],
            "labels": [a["label"] or "" for a in arcs],
            "marker": {"colors": [_rgba(a["color"], a["alpha"]) for a in arcs]},
            "hole": round(first.get("inner_radius", 0.0) / first["radius"], 9),
            "sort": False,
            "direction": "clockwise" if clockwise else "counterclockwise",
            "rotation": round((90 - start + 180) % 360 - 180, 9),  # 0 is 12 o'clock
            "textinfo": "none",
        }
        self._traces.append(trace)
        for axis in ("xaxis", "yaxis"):
            self._layout.setdefault(axis, {})["visible"] = False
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
                self._add(trace, call)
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

    def set_ylabel(self, label: str, yaxis: str = "y") -> Self:
        """Set `layout.yaxis.title.text`, or `layout.yaxis2` for the twin."""
        key = "yaxis" + self._yid({"yaxis": yaxis})[1:]
        self._layout.setdefault(key, {}).setdefault("title", {})["text"] = label
        return self

    def set_xlim(self, left: Any, right: Any) -> Self:
        """Set `layout.xaxis.range`; on a category axis, in positions."""
        axis = self._layout.setdefault("xaxis", {})
        axis["range"] = _range(axis, _values([left, right]))
        return self

    def set_ylim(self, bottom: Any, top: Any, yaxis: str = "y") -> Self:
        """Set `layout.yaxis.range`, or `layout.yaxis2` for the twin."""
        axis = self._axis(yaxis)
        axis["range"] = _range(axis, [bottom, top])
        return self

    def set_xtimeunit(self, unit: str) -> Self:
        """Set `xperiod` on the traces of the marks, aligned at the period start."""
        if unit not in XPERIODS:
            raise Unsupported(f"PlotlyChart cannot show {unit!r} periods")
        for trace in self._traces:
            if trace.get("type") in ("scatter", "bar") and "x" in trace:
                trace.update(xperiod=XPERIODS[unit], xperiodalignment="start")
        return self

    def set_xscale(self, value: str) -> Self:
        """Set `layout.xaxis.type`: Plotly knows "log" only."""
        self._layout.setdefault("xaxis", {})["type"] = _scale(value)
        return self

    def set_yscale(self, value: str, yaxis: str = "y") -> Self:
        """Set `layout.yaxis.type`: Plotly knows "log" only."""
        self._axis(yaxis)["type"] = _scale(value)
        return self

    def set_xformat(self, template: str) -> Self:
        """Set `tickformat` (d3 follows Python's format spec), prefix and suffix."""
        self._layout.setdefault("xaxis", {}).update(_tickformat(template))
        return self

    def set_yformat(self, template: str, yaxis: str = "y") -> Self:
        """Set `tickformat` (d3 follows Python's format spec), prefix and suffix."""
        self._axis(yaxis).update(_tickformat(template))
        return self

    def set_xticks(self, ticks: Sequence[float], labels: Sequence[str]) -> Self:
        """Set `tickvals` and `ticktext`."""
        axis = self._layout.setdefault("xaxis", {})
        axis.update(tickvals=list(ticks), ticktext=list(labels))
        return self

    def set_yticks(
        self, ticks: Sequence[float], labels: Sequence[str], yaxis: str = "y"
    ) -> Self:
        """Set `tickvals` and `ticktext`."""
        self._axis(yaxis).update(tickvals=list(ticks), ticktext=list(labels))
        return self

    def _axis(self, yaxis: str) -> dict[str, Any]:
        """Return the layout dict of a y axis: `yaxis`, or `yaxis2` for the twin."""
        return self._layout.setdefault("yaxis" + self._yid({"yaxis": yaxis})[1:], {})

    def legend(self, labels: Sequence[str] = ()) -> Self:
        """Show the legend; with labels, only those, ranked in their order."""
        self._layout["showlegend"] = True
        shown = [t for t in self._traces if "name" in t and t.get("showlegend", True)]
        if labels and list(labels) != [t["name"] for t in shown]:
            rank = {name: i for i, name in reversed(list(enumerate(labels, 1)))}
            for trace in shown:
                if trace["name"] in rank:
                    trace["legendrank"] = rank[trace["name"]]
                else:
                    trace["showlegend"] = False
        return self

    def to_figure(self) -> Any:
        """Return a `plotly.graph_objects.Figure`, validated by Plotly."""
        import plotly.graph_objects as go

        return go.Figure(self.to_config())

    def show(self) -> None:
        """Show the figure with Plotly."""
        self.to_figure().show()

    def _add(self, trace: dict[str, Any], style: dict[str, Any]) -> None:
        label = style.get("label")
        if label is None:
            trace["showlegend"] = False
        else:
            trace["name"] = label
        if style.get("yaxis", "y") != "y":
            trace["yaxis"] = self._twin()
        self._traces.append(trace)

    def _twin(self) -> str:
        """Return the ID of the twin y axis, overlaid on the right."""
        self._layout.setdefault("yaxis2", {}).update(overlaying="y", side="right")
        return "y2"

    def _config(self) -> dict[str, Any]:
        return {"data": [dict(t) for t in self._traces], "layout": dict(self._layout)}

    def _data(self) -> None:
        return None


#: matplotlib vertical alignment -> Plotly `yanchor`.
VANCHORS = {"top": "top", "center": "middle", "bottom": "bottom", "baseline": "bottom"}


def _ref(axis: str, ref: str) -> str:
    return axis if ref == "data" else f"{axis} domain"


def _value(value: Any) -> Any:
    return value.isoformat() if isinstance(value, datetime.datetime) else value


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


def _scale(value: str) -> str:
    if value != "log":
        raise Unsupported(f"PlotlyChart cannot show a {value!r} axis")
    return "log"


def _range(axis: dict[str, Any], ends: list[Any]) -> list[Any]:
    """Return a Plotly range: a log axis takes the exponents (base 10) of the ends."""
    if axis.get("type") == "log":
        return [round(math.log10(end), 9) for end in ends]
    return ends


def _tickformat(template: str) -> dict[str, str]:
    """Return Plotly's tickformat, tickprefix and ticksuffix of "{x:SPEC}" in text."""
    match = re.fullmatch(r"(.*?)\{x:([^{}]*)\}(.*)", template)
    if match is None:
        raise Unsupported(f"PlotlyChart cannot show tick labels like {template!r}")
    prefix, spec, suffix = match.groups()
    found = {"tickformat": spec}
    if prefix:
        found["tickprefix"] = prefix
    if suffix:
        found["ticksuffix"] = suffix
    return found


def _hex_rgba(color: str) -> str:
    """Return "#rrggbbaa" as Plotly's "rgba(r, g, b, a)"."""
    return _rgba(color[:7], int(color[7:9] or "ff", 16) / 255)


def _rgba(color: str, alpha: float | None) -> str:
    red, green, blue = (int(color[i : i + 2], 16) for i in (1, 3, 5))
    return f"rgba({red}, {green}, {blue}, {1.0 if alpha is None else alpha:g})"


def _values(values: Any) -> list[Any]:
    return [v.isoformat() if isinstance(v, datetime.datetime) else v for v in values]
