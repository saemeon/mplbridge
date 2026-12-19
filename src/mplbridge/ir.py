"""chartir: the neutral chart format that readers produce and clients consume."""

from __future__ import annotations

import dataclasses
import datetime
import json
import math
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Literal, NamedTuple, Union

__all__ = [
    "VERSION",
    "Align",
    "Arc",
    "Area",
    "Axis",
    "Bar",
    "Baseline",
    "Body",
    "Border",
    "Box",
    "Cell",
    "CellStyle",
    "Chart",
    "ColSpec",
    "Dash",
    "Direction",
    "Edges",
    "ErrorBar",
    "Figure",
    "Format",
    "Group",
    "Heatmap",
    "Inline",
    "Interpolate",
    "Legend",
    "LegendEntry",
    "Line",
    "Mark",
    "Note",
    "Orient",
    "Point",
    "Rect",
    "Ref",
    "Row",
    "Rule",
    "Scale",
    "Symbol",
    "Table",
    "Text",
    "UnitKind",
    "from_dict",
    "from_json",
    "parse_format",
    "to_dict",
    "to_json",
]

#: Version of the chartir format.
VERSION = "0.5"

#: Unit kind of an axis: what its values are.
UnitKind = Literal["number", "date", "category"]
#: Side of the plot an axis is drawn on, as Vega-Lite's axis `orient`.
Orient = Literal["bottom", "top", "left", "right"]
#: Dash pattern of a line: a name, or the lengths of dashes and gaps in points.
Dash = Union[  # noqa: UP007 - a runtime alias on Python 3.10
    Literal["solid", "dashed", "dotted", "dashdot"], tuple[float, ...]
]
#: How a line runs between points, as Vega-Lite's `interpolate`.
Interpolate = Literal["linear", "step-before", "step", "step-after"]
#: Direction of bars and boxes.
Direction = Literal["vertical", "horizontal"]
#: What a legend entry draws as its sample.
Symbol = Literal["line", "bar", "area", "point", "rule", "rect"]


@dataclass(frozen=True)
class Axis:
    """One axis of a chart.

    Parameters
    ----------
    id : str
        Name the marks use for the axis (their `xaxis` or `yaxis`): "x" and "y",
        "x2" and "y2" for twin axes (`twiny`, `twinx`). It starts with the
        direction, "x" or "y".
    orient : {"bottom", "top", "left", "right"}
        Side of the plot the axis is drawn on.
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
        Scale type: "linear", "log", "symlog" (as Vega-Lite), or "logit".
    format : str, optional
        How tick labels show a value x, as a Python format string, e.g.
        "{x:,.2f}", "{x:.0%}", "{x:.1f}%"; "{x:d}" shows the value as an
        integer (cut off, as "%d" does). On a date axis, a strftime format, e.g.
        "%Y-%m" (from `matplotlib.dates.DateFormatter`). None for matplotlib's
        automatic labels, on numbers and on dates.
    format_factor : float
        The tick labels show the value times this factor with `format`, e.g. 100
        for fractions shown as numbers next to a "%" in the axis label.
    format_auto : bool
        If True, the number of decimals follows the view (matplotlib chooses
        them); `format` holds the current choice.
    ticks : tuple of float
        Number axis with names at fixed ticks (e.g. `set_yticks(ticks, labels)`)
        that are not categories: the tick positions; else empty. Names one
        apart that sit exactly on the marks are read as a category axis.
    tick_labels : tuple of str
        The names at `ticks`, in the same order.
    time_unit : str, optional
        Date axis whose values stand for periods: "year", "quarter", "month",
        "week" or "day", each value the start of its period (as Vega-Lite's
        `timeUnit`). None for plain dates.
    autoscale : bool
        If True, the limits follow the data; if False, they were set (e.g. with
        `set_xlim`).
    grid : bool
        If True, grid lines are drawn at the major ticks of this axis (as
        Vega-Lite's axis `grid`).
    labels : bool
        If False, the axis shows no tick labels, e.g. after
        `tick_params(labelbottom=False)`, with a `NullFormatter`, or on a hidden
        axis (as Vega-Lite's axis `labels`).
    tick_step : float, optional
        Number axis with major ticks at multiples of a step (`MultipleLocator`):
        the step in data units. None for other tick positions.
    attrs : mapping
        Facts of a library that chartir has no field for, under keys
        namespaced as "library.name", e.g. "mylib.date_format". str keys and
        JSON values, as `Group.attrs`; lists become tuples. The reader leaves
        them empty; a filter adds them. Clients ignore attrs they do not know.
    """

    id: str
    orient: Orient = "bottom"
    unit: UnitKind = "number"
    limits: tuple[Any, Any] | None = None
    categories: tuple[str, ...] = ()
    label: str = ""
    scale: str = "linear"
    format: str | None = None
    format_factor: float = 1.0
    format_auto: bool = False
    ticks: tuple[float, ...] = ()
    tick_labels: tuple[str, ...] = ()
    time_unit: str | None = None
    autoscale: bool = True
    grid: bool = False
    labels: bool = True
    tick_step: float | None = None
    attrs: Mapping[str, Any] = field(default_factory=dict, hash=False)

    def __post_init__(self) -> None:
        """Keep the attrs with their lists as tuples."""
        object.__setattr__(self, "attrs", _frozen(dict(self.attrs)))


class Format(NamedTuple):
    """What a format string of `Axis.format` or `Cell.format` shows; see `parse_format`.

    Attributes
    ----------
    kind : {"fixed", "percent", "integer", "exponent", "general", "date", "other"}
        How the value is written: Python's format types "f", "%", "d", "e",
        "g" (or none), a strftime date format, or another type.
    decimals : int, optional
        Digits after the decimal point; None where the format chooses them
        ("general", whose precision counts significant digits, "date",
        "other").
    scale : float
        The factor the value is shown times: 100 for "percent", else 1. An
        axis's `format_factor` comes on top.
    grouping : str
        The thousands separator: "," or "_", or "" for none.
    prefix, suffix : str
        Text before and after the value.
    spec : str
        The format spec inside the braces, e.g. ",.1f"; the whole strftime
        format for "date".
    """

    kind: str
    decimals: int | None
    scale: float = 1.0
    grouping: str = ""
    prefix: str = ""
    suffix: str = ""
    spec: str = ""


_KINDS = {"f": "fixed", "F": "fixed", "%": "percent", "d": "integer", "n": "integer"}
_KINDS |= {
    "e": "exponent",
    "E": "exponent",
    "g": "general",
    "G": "general",
    "": "general",
}
_SPEC = re.compile(
    r"(?:.?[<>=^])?[+\- ]?z?#?0?\d*(?P<grouping>[,_])?(?:\.(?P<decimals>\d+))?"
    r"(?P<type>[bcdeEfFgGnosxX%]?)"
)


def parse_format(template: str) -> Format:
    """Return what a format string shows: kind, decimals, scale, and text around.

    "{x:,.1f}" is fixed with 1 decimal and grouping; "{x:.0%}" percent with 0
    decimals and scale 100; "{x:d} kg" integer with the suffix " kg";
    "%Y-%m" and "{x:%Y-%m}" a date. Without a precision, "f", "%" and "e" show
    6 decimals.

    Parameters
    ----------
    template : str
        A format string with the value as x, as `Axis.format` and `Cell.format`
        hold it, or a strftime format of a date axis.

    Raises
    ------
    ValueError
        If the text is neither "{x:SPEC}" with text around nor a date format.
    """
    match = re.fullmatch(r"([^{}]*)\{x(?::([^{}]*))?\}([^{}]*)", template)
    if match is None:
        if "{" not in template and "%" in template:
            return Format("date", None, spec=template)
        msg = f"format {template!r}: use '{{x:SPEC}}' or a strftime format"
        raise ValueError(msg)
    prefix, spec, suffix = match.group(1), match.group(2) or "", match.group(3)
    if re.search(r"%[a-zA-Z]", spec):
        return Format("date", None, 1.0, "", prefix, suffix, spec)
    parts = _SPEC.fullmatch(spec)
    if parts is None:
        msg = f"format {template!r}: {spec!r} is not a Python format spec"
        raise ValueError(msg)
    kind = _KINDS.get(parts["type"], "other")
    decimals: int | None = None
    if kind in ("fixed", "percent", "exponent"):
        decimals = 6 if parts["decimals"] is None else int(parts["decimals"])
    elif kind == "integer":
        decimals = 0
    found = Format(
        kind,
        decimals,
        100.0 if kind == "percent" else 1.0,
        parts["grouping"] or "",
        prefix,
        suffix,
        spec,
    )
    return found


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
        Colour as hex with alpha, "#rrggbbaa".
    dash : str or tuple of float, optional
        "solid", "dashed", "dotted", "dashdot", or the lengths of dashes and gaps
        in points; None for no line (markers only).
    linewidth : float
        Line width in points.
    shape : str, optional
        Marker shape, as in `Point`; None for no markers.
    size : float
        Marker area in points squared.
    filled : bool
        If False, the markers are hollow (as Vega-Lite's `filled`).
    markerfill : str, optional
        Fill colour of the markers as hex with alpha, if not the line's colour.
    interpolate : {"linear", "step-before", "step", "step-after"}
        How the line runs between points, as Vega-Lite's `interpolate`:
        "step-after" holds each value until the next x.
    zorder : float
        Drawing order; higher is drawn on top.
    key : str, optional
        The series' own ID, from the artist's `gid`; clients may use it as the
        series key. None if the artist has none.
    xaxis, yaxis : str
        IDs of the axes the mark uses, as in `Axis.id`.
    """

    x: tuple[Any, ...]
    y: tuple[Any, ...]
    label: str | None = None
    color: str = "#000000ff"
    dash: Dash | None = "solid"
    linewidth: float = 1.5
    shape: str | None = None
    size: float = 36.0
    filled: bool = True
    markerfill: str | None = None
    interpolate: Interpolate = "linear"
    zorder: float = 2.0
    key: str | None = None
    xaxis: str = "x"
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
        Fill colour as hex with alpha, "#rrggbbaa".
    colors : tuple of str
        Per-bar fill colours as hex with alpha, if they differ; else empty.
    pattern : str, optional
        Fill pattern, as matplotlib's `hatch` and Plotly's pattern shape write
        it: "/", a backslash, "x", "-", "|", "+", ".", repeated for a denser
        pattern.
        None for a plain fill.
    patterncolor : str, optional
        Colour of the pattern's lines as hex with alpha; None for the default
        or for no pattern.
    edgecolor : str
        Edge colour as hex with alpha.
    linewidth : float
        Edge width in points.
    orient : {"vertical", "horizontal"}
        Direction of the bars.
    zorder : float
        Drawing order; higher is drawn on top.
    key : str, optional
        The series' own ID, from the artist's `gid`; clients may use it as the
        series key. None if the artist has none.
    xaxis, yaxis : str
        IDs of the axes the mark uses, as in `Axis.id`.
    """

    x: tuple[Any, ...]
    height: tuple[float, ...]
    bottom: tuple[float, ...]
    width: float = 0.8
    label: str | None = None
    color: str = "#000000ff"
    colors: tuple[str, ...] = ()
    pattern: str | None = None
    patterncolor: str | None = None
    edgecolor: str = "#00000000"
    linewidth: float = 0.0
    orient: Direction = "vertical"
    zorder: float = 1.0
    key: str | None = None
    xaxis: str = "x"
    yaxis: str = "y"


@dataclass(frozen=True)
class Area:
    """A filled area between two edges.

    Parameters
    ----------
    x : tuple
        Positions in data units, on the y axis if `orient` is "horizontal".
    height : tuple of float
        Height of the area above `bottom` at each position (negative where the
        top edge runs below the bottom edge).
    bottom : tuple of float
        The bottom edge.
    orient : {"vertical", "horizontal"}
        "horizontal": the area runs along the y axis (`fill_betweenx`), as
        Vega-Lite's `orient`; `height` and `bottom` are then on the x axis.
    label : str, optional
        Legend text. None if the area is not in the legend.
    color : str
        Fill colour as hex with alpha, "#rrggbbaa".
    pattern : str, optional
        Fill pattern, as in `Bar`.
    patterncolor : str, optional
        Colour of the pattern's lines, as in `Bar`.
    edgecolor : str, optional
        Edge colour as hex with alpha, None for no edge.
    linewidth : float
        Edge width in points.
    interpolate : {"linear", "step-after"}
        "step-after": each value holds until the next position.
    zorder : float
        Drawing order; higher is drawn on top.
    key : str, optional
        The series' own ID, from the artist's `gid`; clients may use it as the
        series key. None if the artist has none.
    xaxis, yaxis : str
        IDs of the axes the mark uses, as in `Axis.id`.
    """

    x: tuple[Any, ...]
    height: tuple[float, ...]
    bottom: tuple[float, ...]
    orient: Direction = "vertical"
    label: str | None = None
    color: str = "#000000ff"
    pattern: str | None = None
    patterncolor: str | None = None
    edgecolor: str | None = None
    linewidth: float = 1.0
    interpolate: Literal["linear", "step-after"] = "linear"
    zorder: float = 1.0
    key: str | None = None
    xaxis: str = "x"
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
        Fill colour as hex with alpha, "#rrggbbaa".
    colors : tuple of str
        Per-point fill colours as hex with alpha, if they differ (also when
        coloured by value); else empty.
    shape : str
        Marker shape, with Vega-Lite's names: "circle", "square", "diamond",
        "triangle-up", "triangle-down", "triangle-left", "triangle-right",
        "cross"; and Plotly's for shapes Vega-Lite lacks: "diamond-tall", "x",
        "cross-thin", "x-thin", "pentagon", "hexagon", "star". "custom" for
        another shape.
    edgecolor : str, optional
        Edge colour as hex with alpha; "face" for the fill colour; None for none.
    linewidth : float
        Edge width in points.
    classes : tuple of str
        Per point, the name of its class, from the legend entry of its colour
        (seaborn's `hue`); empty if the points have no classes.
    values : tuple of float
        Per point, the value its colour shows (`scatter(c=values)`); empty if
        the colours are not mapped from values.
    scale : Scale, optional
        How `values` map to colours. `colors` holds the result, for clients
        without colour scales.
    label : str, optional
        Legend text. None if the points are not in the legend.
    zorder : float
        Drawing order; higher is drawn on top.
    key : str, optional
        The series' own ID, from the artist's `gid`; clients may use it as the
        series key. None if the artist has none.
    xaxis, yaxis : str
        IDs of the axes the mark uses, as in `Axis.id`.
    """

    x: tuple[Any, ...]
    y: tuple[Any, ...]
    size: float = 36.0
    sizes: tuple[float, ...] = ()
    color: str = "#000000ff"
    colors: tuple[str, ...] = ()
    shape: str = "circle"
    edgecolor: str | None = "face"
    linewidth: float = 1.0
    classes: tuple[str, ...] = ()
    values: tuple[float, ...] = ()
    scale: Scale | None = None
    label: str | None = None
    zorder: float = 1.0
    key: str | None = None
    xaxis: str = "x"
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
        the low end of the range, or its high end for an upper limit.
    xlow, xhigh : tuple of float
        Ends of the horizontal error bars; empty if there are none.
    ylow, yhigh : tuple of float
        Ends of the vertical error bars; empty if there are none.
    lolims, uplims : tuple of bool
        Per point, as matplotlib's `errorbar`: True if the value is a lower limit
        (an arrow at the high end, `lolims`) or an upper limit (an arrow at the
        low end, `uplims`) of the vertical bar; empty if no point is a limit.
    xlolims, xuplims : tuple of bool
        The same for the horizontal bars: an arrow at the right or left end.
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
    key : str, optional
        The series' own ID, from the artist's `gid`; clients may use it as the
        series key. None if the artist has none.
    xaxis, yaxis : str
        IDs of the axes the mark uses, as in `Axis.id`.
    """

    x: tuple[Any, ...]
    y: tuple[Any, ...]
    xlow: tuple[Any, ...] = ()
    xhigh: tuple[Any, ...] = ()
    ylow: tuple[Any, ...] = ()
    yhigh: tuple[Any, ...] = ()
    lolims: tuple[bool, ...] = ()
    uplims: tuple[bool, ...] = ()
    xlolims: tuple[bool, ...] = ()
    xuplims: tuple[bool, ...] = ()
    color: str = "#000000ff"
    linewidth: float = 1.5
    capsize: float = 0.0
    capthick: float = 1.0
    label: str | None = None
    zorder: float = 2.0
    key: str | None = None
    xaxis: str = "x"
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
    offset : tuple of float
        Shift (right, up) in points from the position, as drawn, e.g. by
        `offset_copy`; a shift along the line can extend it past the plot.
    color : str
        Colour as hex with alpha, "#rrggbbaa".
    dash : str or tuple of float
        As in `Line`.
    linewidth : float
        Line width in points.
    label : str, optional
        Legend text. None if the rule is not in the legend.
    zorder : float
        Drawing order; higher is drawn on top.
    key : str, optional
        The series' own ID, from the artist's `gid`; clients may use it as the
        series key. None if the artist has none.
    xaxis, yaxis : str
        IDs of the axes the mark uses, as in `Axis.id`.
    """

    x: Any
    x2: Any
    y: Any
    y2: Any
    xref: Ref = "data"
    yref: Ref = "data"
    offset: tuple[float, float] = (0.0, 0.0)
    color: str = "#000000ff"
    dash: Dash = "solid"
    linewidth: float = 1.5
    label: str | None = None
    zorder: float = 2.0
    key: str | None = None
    xaxis: str = "x"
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
        Fill colour as hex with alpha, "#rrggbbaa"; None for no fill.
    pattern : str, optional
        Fill pattern, as in `Bar`.
    patterncolor : str, optional
        Colour of the pattern's lines, as in `Bar`.
    edgecolor : str, optional
        Edge colour as hex with alpha; None for no edge.
    linewidth : float
        Edge width in points.
    label : str, optional
        Legend text. None if the rectangle is not in the legend.
    zorder : float
        Drawing order; higher is drawn on top.
    key : str, optional
        The series' own ID, from the artist's `gid`; clients may use it as the
        series key. None if the artist has none.
    xaxis, yaxis : str
        IDs of the axes the mark uses, as in `Axis.id`.
    """

    x: Any
    x2: Any
    y: Any
    y2: Any
    xref: Ref = "data"
    yref: Ref = "data"
    color: str | None = "#000000ff"
    pattern: str | None = None
    patterncolor: str | None = None
    edgecolor: str | None = None
    linewidth: float = 1.0
    label: str | None = None
    zorder: float = 1.0
    key: str | None = None
    xaxis: str = "x"
    yaxis: str = "y"


@dataclass(frozen=True)
class Text:
    """A text at (x, y), optionally with an arrow to a point (`annotate`).

    Parameters
    ----------
    x, y : float or datetime.datetime
        Anchor of the text, in the units `xref` and `yref` name.
    text : str
        The text. An empty text with an arrow is an arrow alone, from (x, y) to
        (arrow_x, arrow_y), at the ends as drawn.
    xref, yref : {"data", "axes"}
        As in `Rule`.
    offset : tuple of float
        Shift (right, up) of the text in points from (x, y), as drawn, e.g. by
        `annotate` with `textcoords="offset points"` or by `offset_copy`.
    color : str
        Colour as hex with alpha, "#rrggbbaa".
    fontsize : float
        Font size in points.
    align : {"left", "center", "right"}
        Horizontal alignment at the anchor, as Vega-Lite's `align`.
    baseline : {"top", "middle", "bottom", "alphabetic"}
        Vertical alignment at the anchor, as Vega-Lite's `baseline`.
    rotation : float
        Angle in degrees, counter-clockwise.
    arrow_x, arrow_y : float or datetime.datetime, optional
        The point the arrow points to, in data units; None for no arrow.
    arrowhead, arrowtail : {"none", "open", "filled"}
        The arrow's end at the point and at the text: no head, an open head
        (lines), or a filled head.
    arrowcolor : str, optional
        Colour of the arrow as hex with alpha.
    arrowwidth : float, optional
        Line width of the arrow in points; None for the client's default.
    zorder : float
        Drawing order; higher is drawn on top.
    key : str, optional
        The series' own ID, from the artist's `gid`; clients may use it as the
        series key. None if the artist has none.
    xaxis, yaxis : str
        IDs of the axes the mark uses, as in `Axis.id`.
    """

    x: Any
    y: Any
    text: str
    xref: Ref = "data"
    yref: Ref = "data"
    offset: tuple[float, float] = (0.0, 0.0)
    color: str = "#000000ff"
    fontsize: float = 10.0
    align: Literal["left", "center", "right"] = "left"
    baseline: Literal["top", "middle", "bottom", "alphabetic"] = "alphabetic"
    rotation: float = 0.0
    arrow_x: Any = None
    arrow_y: Any = None
    arrowhead: Literal["none", "open", "filled"] = "none"
    arrowtail: Literal["none", "open", "filled"] = "none"
    arrowcolor: str | None = None
    arrowwidth: float | None = None
    zorder: float = 3.0
    key: str | None = None
    xaxis: str = "x"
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
        Fill colour as hex with alpha, "#rrggbbaa".
    edgecolor : str, optional
        Edge colour as hex with alpha; None for no edge.
    linewidth : float
        Edge width in points.
    label : str, optional
        Legend text. None if the slice is not in the legend.
    zorder : float
        Drawing order; higher is drawn on top.
    key : str, optional
        The series' own ID, from the artist's `gid`; clients may use it as the
        series key. None if the artist has none.
    xaxis, yaxis : str
        IDs of the axes the mark uses, as in `Axis.id`.
    """

    x: float
    y: float
    radius: float
    theta: float
    theta2: float
    inner_radius: float = 0.0
    color: str = "#000000ff"
    edgecolor: str | None = None
    linewidth: float = 1.0
    label: str | None = None
    zorder: float = 1.0
    key: str | None = None
    xaxis: str = "x"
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
    color : str, optional
        Fill colour of the boxes as hex with alpha, "#rrggbbaa"; None for no fill.
    edgecolor : str
        Colour of the box outlines, whiskers and caps as hex with alpha.
    label : str, optional
        Legend text. None if the boxes are not in the legend.
    zorder : float
        Drawing order; higher is drawn on top.
    key : str, optional
        The series' own ID, from the artist's `gid`; clients may use it as the
        series key. None if the artist has none.
    xaxis, yaxis : str
        IDs of the axes the mark uses, as in `Axis.id`.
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
    orient: Direction = "vertical"
    color: str | None = None
    edgecolor: str = "#000000ff"
    label: str | None = None
    zorder: float = 2.0
    key: str | None = None
    xaxis: str = "x"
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
        Centre of each column in data units: floats, `datetime.datetime` on a
        date axis, or names on a category axis.
    y : tuple
        Centre of each row in data units, from the lowest up; names on a
        category axis.
    values : tuple of tuple of float
        A row of values per row, from the lowest row up; None for an empty cell.
    xedges, yedges : tuple
        Edges of the columns and rows in data units, one more than columns or
        rows; on a category axis, in category positions (-0.5, 0.5, ...).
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
    key : str, optional
        The series' own ID, from the artist's `gid`; clients may use it as the
        series key. None if the artist has none.
    xaxis, yaxis : str
        IDs of the axes the mark uses, as in `Axis.id`.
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
    key: str | None = None
    xaxis: str = "x"
    yaxis: str = "y"


@dataclass(frozen=True)
class Group:
    """Marks that belong together, e.g. a stack of bars.

    A client that does not know the kind draws the parts. The core kinds and
    their `attrs`:

    - "stack": bars or areas on each other. No attrs.
    - "dodge": bars side by side. Every part has the shared positions as `x`;
      a client sets the parts one bar width apart, in their order, centred on
      `x`, as Vega-Lite's `xOffset`. Drawn alone, they overlap. No attrs.
    - "with_errors": a mark and its `ErrorBar`. No attrs.
    - "stem": the `Point` heads, a `Rule` per stem, and the base `Rule` if
      drawn. No attrs.
    - "pie": `Arc` slices with one centre, in drawing order. No attrs.
    - "histogram": a `Bar` per data set, one bar per bin. attrs "bins" (the
      bin edges, one more than the bars) and "counts" (a tuple of counts per
      data set, before any density scaling). Not read yet.
    - "facets": small multiples that a library draws on one Axes, a `Group`
      per panel. attrs "by" (what the panels split by) and "values" (the
      value of each panel, in the order of the parts). Panels on separate
      Axes are charts with a `Chart.grid_position` instead. Not read yet.

    A library's own kind is namespaced, such as "mylib.waterfall", and its
    library documents its attrs, e.g. {"steps": ..., "total": ...}.

    Parameters
    ----------
    kind : str
        What the group is: a core kind, or "library.kind".
    marks : tuple of Mark
        The parts, each a complete mark that a client can draw alone.
    attrs : mapping
        The data behind the group that its parts do not show, as Pandoc's Div
        attributes: str keys and JSON values (numbers, str, bool, None, tuples
        and mappings of these). Lists become tuples.
    """

    kind: str
    marks: tuple[Mark, ...]
    attrs: Mapping[str, Any] = field(default_factory=dict, hash=False)

    def __post_init__(self) -> None:
        """Keep the attrs with their lists as tuples."""
        object.__setattr__(self, "attrs", _frozen(dict(self.attrs)))


@dataclass(frozen=True)
class LegendEntry:
    """One item of a legend: a sample symbol and its text.

    An entry names the marks with the same `label`, as a Plotly trace's `name`
    does; an entry no mark carries is shown in the legend only.

    Parameters
    ----------
    label : str
        Text of the entry.
    symbol : {"line", "bar", "area", "point", "rule", "rect"}
        What the sample draws.
    color : str
        Colour of the sample as hex with alpha, "#rrggbbaa".
    dash : str or tuple of float, optional
        As in `Line`, for a line sample; None for no line.
    shape : str, optional
        Marker shape as in `Point`, for a point sample or a line with markers.
    group : str, optional
        Title of the group the entry belongs to, as Plotly's `legendgrouptitle`;
        None if the legend has no groups.
    """

    label: str
    symbol: Symbol = "line"
    color: str = "#000000ff"
    dash: Dash | None = None
    shape: str | None = None
    group: str | None = None


@dataclass(frozen=True)
class Legend:
    """A legend: entries, or a colour bar.

    Parameters
    ----------
    entries : tuple of LegendEntry
        The entries in the legend's order; empty for a colour bar.
    title : str, optional
        Legend title. None if it has none.
    orient : str
        Where the legend stands, as Vega-Lite's legend `orient`: "top-left",
        "top-right", "bottom-left", "bottom-right" inside the plot; "left",
        "right", "top", "bottom" outside it; "none" anywhere else, at `x`, `y`.
    x, y : float, optional
        Top-left corner of the legend box at the last draw, in axes fractions
        (figure fractions for a figure legend). None if not drawn.
    columns : int
        Number of columns of entries.
    frame : bool
        If True, the legend has a frame.
    scale : Scale, optional
        A colour bar: how values map to colours. None for a legend of entries.
    """

    entries: tuple[LegendEntry, ...] = ()
    title: str | None = None
    orient: str = "top-right"
    x: float | None = None
    y: float | None = None
    columns: int = 1
    frame: bool = True
    scale: Scale | None = None


Mark = Union[  # noqa: UP007 - a runtime alias on Python 3.10
    Line, Bar, Area, Point, ErrorBar, Box, Rule, Rect, Text, Arc, Heatmap, Group
]


@dataclass(frozen=True)
class Chart:
    """One matplotlib Axes: its axes, marks and texts.

    Parameters
    ----------
    axes : tuple of Axis
        The axes: "x" and "y" first, then twin axes such as "y2".
    marks : tuple of Mark
        The marks in drawing order: first those on the main axes, then those on
        twin axes.
    title : str
        Text of the axes title.
    legends : tuple of Legend
        The legends of the Axes and of its twins, in drawing order, and its
        colour bars.
    unread : tuple of str
        Artists the reader could not read, one description each.
    grid_position : tuple of int, optional
        Cells of the figure's subplot grid the chart takes: (row_start,
        row_stop, col_start, col_stop), 0-based and half-open as table blocks,
        rows from the top. None if the Axes is not on a grid (`add_axes`) or on
        a nested grid (`subgridspec`).
    grid_shape : tuple of int, optional
        Number of rows and columns of that grid; None with `grid_position`.
    attrs : mapping
        Facts of a library that chartir has no field for, under keys
        namespaced as "library.name", e.g. "mylib.date_format". str keys and
        JSON values, as `Group.attrs`; lists become tuples. The reader leaves
        them empty; a filter adds them. Clients ignore attrs they do not know.
    """

    axes: tuple[Axis, ...]
    marks: tuple[Mark, ...] = ()
    title: str = ""
    legends: tuple[Legend, ...] = ()
    unread: tuple[str, ...] = ()
    grid_position: tuple[int, int, int, int] | None = None
    grid_shape: tuple[int, int] | None = None
    attrs: Mapping[str, Any] = field(default_factory=dict, hash=False)

    def __post_init__(self) -> None:
        """Keep the attrs with their lists as tuples."""
        object.__setattr__(self, "attrs", _frozen(dict(self.attrs)))

    def axis(self, id: str) -> Axis | None:
        """Return the axis with this ID, or None if the chart has none.

        Parameters
        ----------
        id : str
            The axis ID, e.g. "x", "y2".
        """
        found = next((axis for axis in self.axes if axis.id == id), None)
        return found

    def replace_axis(self, axis: Axis) -> Chart:
        """Return the chart with `axis` in place of the axis that has its ID.

        Parameters
        ----------
        axis : Axis
            The new axis.
        """
        if self.axis(axis.id) is None:
            msg = f"the chart has no axis {axis.id!r}"
            raise ValueError(msg)
        axes = tuple(axis if a.id == axis.id else a for a in self.axes)
        return dataclasses.replace(self, axes=axes)

    @property
    def x(self) -> Axis:
        """The main x axis."""
        axis = self.axis("x")
        assert axis is not None, "a chart has an x axis"
        return axis

    @property
    def y(self) -> Axis:
        """The main y axis."""
        axis = self.axis("y")
        assert axis is not None, "a chart has a y axis"
        return axis


# Tables ------------------------------------------------------------------------------

#: Alignment of text in a cell, as Vega-Lite's `align`.
Align = Literal["left", "center", "right"]
#: Vertical alignment of text in a cell, as `Text.baseline`.
Baseline = Literal["top", "middle", "bottom"]


@dataclass(frozen=True)
class Inline:
    """A run of text in one style, as Pandoc's inline elements name them.

    Parameters
    ----------
    text : str
        The text; a run that is a newline character alone is a line break.
    strong : bool
        If True, the run is bold.
    emph : bool
        If True, the run is italic.
    script : {"superscript", "subscript"}, optional
        Raised or lowered text; None for normal text.
    """

    text: str
    strong: bool = False
    emph: bool = False
    script: Literal["superscript", "subscript"] | None = None


@dataclass(frozen=True)
class Note:
    """A footnote below a table, which cells refer to by its mark.

    Parameters
    ----------
    mark : str
        The mark, e.g. "1" or "a".
    content : tuple of Inline
        The text of the note.
    """

    mark: str
    content: tuple[Inline, ...] = ()


@dataclass(frozen=True)
class Border:
    """A line on one side of a cell.

    Parameters
    ----------
    width : float
        Width in points.
    color : str
        Colour as hex with alpha, "#rrggbbaa".
    """

    width: float
    color: str = "#000000ff"


@dataclass(frozen=True)
class Edges:
    """The lines on the four sides of a cell; None for no line.

    Parameters
    ----------
    top, bottom, left, right : Border, optional
        The line on each side.
    """

    top: Border | None = None
    bottom: Border | None = None
    left: Border | None = None
    right: Border | None = None


@dataclass(frozen=True)
class CellStyle:
    """How a cell is drawn, resolved: no rules, no inheritance.

    Parameters
    ----------
    background : str, optional
        Fill as hex with alpha, "#rrggbbaa"; None for none.
    color : str, optional
        Colour of the text, as hex with alpha; None for the default.
    bold : bool
        If True, the text is bold.
    italic : bool
        If True, the text is italic.
    fontsize : float, optional
        Font size in points; None for the default.
    fontfamily : str, optional
        Font family; None for the default.
    align : {"left", "center", "right"}, optional
        Horizontal alignment; None for the column's alignment.
    baseline : {"top", "middle", "bottom"}, optional
        Vertical alignment; None for the default.
    indent : float
        Indent of the text in em, e.g. 1.0 for a child row's label.
    edges : Edges, optional
        Lines on the sides of the cell; None for none.
    """

    background: str | None = None
    color: str | None = None
    bold: bool = False
    italic: bool = False
    fontsize: float | None = None
    fontfamily: str | None = None
    align: Align | None = None
    baseline: Baseline | None = None
    indent: float = 0.0
    edges: Edges | None = None


@dataclass(frozen=True)
class Cell:
    """A cell of a table: its value, its text as drawn and its style.

    Parameters
    ----------
    text : str
        The text as drawn, plain.
    value : object, optional
        The data value: a number, a `datetime.datetime`, a str or a bool; None if
        the cell is empty or holds no value (a label, a missing number).
    format : str, optional
        The format string that gives `text` from `value`, with the value as x, as
        `Axis.format` (e.g. "{x:,.1f}"); None if not known.
    content : tuple of Inline
        The text with its styles, if parts of it are styled; empty otherwise.
    rowspan, colspan : int
        Number of rows and columns the cell covers.
    style : CellStyle
        How the cell is drawn.
    notes : tuple of str
        Marks of the footnotes (`Table.notes`) the cell refers to.
    """

    text: str = ""
    value: Any = None
    format: str | None = None
    content: tuple[Inline, ...] = ()
    rowspan: int = 1
    colspan: int = 1
    style: CellStyle = CellStyle()
    notes: tuple[str, ...] = ()


@dataclass(frozen=True)
class Row:
    """A row of cells, left to right, label cells first.

    A row holds a cell for every column it does not share with a cell above
    that spans down into it.

    Parameters
    ----------
    cells : tuple of Cell
        The cells.
    key : object, optional
        The row's data key as given: a body row's index label (a tuple for
        several levels; keys may repeat), a title row's label. None if none.
    level : int
        Nesting level of a body row: 0 at the top, 1 for a child row, ...
    spacer : bool
        If True, an empty row that separates groups; it holds no data.
    height : float, optional
        Height in points as drawn; None if not known.
    """

    cells: tuple[Cell, ...]
    key: Any = None
    level: int = 0
    spacer: bool = False
    height: float | None = None


@dataclass(frozen=True)
class Body:
    """A group of rows, as Pandoc's `TableBody`.

    Parameters
    ----------
    rows : tuple of Row
        The rows of the group, spacer rows included.
    head : tuple of Row
        Title rows above the group (Pandoc's intermediate head).
    """

    rows: tuple[Row, ...] = ()
    head: tuple[Row, ...] = ()


@dataclass(frozen=True)
class ColSpec:
    """A drawn column: its alignment, width and data key.

    Parameters
    ----------
    align : {"left", "center", "right"}, optional
        Alignment of the column; None for the format's default.
    width : float, optional
        Width as a fraction of the table's width; None if not known.
    key : object, optional
        The column's data key as given, as a JSON value: a number, a str, a
        `datetime.datetime`, or a tuple for several header levels, e.g.
        ("2025", "Q1"). None for label and spacer columns.
    start : datetime.datetime, optional
        The start of the period the column shows, if it shows one; with
        `time_unit` it gives the period, whatever form `key` has.
    kind : {"number", "date", "category"}, optional
        What the keys of the data columns are, as an axis's unit kind.
    time_unit : str, optional
        The period the column shows, e.g. "quarter", as `Axis.time_unit`.
    spacer : bool
        If True, an empty column that separates groups; it holds no data.
    """

    align: Align | None = None
    width: float | None = None
    key: Any = None
    start: datetime.datetime | None = None
    kind: UnitKind | None = None
    time_unit: str | None = None
    spacer: bool = False


@dataclass(frozen=True)
class Table:
    """A table as drawn, structured as Pandoc's `Table`.

    The drawn grid (`mplbridge.table.grid`) is, from the top: the head rows,
    then for each body its title rows and its rows, then the foot rows; from the
    left: the label columns, then the other columns in drawn order. Every row
    has a cell for each column, label columns included, so the grid is a
    rectangle.

    Parameters
    ----------
    colspecs : tuple of ColSpec
        One per drawn column, label columns first.
    head : tuple of Row
        The header rows, from the top, one per header level.
    bodies : tuple of Body
        The groups of rows.
    foot : tuple of Row
        Rows below the bodies.
    row_head_columns : int
        Number of label columns (Pandoc's `RowHeadColumns`), the same for every
        body.
    caption : tuple of Inline
        A caption, for formats that place one; often empty, since the figure's
        texts hold the title.
    notes : tuple of Note
        The footnotes below the table.
    key : str, optional
        The table's key, e.g. the artist's gid, as a mark's `key`.
    bbox : tuple of float, optional
        Left, bottom, width and height in figure fractions; None if not known.
    unread : tuple of str
        What the reader could not read of the table, e.g. its layers.
    """

    colspecs: tuple[ColSpec, ...]
    head: tuple[Row, ...] = ()
    bodies: tuple[Body, ...] = ()
    foot: tuple[Row, ...] = ()
    row_head_columns: int = 0
    caption: tuple[Inline, ...] = ()
    notes: tuple[Note, ...] = ()
    key: str | None = None
    bbox: tuple[float, float, float, float] | None = None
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
    legends : tuple of Legend
        Legends of the whole figure (`Figure.legend`); their `x` and `y` are
        figure fractions.
    tables : tuple of Table
        The tables of the figure, in drawing order.
    unread : tuple of str
        What the reader could not read outside the charts.
    version : str
        Version of chartir.
    """

    charts: tuple[Chart, ...]
    size: tuple[float, float] = (6.4, 4.8)
    meta: dict[str, Any] = field(default_factory=dict, hash=False)
    legends: tuple[Legend, ...] = ()
    tables: tuple[Table, ...] = ()
    unread: tuple[str, ...] = ()
    version: str = VERSION


# JSON form ---------------------------------------------------------------------------

#: The chartir classes by name, as the JSON form's "node" names them.
CLASSES: dict[str, Any] = {
    cls.__name__: cls
    for cls in (
        Axis,
        Line,
        Bar,
        Area,
        Point,
        ErrorBar,
        Rule,
        Rect,
        Text,
        Arc,
        Box,
        Scale,
        Heatmap,
        Group,
        LegendEntry,
        Legend,
        Inline,
        Note,
        Border,
        Edges,
        CellStyle,
        Cell,
        Row,
        Body,
        ColSpec,
        Table,
        Chart,
        Figure,
    )
}


def to_dict(node: Any) -> Any:
    """Return the JSON form of a chartir node: dicts, lists, str, numbers and null.

    Each node is a dict with its class name under "node". A date is
    ``{"date": "2024-01-31T00:00:00"}``; a missing number (NaN) is null.

    Parameters
    ----------
    node : object
        A `Figure`, `Chart`, mark or `Axis`, or a value inside one.
    """
    if dataclasses.is_dataclass(node) and not isinstance(node, type):
        found = {"node": type(node).__name__}
        found.update(
            {f.name: to_dict(getattr(node, f.name)) for f in dataclasses.fields(node)}
        )
        return found
    if isinstance(node, (tuple, list)):
        return [to_dict(item) for item in node]
    if isinstance(node, dict):
        return {str(key): to_dict(value) for key, value in node.items()}
    if isinstance(node, datetime.datetime):
        return {"date": node.isoformat()}
    if isinstance(node, float) and math.isnan(node):
        return None
    return node


def from_dict(data: Any) -> Any:
    """Return the chartir node of a JSON form that `to_dict` made.

    A `Figure` of another major version than this package's raises `ValueError`.
    A null in a list of numbers becomes NaN; elsewhere it is None.

    Parameters
    ----------
    data : dict
        The JSON form.
    """
    if isinstance(data, dict) and data.get("node") == "Figure":
        version = str(data.get("version", ""))
        if version.split(".")[0] != VERSION.split(".")[0] or not version:
            msg = f"chartir {version!r} cannot be read by chartir {VERSION}"
            raise ValueError(msg)
        if version == "0.2":
            data = {**data, "charts": [_chart_02(c) for c in data.get("charts", [])]}
    node = _decode(data, "Any")
    return node


def to_json(node: Any, **options: Any) -> str:
    """Return the JSON form of a chartir node as text.

    Parameters
    ----------
    node : object
        As in `to_dict`.
    **options
        Passed to `json.dumps`, e.g. ``indent=2``.
    """
    text = json.dumps(to_dict(node), allow_nan=False, **options)
    return text


def from_json(text: str) -> Any:
    """Return the chartir node of a JSON text that `to_json` made.

    Parameters
    ----------
    text : str
        The JSON text.
    """
    return from_dict(json.loads(text))


def _decode(data: Any, annotation: str) -> Any:
    """Return a value of the JSON form as chartir holds it, given its type hint."""
    if isinstance(data, dict) and set(data) == {"date"}:
        return datetime.datetime.fromisoformat(data["date"])
    if isinstance(data, dict) and data.get("node") in CLASSES:
        cls = CLASSES[data["node"]]
        hints = {f.name: str(f.type) for f in dataclasses.fields(cls)}
        values = {
            name: _decode(value, hints[name])
            for name, value in data.items()
            if name in hints
        }
        return cls(**values)
    if isinstance(data, dict):
        return {key: _decode(value, "Any") for key, value in data.items()}
    if isinstance(data, list):
        inner = _element(annotation)
        items = tuple(_decode(item, inner) for item in data)
        if annotation.startswith("tuple") or annotation == "Any":
            return items
        return list(items)
    if data is None and annotation in ("float", "Any_number"):
        return math.nan
    return data


def _chart_02(chart: dict[str, Any]) -> dict[str, Any]:
    """Return a chart of chartir 0.2 with its `legend` and `legend_order` as legends.

    An entry takes its colour and symbol from the first mark with its label.
    """
    chart = dict(chart)
    shown, order = chart.pop("legend", False), chart.pop("legend_order", [])
    if not shown:
        return chart
    marks: list[dict[str, Any]] = []

    def leaves(items: list[Any]) -> None:
        for mark in items:
            if mark.get("node") == "Group":
                leaves(mark.get("marks", []))
            else:
                marks.append(mark)

    leaves(chart.get("marks", []))
    symbols = {"Line": "line", "Bar": "bar", "Area": "area", "Point": "point"}
    labels = order or [m["label"] for m in marks if m.get("label")]
    entries = []
    for label in labels:
        mark = next((m for m in marks if m.get("label") == label), {})
        entry = {
            "node": "LegendEntry",
            "label": label,
            "symbol": symbols.get(mark.get("node", ""), "rect"),
            "color": mark.get("color") or "#000000ff",
        }
        entries.append(entry)
    chart["legends"] = [{"node": "Legend", "entries": entries}]
    return chart


def _frozen(value: Any) -> Any:
    """Return a JSON value with lists as tuples, so it compares after a round trip."""
    if isinstance(value, (list, tuple)):
        return tuple(_frozen(item) for item in value)
    if isinstance(value, dict):
        return {str(key): _frozen(item) for key, item in value.items()}
    return value


def _element(annotation: str) -> str:
    """Return the type hint of the items of a tuple type hint."""
    if not annotation.startswith("tuple["):
        return "Any"
    inner = annotation[len("tuple[") : -1]
    inner = inner.removesuffix(", ...")
    if inner in ("Any", "float"):
        return "Any_number" if inner == "Any" else "float"
    return inner
