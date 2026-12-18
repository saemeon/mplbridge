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

    def stack(self, bars: list[dict[str, Any]]) -> Self:
        """Add bar traces that Plotly stacks (`barmode="relative"`)."""
        for call in bars:
            self.bar(**call)
        self._layout["barmode"] = "relative"
        return self

    def dodge(self, bars: list[dict[str, Any]]) -> Self:
        """Add bar traces that Plotly sets side by side (`barmode="group"`).

        Each trace gets the middle of its group as x, so Plotly places the bars.
        """
        try:
            middle = [
                sum(xs) / len(xs) for xs in zip(*(c["x"] for c in bars), strict=True)
            ]
        except TypeError as error:  # names or dates have no middle
            raise Unsupported(
                "PlotlyChart cannot dodge bars without numeric x"
            ) from error
        for call in bars:
            self.bar(**{**call, "x": middle})
        self._layout["barmode"] = "group"
        return self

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


def _values(values: Any) -> list[Any]:
    return [v.isoformat() if isinstance(v, datetime.datetime) else v for v in values]
