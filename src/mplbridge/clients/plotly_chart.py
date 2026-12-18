"""A thin Plotly client: chartir to a Plotly figure dict."""

from __future__ import annotations

import dataclasses
import datetime
import math
import re
from typing import TYPE_CHECKING, Any

from mplbridge import ir
from mplbridge.client import ChartClient, Unsupported

if TYPE_CHECKING:
    from collections.abc import Sequence

    from typing_extensions import Self

__all__ = ["PlotlyChart"]

#: `ir.Dash` name -> Plotly dash.
DASHES = {"solid": "solid", "dashed": "dash", "dotted": "dot", "dashdot": "dashdot"}
#: `ir.Point.shape` values Plotly draws under the same name.
SYMBOLS = (
    "circle",
    "square",
    "diamond",
    "diamond-tall",
    "triangle-up",
    "triangle-down",
    "triangle-left",
    "triangle-right",
    "cross",
    "cross-thin",
    "x",
    "x-thin",
    "pentagon",
    "hexagon",
    "star",
)
#: `ir.Line.interpolate` -> Plotly line shape.
SHAPES = {"linear": "linear", "step-before": "vh", "step": "hvh", "step-after": "hv"}
#: `ir.Axis.time_unit` -> Plotly `xperiod`: months as "M<n>", else milliseconds.
XPERIODS = {
    "year": "M12",
    "quarter": "M3",
    "month": "M1",
    "week": 7 * 86_400_000,
    "day": 86_400_000,
}
#: `ir.Text.baseline` -> Plotly `yanchor`.
VANCHORS = {
    "top": "top",
    "middle": "middle",
    "bottom": "bottom",
    "alphabetic": "bottom",
}
#: strftime codes that d3's time format reads the same way.
TIME_CODES = frozenset("aAbBdfHIjmMpSUwWyYGuV")
#: Points to CSS pixels.
PX_PER_PT = 96 / 72


class PlotlyChart(ChartClient):
    """Build a Plotly figure dict: `to_config()` is what `go.Figure.to_dict()` gives.

    The data is inside the config (in the traces), so `to_data()` is None. The
    axis IDs of chartir ("x", "y2", ...) are Plotly's own.
    """

    def __init__(self) -> None:
        super().__init__()
        self._traces: list[dict[str, Any]] = []
        self._layout: dict[str, Any] = {}

    def line(self, mark: ir.Line) -> Self:
        """Add a scatter trace with lines; see `Target.line`."""
        if mark.shape is not None and mark.shape not in SYMBOLS:
            raise Unsupported(f"PlotlyChart cannot show marker {mark.shape!r}")
        trace: dict[str, Any] = {
            "type": "scatter",
            "mode": "lines",
            "x": _values(mark.x),
            "y": _values(mark.y),
            "line": {
                "color": _hex_rgba(mark.color),
                "width": _px(mark.linewidth),
                "dash": _dash(mark.dash or "solid"),
            },
        }
        if mark.interpolate != "linear":
            trace["line"]["shape"] = SHAPES[mark.interpolate]
        if mark.shape is not None:
            trace["mode"] = "markers" if mark.dash is None else "lines+markers"
            symbol = mark.shape if mark.filled else f"{mark.shape}-open"
            trace["marker"] = {
                "symbol": symbol,
                "color": _hex_rgba(mark.markerfill or mark.color),
                "size": _px(mark.size**0.5),
            }
        self._add(trace, mark)
        return self

    def bar(self, mark: ir.Bar, x: Sequence[Any] | None = None) -> Self:
        """Add a bar trace; see `Target.bar`."""
        marker: dict[str, Any] = {
            "color": [_hex_rgba(c) for c in mark.colors]
            if mark.colors
            else _hex_rgba(mark.color)
        }
        if mark.pattern:
            marker["pattern"] = _pattern(mark)
        trace: dict[str, Any] = {
            "type": "bar",
            "x": _values(mark.x if x is None else x),
            "y": list(mark.height),
            "marker": marker,
        }
        if any(b != 0 for b in mark.bottom):
            trace["base"] = list(mark.bottom)
        if mark.orient == "horizontal":
            trace["orientation"] = "h"
            trace["x"], trace["y"] = trace["y"], trace["x"]
        self._add(trace, mark)
        return self

    def area(self, mark: ir.Area) -> Self:
        """Add a filled scatter trace; a bottom edge not at 0 gets its own trace."""
        if mark.orient == "horizontal":
            raise Unsupported("PlotlyChart shows vertical areas only")
        bottom = list(mark.bottom)
        top = [b + h for b, h in zip(bottom, mark.height, strict=True)]
        trace = _area_trace(mark, top)
        if any(b != 0 for b in bottom):
            edge = {"type": "scatter", "mode": "lines", "x": _values(mark.x)}
            edge.update(y=bottom, line={"width": 0}, showlegend=False, hoverinfo="skip")
            self._add(edge, dataclasses.replace(mark, label=None))
            trace["fill"] = "tonexty"
        else:
            trace["fill"] = "tozeroy"
        self._add(trace, mark)
        return self

    def point(self, mark: ir.Point) -> Self:
        """Add a scatter trace with markers; sizes become diameters in pixels."""
        if mark.shape not in SYMBOLS:
            raise Unsupported(f"PlotlyChart cannot show marker {mark.shape!r}")
        diameters = [_px(s**0.5) for s in (mark.sizes or (mark.size,))]
        marker: dict[str, Any] = {
            "symbol": mark.shape,
            "size": diameters if len(diameters) > 1 else diameters[0],
            "color": [_hex_rgba(c) for c in mark.colors]
            if mark.colors
            else _hex_rgba(mark.color),
        }
        trace = {
            "type": "scatter",
            "mode": "markers",
            "x": _values(mark.x),
            "y": _values(mark.y),
            "marker": marker,
        }
        self._add(trace, mark)
        return self

    def errorbar(self, mark: ir.ErrorBar) -> Self:
        """Add error bars as a trace with hidden markers at the centres."""
        trace = {
            "type": "scatter",
            "mode": "markers",
            "x": _values(mark.x),
            "y": _values(mark.y),
            "marker": {"opacity": 0},
        }
        trace.update(_error_dicts(mark))
        self._add(trace, mark)
        return self

    def with_errors(self, group: ir.Group, x: Sequence[Any] | None = None) -> Self:
        """Add the mark, then put the error bars on its trace."""
        host, errors = group.marks
        if not isinstance(errors, ir.ErrorBar) or isinstance(host, ir.Group):
            raise Unsupported("PlotlyChart attaches error bars to one mark only")
        if x is not None and isinstance(host, ir.Bar):
            self.bar(host, x=x)
        else:
            getattr(self, _method(host))(host)
        self._traces[-1].update(_error_dicts(errors))
        return self

    def rule(self, mark: ir.Rule) -> Self:
        """Add a line shape to the layout."""
        if mark.offset != (0.0, 0.0):
            raise Unsupported("PlotlyChart cannot shift a rule by points")
        shape = self._shape("line", mark)
        shape["line"] = {
            "color": _hex_rgba(mark.color),
            "width": _px(mark.linewidth),
            "dash": _dash(mark.dash),
        }
        return self

    def rect(self, mark: ir.Rect) -> Self:
        """Add a rectangle shape to the layout; shapes have no fill pattern."""
        if mark.pattern:
            raise Unsupported("PlotlyChart cannot fill a rectangle with a pattern")
        shape = self._shape("rect", mark)
        shape["fillcolor"] = _hex_rgba(mark.color or "#00000000")
        width = mark.linewidth if mark.edgecolor else 0
        line: dict[str, Any] = {"width": _px(width)}
        if mark.edgecolor:
            line["color"] = _hex_rgba(mark.edgecolor)
        shape["line"] = line
        return self

    def text(self, mark: ir.Text) -> Self:
        """Add an annotation to the layout; an arrow points to (arrow_x, arrow_y)."""
        note: dict[str, Any] = {
            "text": mark.text,
            "xref": _ref(mark.xaxis, mark.xref),
            "yref": _ref(self._axis_id(mark.yaxis), mark.yref),
            "font": {"color": _hex_rgba(mark.color), "size": _px(mark.fontsize)},
            "xanchor": mark.align,
            "yanchor": VANCHORS[mark.baseline],
            "textangle": -mark.rotation,
            "showarrow": False,
        }
        if mark.offset != (0.0, 0.0):
            note.update(xshift=_px(mark.offset[0]), yshift=_px(mark.offset[1]))
        if mark.arrow_x is not None:
            if mark.arrowtail != "none":
                raise Unsupported("PlotlyChart cannot show an arrow at the text")
            note.update(x=_value(mark.arrow_x), y=_value(mark.arrow_y))
            note.update(ax=_value(mark.x), ay=_value(mark.y))
            note.update(axref=mark.xaxis, ayref=self._axis_id(mark.yaxis))
            note.update(showarrow=True, arrowhead=0 if mark.arrowhead == "none" else 2)
            if mark.arrowcolor is not None:
                note["arrowcolor"] = _hex_rgba(mark.arrowcolor)
            if mark.arrowwidth is not None:
                note["arrowwidth"] = _px(mark.arrowwidth)
        else:
            note.update(x=_value(mark.x), y=_value(mark.y))
        self._layout.setdefault("annotations", []).append(note)
        return self

    def _shape(self, kind: str, mark: ir.Rule | ir.Rect) -> dict[str, Any]:
        shape: dict[str, Any] = {
            "type": kind,
            "xref": _ref(mark.xaxis, mark.xref),
            "yref": _ref(self._axis_id(mark.yaxis), mark.yref),
            "x0": _value(mark.x),
            "x1": _value(mark.x2),
            "y0": _value(mark.y),
            "y1": _value(mark.y2),
            "layer": "above" if mark.zorder >= 2 else "below",
        }
        if mark.label is not None:
            shape.update(showlegend=True, name=mark.label)
        self._layout.setdefault("shapes", []).append(shape)
        return shape

    def box(self, mark: ir.Box) -> Self:
        """Add a box trace from the numbers, and the outliers as markers."""
        horizontal = mark.orient == "horizontal"
        trace: dict[str, Any] = {
            "type": "box",
            "y" if horizontal else "x": _values(mark.x),
            "q1": list(mark.q1),
            "median": list(mark.median),
            "q3": list(mark.q3),
            "lowerfence": list(mark.lowerfence),
            "upperfence": list(mark.upperfence),
            "line": {"color": _hex_rgba(mark.edgecolor)},
            "fillcolor": _hex_rgba(mark.color or "#00000000"),
            "boxpoints": False,
        }
        if horizontal:
            trace["orientation"] = "h"
        if mark.mean:
            trace["mean"] = list(mark.mean)
        self._add(trace, mark)
        if any(mark.outliers):
            at = [p for p, row in zip(mark.x, mark.outliers, strict=True) for _ in row]
            values = [v for row in mark.outliers for v in row]
            points: dict[str, Any] = {"type": "scatter", "mode": "markers"}
            points.update(
                {"x": values, "y": at} if horizontal else {"x": at, "y": values}
            )
            points["marker"] = {
                "color": _hex_rgba(mark.edgecolor),
                "symbol": "circle-open",
            }
            self._add(points, dataclasses.replace(mark, label=None))
        return self

    def heatmap(self, mark: ir.Heatmap) -> Self:
        """Add a heatmap trace; classes become a colour scale with steps."""
        scale = mark.scale
        if scale is None:
            raise Unsupported("PlotlyChart needs the colour scale of a heatmap")
        domain, colors = list(scale.domain), [_hex_rgba(c) for c in scale.range]
        if scale.type == "threshold":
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
            "x": _values(mark.x),
            "y": _values(mark.y),
            "z": [list(row) for row in mark.values],
            "colorscale": colorscale,
            "zmin": low,
            "zmax": high,
        }
        self._add(trace, mark)
        return self

    def pie(self, group: ir.Group) -> Self:
        """Add a pie trace over the whole plot area, and hide the axes."""
        arcs = [m for m in group.marks if isinstance(m, ir.Arc)]
        if len(arcs) != len(group.marks):
            raise Unsupported("PlotlyChart shows a pie of arcs only")
        first = arcs[0]
        clockwise = len(arcs) > 1 and abs(arcs[1].theta2 - first.theta) < 1e-9
        start = first.theta2 if clockwise else first.theta
        trace = {
            "type": "pie",
            "values": [round((a.theta2 - a.theta) / 360, 9) for a in arcs],
            "labels": [a.label or "" for a in arcs],
            "marker": {"colors": [_hex_rgba(a.color) for a in arcs]},
            "hole": round(first.inner_radius / first.radius, 9),
            "sort": False,
            "direction": "clockwise" if clockwise else "counterclockwise",
            "rotation": round((90 - start + 180) % 360 - 180, 9),  # 0 is 12 o'clock
            "textinfo": "none",
        }
        self._traces.append(trace)
        for axis in ("xaxis", "yaxis"):
            self._layout.setdefault(axis, {})["visible"] = False
        return self

    def stack(self, group: ir.Group) -> Self:
        """Add bars that Plotly stacks (`barmode="relative"`), or stacked areas."""
        hosts = [_host(part) for part in group.marks]
        if all(isinstance(h, ir.Bar) for h in hosts):
            for part in group.marks:  # Plotly stacks itself: the bottoms go
                if isinstance(part, ir.Group):
                    self.with_errors(_on_zero(part))
                else:
                    self.bar(_on_zero(part))
            self._layout["barmode"] = "relative"
        elif all(isinstance(part, ir.Area) for part in group.marks):
            name = f"stack{len(self._traces)}"
            for area in group.marks:
                assert isinstance(area, ir.Area)
                trace = _area_trace(area, list(area.height))
                trace["stackgroup"] = name
                self._add(trace, area)
        else:
            raise Unsupported("PlotlyChart cannot stack these series")
        return self

    def dodge(self, group: ir.Group) -> Self:
        """Add bar traces that Plotly sets side by side (`barmode="group"`)."""
        for part in group.marks:
            if isinstance(part, ir.Group):
                self.with_errors(part)
            else:
                assert isinstance(part, ir.Bar)
                self.bar(part)
        self._layout["barmode"] = "group"
        return self

    def set_title(self, title: str) -> Self:
        """Set `layout.title.text`."""
        self._layout.setdefault("title", {})["text"] = title
        return self

    def set_xlabel(self, label: str, xaxis: str = "x") -> Self:
        """Set `layout.xaxis.title.text`, or the axis of another ID."""
        self._axis(xaxis).setdefault("title", {})["text"] = label
        return self

    def set_ylabel(self, label: str, yaxis: str = "y") -> Self:
        """Set `layout.yaxis.title.text`, or the axis of another ID."""
        self._axis(yaxis).setdefault("title", {})["text"] = label
        return self

    def set_xlim(
        self, left: Any, right: Any, xaxis: str = "x", auto: bool = False
    ) -> Self:
        """Set `layout.xaxis.range`; on a category axis, in positions."""
        axis = self._axis(xaxis)
        axis["range"] = _range(axis, _values([left, right]))
        return self

    def set_ylim(
        self, bottom: Any, top: Any, yaxis: str = "y", auto: bool = False
    ) -> Self:
        """Set `layout.yaxis.range`, or the range of another y axis."""
        axis = self._axis(yaxis)
        axis["range"] = _range(axis, _values([bottom, top]))
        return self

    def set_xtimeunit(self, unit: str, xaxis: str = "x") -> Self:
        """Set `xperiod` on the traces of the marks, aligned at the period start."""
        if unit not in XPERIODS:
            raise Unsupported(f"PlotlyChart cannot show {unit!r} periods")
        for trace in self._traces:
            on_axis = trace.get("xaxis", "x") == xaxis
            if on_axis and trace.get("type") in ("scatter", "bar") and "x" in trace:
                trace.update(xperiod=XPERIODS[unit], xperiodalignment="start")
        return self

    def set_xscale(self, value: str, xaxis: str = "x") -> Self:
        """Set `layout.xaxis.type`: Plotly knows "log" only."""
        self._axis(xaxis)["type"] = _scale(value)
        return self

    def set_yscale(self, value: str, yaxis: str = "y") -> Self:
        """Set `layout.yaxis.type`: Plotly knows "log" only."""
        self._axis(yaxis)["type"] = _scale(value)
        return self

    def set_xformat(
        self,
        template: str,
        xaxis: str = "x",
        *,
        factor: float = 1.0,
        auto: bool = False,
    ) -> Self:
        """Set `tickformat` (d3 follows Python's format spec), prefix and suffix.

        d3 cannot scale values, so a factor other than 1 is refused; automatic
        decimals keep the current choice. A template without an "{x:...}" field
        is a date format: d3's time format reads the common strftime codes the
        same way.
        """
        if factor != 1:
            raise Unsupported(f"PlotlyChart cannot scale tick labels by {factor:g}")
        self._axis(xaxis).update(_tickformat(template))
        return self

    def set_yformat(
        self,
        template: str,
        yaxis: str = "y",
        *,
        factor: float = 1.0,
        auto: bool = False,
    ) -> Self:
        """Set `tickformat`; see `set_xformat`."""
        if factor != 1:
            raise Unsupported(f"PlotlyChart cannot scale tick labels by {factor:g}")
        self._axis(yaxis).update(_tickformat(template))
        return self

    def set_xgrid(self, visible: bool, xaxis: str = "x") -> Self:
        """Set `showgrid`."""
        self._axis(xaxis)["showgrid"] = visible
        return self

    def set_xticklabels_visible(self, visible: bool, xaxis: str = "x") -> Self:
        """Set `showticklabels`."""
        self._axis(xaxis)["showticklabels"] = visible
        return self

    def set_xtickstep(self, step: float, xaxis: str = "x") -> Self:
        """Set `dtick`, with `tick0` at 0; a log axis is refused."""
        axis = self._axis(xaxis)
        if axis.get("type") == "log":
            raise Unsupported("PlotlyChart cannot set a tick step on a log axis")
        axis.update(tick0=0, dtick=step)
        return self

    def set_ygrid(self, visible: bool, yaxis: str = "y") -> Self:
        """Set `showgrid`."""
        self._axis(yaxis)["showgrid"] = visible
        return self

    def set_yticklabels_visible(self, visible: bool, yaxis: str = "y") -> Self:
        """Set `showticklabels`."""
        self._axis(yaxis)["showticklabels"] = visible
        return self

    def set_ytickstep(self, step: float, yaxis: str = "y") -> Self:
        """Set `dtick`, with `tick0` at 0; a log axis is refused."""
        axis = self._axis(yaxis)
        if axis.get("type") == "log":
            raise Unsupported("PlotlyChart cannot set a tick step on a log axis")
        axis.update(tick0=0, dtick=step)
        return self

    def set_xticks(
        self, ticks: Sequence[float], labels: Sequence[str], xaxis: str = "x"
    ) -> Self:
        """Set `tickvals` and `ticktext`."""
        self._axis(xaxis).update(tickvals=list(ticks), ticktext=list(labels))
        return self

    def set_yticks(
        self, ticks: Sequence[float], labels: Sequence[str], yaxis: str = "y"
    ) -> Self:
        """Set `tickvals` and `ticktext`."""
        self._axis(yaxis).update(tickvals=list(ticks), ticktext=list(labels))
        return self

    def legend(self, legend: ir.Legend) -> Self:
        """Show the legend: its entries ranked in order, in groups; see `Target.legend`.

        An entry no trace carries becomes an empty trace that shows in the legend
        only. A colour bar is the colour bar of the last trace with a colour scale.
        """
        if legend.scale is not None:
            scaled = [t for t in self._traces if "colorscale" in t]
            if not scaled:
                raise Unsupported("PlotlyChart shows a colour bar of a heatmap only")
            scaled[-1]["colorbar"] = {"title": {"text": legend.title or ""}}
            return self
        self._layout["showlegend"] = True
        if legend.title:
            self._layout["legend"] = {"title": {"text": legend.title}}
        rank = {e.label: i for i, e in reversed(list(enumerate(legend.entries, 1)))}
        groups = {e.label: e.group for e in legend.entries}
        named = {
            str(label)
            for trace in self._traces
            if trace["type"] == "pie"
            for label in trace["labels"]
        }
        for trace in self._traces:
            if "name" not in trace or not trace.get("showlegend", True):
                continue
            if trace["name"] not in rank:
                trace["showlegend"] = False
                continue
            named.add(trace["name"])
            trace["legendrank"] = rank[trace["name"]]
            if groups[trace["name"]] is not None:
                trace["legendgroup"] = groups[trace["name"]]
        for entry in legend.entries:
            if entry.label not in named:
                self._traces.append(_sample(entry, rank[entry.label]))
        ranked = [t for t in self._traces if "legendrank" in t]
        if [t["legendrank"] for t in ranked] == list(range(1, len(ranked) + 1)):
            for trace in ranked:  # in trace order already
                del trace["legendrank"]
        titled: set[str] = set()
        for trace in sorted(self._traces, key=lambda t: t.get("legendrank", 0)):
            group = trace.get("legendgroup")
            if group is not None and group not in titled and trace.get("legendrank"):
                trace["legendgrouptitle"] = {"text": group}
                titled.add(group)
        return self

    def to_figure(self) -> Any:
        """Return a `plotly.graph_objects.Figure`, validated by Plotly."""
        import plotly.graph_objects as go

        return go.Figure(self.to_config())

    def show(self) -> None:
        """Show the figure with Plotly."""
        self.to_figure().show()

    def _axis_id(self, id: str) -> str:
        """Return the trace's axis ID; a twin axis gets its layout on first use."""
        if id in ("x", "y"):
            return id
        layout = self._axis(id)
        main = id[0]
        layout.setdefault("overlaying", main)
        layout.setdefault("side", "right" if main == "y" else "top")
        return id

    def _axis(self, id: str) -> dict[str, Any]:
        """Return the layout dict of an axis: "y2" is `layout.yaxis2`."""
        key = f"{id[0]}axis{id[1:]}"
        axis = self._layout.setdefault(key, {})
        if id not in ("x", "y"):
            axis.setdefault("overlaying", id[0])
            axis.setdefault("side", "right" if id[0] == "y" else "top")
        return axis

    def _add(self, trace: dict[str, Any], mark: Any) -> None:
        if mark.label is None:
            trace["showlegend"] = False
        else:
            trace["name"] = mark.label
        if mark.xaxis != "x":
            trace["xaxis"] = self._axis_id(mark.xaxis)
        if mark.yaxis != "y":
            trace["yaxis"] = self._axis_id(mark.yaxis)
        self._traces.append(trace)

    def _config(self) -> dict[str, Any]:
        layout = dict(self._layout)
        # chartir draws no grid unless Axis.grid says so; Plotly's template does
        if any(t.get("type") not in ("pie", "heatmap") for t in self._traces):
            axes = {"xaxis", "yaxis"} | {k for k in layout if k[1:5] == "axis"}
            for key in sorted(axes):
                layout[key] = {"showgrid": False, **layout.get(key, {})}
        return {"data": [dict(t) for t in self._traces], "layout": layout}

    def _data(self) -> None:
        return None


def _method(mark: Any) -> str:
    return type(mark).__name__.lower()


def _host(part: ir.Mark) -> Any:
    """Return the mark of a part: the part, or the mark that carries errors."""
    if isinstance(part, ir.Group) and part.kind == "with_errors":
        return part.marks[0]
    return part


def _on_zero(part: Any) -> Any:
    """Return bars, or bars with errors, standing on 0."""
    if isinstance(part, ir.Group):
        host, errors = part.marks
        return dataclasses.replace(part, marks=(_on_zero(host), errors))
    return dataclasses.replace(part, bottom=(0.0,) * len(part.bottom))


def _area_trace(mark: ir.Area, y: list[float]) -> dict[str, Any]:
    trace: dict[str, Any] = {
        "type": "scatter",
        "mode": "lines",
        "x": _values(mark.x),
        "y": y,
        "line": {
            "width": 0,
            "shape": "hv" if mark.interpolate == "step-after" else "linear",
        },
        "fillcolor": _hex_rgba(mark.color),
    }
    if mark.pattern:
        trace["fillpattern"] = _pattern(mark)
    return trace


def _sample(entry: ir.LegendEntry, rank: int) -> dict[str, Any]:
    """Return an empty trace that shows a legend entry with no mark."""
    trace: dict[str, Any] = {
        "type": "scatter",
        "x": [None],
        "y": [None],
        "name": entry.label,
        "legendrank": rank,
        "mode": "lines" if entry.symbol in ("line", "rule") else "markers",
        "hoverinfo": "skip",
    }
    if entry.symbol in ("line", "rule"):
        trace["line"] = {"color": _hex_rgba(entry.color)}
        if entry.dash is not None:
            trace["line"]["dash"] = _dash(entry.dash)
    else:
        symbol = entry.shape if entry.shape in SYMBOLS else "square"
        if entry.symbol == "point" and entry.shape is None:
            symbol = "circle"
        trace["marker"] = {"color": _hex_rgba(entry.color), "symbol": symbol}
    if entry.group is not None:
        trace["legendgroup"] = entry.group
    return trace


def _dash(dash: ir.Dash) -> str:
    """Return Plotly's dash: a name, or a list of lengths in pixels."""
    if isinstance(dash, str):
        return DASHES[dash]
    return ", ".join(f"{_px(d):g}px" for d in dash)


def _px(points: float) -> float:
    return round(points * PX_PER_PT, 3)


def _ref(axis: str, ref: str) -> str:
    return axis if ref == "data" else f"{axis} domain"


def _value(value: Any) -> Any:
    return value.isoformat() if isinstance(value, datetime.datetime) else value


def _error_dicts(errors: ir.ErrorBar) -> dict[str, Any]:
    """Return Plotly's `error_x` and `error_y` of an `ir.ErrorBar`."""
    dicts: dict[str, Any] = {}
    if any((*errors.lolims, *errors.uplims, *errors.xlolims, *errors.xuplims)):
        raise Unsupported("PlotlyChart cannot show limit arrows of error bars")
    style = {
        "color": _hex_rgba(errors.color),
        "thickness": _px(errors.linewidth),
        "width": _px(errors.capsize),
    }
    for axis in ("x", "y"):
        low, high = getattr(errors, f"{axis}low"), getattr(errors, f"{axis}high")
        if low and high:
            centre = getattr(errors, axis)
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
    """Return Plotly's tickformat, tickprefix and ticksuffix of "{x:SPEC}" in text.

    d3's "d" rounds where "{x:d}" cuts off; they differ only on ticks that are
    not whole numbers.
    """
    try:
        parsed = ir.parse_format(template)
    except ValueError as error:
        msg = f"PlotlyChart cannot show tick labels like {template!r}"
        raise Unsupported(msg) from error
    spec = _time_format(parsed.spec) if parsed.kind == "date" else parsed.spec
    found = {"tickformat": spec}
    if parsed.prefix:
        found["tickprefix"] = parsed.prefix
    if parsed.suffix:
        found["ticksuffix"] = parsed.suffix
    return found


def _time_format(template: str) -> str:
    """Return d3's time format of a strftime format: the same text.

    Only codes that d3 reads as Python does pass; locale formats (%c, %x, %X)
    and time zones (%z, %Z) differ and are refused.
    """
    for code in re.findall(r"%(.)", template.replace("%%", "")):
        if code not in TIME_CODES:
            msg = f"PlotlyChart cannot show dates like {template!r} (%{code})"
            raise Unsupported(msg)
    return template


def _pattern(mark: ir.Bar | ir.Area) -> dict[str, Any]:
    """Return a Plotly pattern: its shape, and the colour of its lines if read."""
    assert mark.pattern is not None
    pattern: dict[str, Any] = {"shape": mark.pattern[0]}
    if mark.patterncolor is not None:
        pattern["fgcolor"] = _hex_rgba(mark.patterncolor)
    return pattern


def _hex_rgba(color: str) -> str:
    """Return "#rrggbbaa" (or "#rrggbb") as Plotly's "rgba(r, g, b, a)".

    The alpha is rounded to two decimals, which gives back an opacity such as
    0.3 that the hex form holds as 77/255.
    """
    red, green, blue = (int(color[i : i + 2], 16) for i in (1, 3, 5))
    alpha = round(int(color[7:9] or "ff", 16) / 255, 2)
    return f"rgba({red}, {green}, {blue}, {alpha:g})"


def _values(values: Any) -> list[Any]:
    return [v.isoformat() if isinstance(v, datetime.datetime) else v for v in values]
