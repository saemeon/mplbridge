"""chartir: the neutral chart format that readers produce and clients consume."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Union

__all__ = [
    "VERSION",
    "Arc",
    "Area",
    "Axis",
    "Bar",
    "Box",
    "Chart",
    "ErrorBar",
    "Figure",
    "Group",
    "Heatmap",
    "Line",
    "Mark",
    "Point",
    "Rect",
    "Rule",
    "Scale",
    "Text",
]

#: Version of the chartir format.
VERSION = "0.1"

#: Unit kind of an axis: what its values are.
UnitKind = Literal["number", "date", "category"]


@dataclass(frozen=True)
class Axis:
    """One axis of a chart.

    Parameters
    ----------
    id : str
        Name the marks use for the axis: "x", "y", or "y2" for the twin axis.
    unit : {"number", "date", "category"}
        What the values on the axis are.
    limits : tuple, optional
        Ends of the axis as drawn, in data units: floats, `datetime.datetime` on
        a date axis, positions (0, 1, ...) on a category axis. None if not read.
        The first end is at the left or bottom, so an inverted axis has the
        higher value first.
    categories : tuple of str
        Category axis: the names in the order of their positions.
    label : str
        Text of the axis label.
    scale : str
        matplotlib's scale name: "linear", "log", "symlog", "logit", ...
    format : str, optional
        How tick labels show a value x, as a Python format string, e.g.
        "{x:,.2f}", "{x:.0%}", "{x:.1f}%". None for matplotlib's automatic labels.
    ticks : tuple of float
        Number axis with names at fixed ticks (e.g. `set_yticks(ticks, labels)`):
        the tick positions; else empty.
    tick_labels : tuple of str
        The names at `ticks`, in the same order.
    time_unit : str, optional
        Date axis whose values stand for periods: "year", "quarter", "month",
        "week" or "day", each value the start of its period (as Vega-Lite's
        `timeUnit`). None for plain dates.
    """

    id: str
    unit: UnitKind = "number"
    limits: tuple[Any, Any] | None = None
    categories: tuple[str, ...] = ()
    label: str = ""
    scale: str = "linear"
    format: str | None = None
    ticks: tuple[float, ...] = ()
    tick_labels: tuple[str, ...] = ()
    time_unit: str | None = None


@dataclass(frozen=True)
class Line:
    """A line through points, optionally with markers.

    Parameters
    ----------
    x, y : tuple
        Values in data units: floats, `datetime.datetime` on a date axis, str on a
        category axis.
    label : str, optional
        Legend text. None if the line is not in the legend.
    color : str
        Colour as hex, "#rrggbb".
    linestyle : str
        matplotlib's line style: "-", "--", ":", "-." or "None".
    linewidth : float
        Line width in points.
    marker : str, optional
        matplotlib's marker code, None for no marker.
    step : {"pre", "mid", "post"}, optional
        Where the steps are, as matplotlib's `drawstyle="steps-..."`: "post"
        holds each value until the next x. None for straight lines.
    zorder : float
        Drawing order; higher is drawn on top.
    yaxis : str
        ID of the y axis the mark uses: "y", or "y2" for the twin axis.
    """

    x: tuple[Any, ...]
    y: tuple[Any, ...]
    label: str | None = None
    color: str = "#000000"
    linestyle: str = "-"
    linewidth: float = 1.5
    marker: str | None = None
    step: str | None = None
    zorder: float = 2.0
    yaxis: str = "y"


@dataclass(frozen=True)
class Bar:
    """A series of bars.

    Parameters
    ----------
    x : tuple
        Position of each bar in data units (its centre), along the axis the bars
        stand on: x for vertical bars, y for horizontal ones.
    height : tuple of float
        Value of each bar, from `bottom` (its length, for horizontal bars).
    bottom : tuple of float
        Where each bar starts on the value axis.
    width : float
        Bar thickness in data units of the position axis (on a category axis,
        in positions).
    label : str, optional
        Legend text. None if the bars are not in the legend.
    color : str
        Fill colour as hex.
    edgecolor : str
        Edge colour as hex, with alpha: "#rrggbbaa".
    linewidth : float
        Edge width in points.
    orient : {"vertical", "horizontal"}
        Direction of the bars.
    zorder : float
        Drawing order; higher is drawn on top.
    yaxis : str
        ID of the y axis the mark uses: "y", or "y2" for the twin axis.
    """

    x: tuple[Any, ...]
    height: tuple[float, ...]
    bottom: tuple[float, ...]
    width: float = 0.8
    label: str | None = None
    color: str = "#000000"
    edgecolor: str = "#00000000"
    linewidth: float = 0.0
    orient: Literal["vertical", "horizontal"] = "vertical"
    zorder: float = 1.0
    yaxis: str = "y"


@dataclass(frozen=True)
class Area:
    """A filled area between two edges.

    Parameters
    ----------
    x : tuple
        Positions in data units.
    height : tuple of float
        Height of the area above `bottom` at each position (negative where the
        top edge runs below the bottom edge).
    bottom : tuple of float
        The bottom edge.
    label : str, optional
        Legend text. None if the area is not in the legend.
    color : str
        Fill colour as hex, "#rrggbb".
    alpha : float, optional
        Opacity of the fill, from 0 to 1. None for opaque.
    edgecolor : str, optional
        Edge colour as hex with alpha, None for no edge.
    linewidth : float
        Edge width in points.
    step : {"post"}, optional
        "post": each value holds until the next position. None: straight lines.
    zorder : float
        Drawing order; higher is drawn on top.
    yaxis : str
        ID of the y axis the mark uses: "y", or "y2" for the twin axis.
    """

    x: tuple[Any, ...]
    height: tuple[float, ...]
    bottom: tuple[float, ...]
    label: str | None = None
    color: str = "#000000"
    alpha: float | None = None
    edgecolor: str | None = None
    linewidth: float = 1.0
    step: Literal["post"] | None = None
    zorder: float = 1.0
    yaxis: str = "y"


@dataclass(frozen=True)
class Point:
    """Markers at points: a scatter, or bubbles if the sizes differ.

    Parameters
    ----------
    x, y : tuple
        Values in data units.
    size : float
        Marker area in points squared, as matplotlib's `s`.
    sizes : tuple of float
        Per-point areas in points squared, if they differ; else empty.
    color : str
        Fill colour as hex, "#rrggbb".
    colors : tuple of str
        Per-point fill colours as hex with alpha, "#rrggbbaa", if they differ
        (also when coloured by value); else empty.
    alpha : float, optional
        Opacity of the fill, from 0 to 1. None for opaque.
    marker : str
        matplotlib's marker code, e.g. "o", "s", "^"; "custom" for another shape.
    edgecolor : str, optional
        Edge colour as hex with alpha; "face" for the fill colour; None for none.
    linewidth : float
        Edge width in points.
    label : str, optional
        Legend text. None if the points are not in the legend.
    zorder : float
        Drawing order; higher is drawn on top.
    yaxis : str
        ID of the y axis the mark uses: "y", or "y2" for the twin axis.
    """

    x: tuple[Any, ...]
    y: tuple[Any, ...]
    size: float = 36.0
    sizes: tuple[float, ...] = ()
    color: str = "#000000"
    colors: tuple[str, ...] = ()
    alpha: float | None = None
    marker: str = "o"
    edgecolor: str | None = "face"
    linewidth: float = 1.0
    label: str | None = None
    zorder: float = 1.0
    yaxis: str = "y"


@dataclass(frozen=True)
class ErrorBar:
    """Error bars: a range around each point, with caps at both ends.

    In a `Group` of kind "with_errors" the bars belong to the mark before them
    (a line, points or bars), whose values are the centres.

    Parameters
    ----------
    x, y : tuple
        Centres in data units. Where the chart drew no centre (`fmt="none"`),
        the low end of the range.
    xlow, xhigh : tuple of float
        Ends of the horizontal error bars; empty if there are none.
    ylow, yhigh : tuple of float
        Ends of the vertical error bars; empty if there are none.
    color : str
        Colour as hex with alpha, "#rrggbbaa".
    linewidth : float
        Line width of the bars in points.
    capsize : float
        Length of each cap from the bar to its end, in points; 0 for no caps.
    capthick : float
        Line width of the caps in points.
    label : str, optional
        Legend text. None if the error bars are not in the legend on their own.
    zorder : float
        Drawing order; higher is drawn on top.
    yaxis : str
        ID of the y axis the mark uses: "y", or "y2" for the twin axis.
    """

    x: tuple[Any, ...]
    y: tuple[Any, ...]
    xlow: tuple[Any, ...] = ()
    xhigh: tuple[Any, ...] = ()
    ylow: tuple[Any, ...] = ()
    yhigh: tuple[Any, ...] = ()
    color: str = "#000000ff"
    linewidth: float = 1.5
    capsize: float = 0.0
    capthick: float = 1.0
    label: str | None = None
    zorder: float = 2.0
    yaxis: str = "y"


#: What a coordinate refers to: data units, or a fraction of the plot area (0 to 1).
Ref = Literal["data", "axes"]


@dataclass(frozen=True)
class Rule:
    """A straight line from (x, y) to (x2, y2), e.g. `axhline` or `axvline`.

    Parameters
    ----------
    x, x2 : float or datetime.datetime
        Ends along x, in the unit `xref` names.
    y, y2 : float or datetime.datetime
        Ends along y, in the unit `yref` names.
    xref, yref : {"data", "axes"}
        "data": data units; "axes": a fraction of the plot area, 0 to 1. A
        horizontal line across the plot has `xref="axes"`, x 0 and x2 1.
    color : str
        Colour as hex, "#rrggbb".
    alpha : float, optional
        Opacity, from 0 to 1. None for opaque.
    linestyle : str
        matplotlib's line style: "-", "--", ":" or "-.".
    linewidth : float
        Line width in points.
    label : str, optional
        Legend text. None if the rule is not in the legend.
    zorder : float
        Drawing order; higher is drawn on top.
    yaxis : str
        ID of the y axis the mark uses: "y", or "y2" for the twin axis.
    """

    x: Any
    x2: Any
    y: Any
    y2: Any
    xref: Ref = "data"
    yref: Ref = "data"
    color: str = "#000000"
    alpha: float | None = None
    linestyle: str = "-"
    linewidth: float = 1.5
    label: str | None = None
    zorder: float = 2.0
    yaxis: str = "y"


@dataclass(frozen=True)
class Rect:
    """A rectangle from (x, y) to (x2, y2), e.g. `axhspan`, `axvspan` or a patch.

    Parameters
    ----------
    x, x2, y, y2 : float or datetime.datetime
        Corners, in the units `xref` and `yref` name.
    xref, yref : {"data", "axes"}
        As in `Rule`.
    color : str, optional
        Fill colour as hex, "#rrggbb"; None for no fill.
    alpha : float, optional
        Opacity of the fill, from 0 to 1. None for opaque.
    edgecolor : str, optional
        Edge colour as hex with alpha; None for no edge.
    linewidth : float
        Edge width in points.
    label : str, optional
        Legend text. None if the rectangle is not in the legend.
    zorder : float
        Drawing order; higher is drawn on top.
    yaxis : str
        ID of the y axis the mark uses: "y", or "y2" for the twin axis.
    """

    x: Any
    x2: Any
    y: Any
    y2: Any
    xref: Ref = "data"
    yref: Ref = "data"
    color: str | None = "#000000"
    alpha: float | None = None
    edgecolor: str | None = None
    linewidth: float = 1.0
    label: str | None = None
    zorder: float = 1.0
    yaxis: str = "y"


@dataclass(frozen=True)
class Text:
    """A text at (x, y), optionally with an arrow to a point (`annotate`).

    Parameters
    ----------
    x, y : float or datetime.datetime
        Anchor of the text, in the units `xref` and `yref` name.
    text : str
        The text.
    xref, yref : {"data", "axes"}
        As in `Rule`.
    color : str
        Colour as hex with alpha, "#rrggbbaa".
    fontsize : float
        Font size in points.
    ha : {"left", "center", "right"}
        Horizontal alignment at the anchor.
    va : {"top", "center", "bottom", "baseline", "center_baseline"}
        Vertical alignment at the anchor.
    rotation : float
        Angle in degrees, counter-clockwise.
    arrow_x, arrow_y : float or datetime.datetime, optional
        The point the arrow points to, in data units; None for no arrow.
    arrowstyle : str, optional
        matplotlib's arrow style, e.g. "->", "-|>"; None for no arrow.
    arrowcolor : str, optional
        Colour of the arrow as hex with alpha.
    zorder : float
        Drawing order; higher is drawn on top.
    yaxis : str
        ID of the y axis the mark uses: "y", or "y2" for the twin axis.
    """

    x: Any
    y: Any
    text: str
    xref: Ref = "data"
    yref: Ref = "data"
    color: str = "#000000ff"
    fontsize: float = 10.0
    ha: str = "left"
    va: str = "baseline"
    rotation: float = 0.0
    arrow_x: Any = None
    arrow_y: Any = None
    arrowstyle: str | None = None
    arrowcolor: str | None = None
    zorder: float = 3.0
    yaxis: str = "y"


@dataclass(frozen=True)
class Arc:
    """A slice of a circle or ring, e.g. one wedge of a pie (`Axes.pie`).

    Parameters
    ----------
    x, y : float
        Centre in data units.
    radius : float
        Outer radius in data units.
    theta, theta2 : float
        Start and end angle in degrees, counter-clockwise from the positive x
        direction (as matplotlib's `Wedge`); `theta` < `theta2`.
    inner_radius : float
        Inner radius in data units; 0 for a full slice, more for a ring.
    color : str
        Fill colour as hex, "#rrggbb".
    alpha : float, optional
        Opacity of the fill, from 0 to 1. None for opaque.
    edgecolor : str, optional
        Edge colour as hex with alpha; None for no edge.
    linewidth : float
        Edge width in points.
    label : str, optional
        Legend text. None if the slice is not in the legend.
    zorder : float
        Drawing order; higher is drawn on top.
    yaxis : str
        ID of the y axis the mark uses: "y", or "y2" for the twin axis.
    """

    x: float
    y: float
    radius: float
    theta: float
    theta2: float
    inner_radius: float = 0.0
    color: str = "#000000"
    alpha: float | None = None
    edgecolor: str | None = None
    linewidth: float = 1.0
    label: str | None = None
    zorder: float = 1.0
    yaxis: str = "y"


@dataclass(frozen=True)
class Box:
    """Box plots: one box per position, from the numbers that describe it.

    The numbers are named as in Plotly's box trace and Vega-Lite's boxplot.

    Parameters
    ----------
    x : tuple
        Position of each box in data units of the position axis.
    lowerfence, q1, median, q3, upperfence : tuple of float
        Per box: the lower whisker end, the first quartile, the median, the
        third quartile and the upper whisker end.
    outliers : tuple of tuple of float
        Per box: the values beyond the whiskers.
    mean : tuple of float
        Per box: the mean, if shown; else empty.
    width : float
        Box width in data units of the position axis.
    orient : {"vertical", "horizontal"}
        "horizontal": the positions are on the y axis, the values on the x axis.
    color : str
        Colour of the box outline and whiskers as hex, "#rrggbb".
    facecolor : str, optional
        Fill colour as hex with alpha; None for no fill.
    label : str, optional
        Legend text. None if the boxes are not in the legend.
    zorder : float
        Drawing order; higher is drawn on top.
    yaxis : str
        ID of the y axis the mark uses: "y", or "y2" for the twin axis.
    """

    x: tuple[Any, ...]
    lowerfence: tuple[float, ...]
    q1: tuple[float, ...]
    median: tuple[float, ...]
    q3: tuple[float, ...]
    upperfence: tuple[float, ...]
    outliers: tuple[tuple[float, ...], ...] = ()
    mean: tuple[float, ...] = ()
    width: float = 0.5
    orient: str = "vertical"
    color: str = "#000000"
    facecolor: str | None = None
    label: str | None = None
    zorder: float = 2.0
    yaxis: str = "y"


@dataclass(frozen=True)
class Scale:
    """A colour scale: how values map to colours, named as in Vega-Lite.

    Parameters
    ----------
    type : {"threshold", "linear"}
        "threshold": classes, each value gets the colour of its class.
        "linear": colours run continuously from the first to the last domain value.
    domain : tuple of float
        "threshold": the class edges, from the lowest to the highest (one more
        than colours). "linear": the lowest and the highest value.
    range : tuple of str
        Colours as hex with alpha, "#rrggbbaa". "threshold": one per class.
        "linear": colours at equal steps from the lowest to the highest value.
    names : tuple of str
        "threshold": a name per class, e.g. "3 to 6". "linear": empty.
    """

    type: str
    domain: tuple[float, ...]
    range: tuple[str, ...]
    names: tuple[str, ...] = ()


@dataclass(frozen=True)
class Heatmap:
    """Cells on a grid, coloured by their values (`pcolormesh`, `pcolor`, `imshow`).

    Parameters
    ----------
    x : tuple
        Centre of each column in data units: floats, or `datetime.datetime` on a
        date axis.
    y : tuple
        Centre of each row in data units, from the lowest up.
    values : tuple of tuple of float
        A row of values per row, from the lowest row up; None for an empty cell.
    xedges, yedges : tuple
        Edges of the columns and rows in data units, one more than columns or rows.
    colors : tuple of tuple of str
        Colour of each cell as drawn, as hex with alpha; None for an empty cell.
    scale : Scale, optional
        The colour scale the colours come from; None if unknown.
    edgecolor : str, optional
        Colour of the lines between cells as hex with alpha; None for none.
    linewidth : float
        Width of the lines between cells in points.
    label : str, optional
        Legend text. None if the cells are not in the legend.
    zorder : float
        Drawing order; higher is drawn on top.
    yaxis : str
        ID of the y axis the mark uses: "y", or "y2" for the twin axis.
    """

    x: tuple[Any, ...]
    y: tuple[Any, ...]
    values: tuple[tuple[float | None, ...], ...]
    xedges: tuple[Any, ...]
    yedges: tuple[Any, ...]
    colors: tuple[tuple[str | None, ...], ...]
    scale: Scale | None = None
    edgecolor: str | None = None
    linewidth: float = 0.0
    label: str | None = None
    zorder: float = 1.0
    yaxis: str = "y"


@dataclass(frozen=True)
class Group:
    """Marks that belong together, e.g. a stack of bars.

    Parameters
    ----------
    kind : str
        What the group is: "stack" (bars or areas on each other), "dodge" (bars
        side by side), "with_errors" (a mark and its `ErrorBar`), "stem" (the
        `Point` heads, a `Rule` per stem, and the base `Rule` if drawn), "pie"
        (`Arc` slices with one centre, in drawing order), or a
        library's own name such as "mylib.waterfall".
    marks : tuple of Mark
        The parts, each a complete mark that a client can draw alone.
    """

    kind: str
    marks: tuple[Mark, ...]


Mark = Union[  # noqa: UP007 - a runtime alias on Python 3.10
    Line, Bar, Area, Point, ErrorBar, Box, Rule, Rect, Text, Arc, Heatmap, Group
]


@dataclass(frozen=True)
class Chart:
    """One matplotlib Axes: its axes, marks and texts.

    Parameters
    ----------
    x, y : Axis
        The x and y axes.
    y2 : Axis, optional
        The twin y axis on the right (`twinx`); None if there is none.
    marks : tuple of Mark
        The marks in drawing order: first those on y, then those on y2.
    title : str
        Text of the axes title.
    legend : bool
        If True, the chart shows a legend.
    legend_order : tuple of str
        The labels in the legend, in its order.
    unread : tuple of str
        Artists the reader could not read, one description each.
    """

    x: Axis
    y: Axis
    y2: Axis | None = None
    marks: tuple[Mark, ...] = ()
    title: str = ""
    legend: bool = False
    legend_order: tuple[str, ...] = ()
    unread: tuple[str, ...] = ()


@dataclass(frozen=True)
class Figure:
    """A whole figure.

    Parameters
    ----------
    charts : tuple of Chart
        One chart per Axes.
    size : tuple of float
        Width and height in inches.
    meta : dict
        Free metadata; libraries put their own entries here.
    version : str
        Version of chartir.
    """

    charts: tuple[Chart, ...]
    size: tuple[float, float] = (6.4, 4.8)
    meta: dict[str, Any] = field(default_factory=dict)
    version: str = VERSION
