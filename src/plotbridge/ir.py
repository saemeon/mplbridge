"""plotir: the neutral chart format that readers produce and clients consume."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Union

__all__ = [
    "VERSION",
    "Area",
    "Axis",
    "Bar",
    "Chart",
    "ErrorBar",
    "Figure",
    "Group",
    "Line",
    "Mark",
    "Point",
]

#: Version of the plotir format.
VERSION = "0.1"

#: Unit kind of an axis: what its values are.
UnitKind = Literal["number", "date", "category"]


@dataclass(frozen=True)
class Axis:
    """One axis of a chart.

    Parameters
    ----------
    id : str
        Name the marks use for the axis: "x", "y" (or "y2" later).
    unit : {"number", "date", "category"}
        What the values on the axis are.
    limits : tuple, optional
        Ends of the axis as drawn, in data units: floats, `datetime.datetime` on
        a date axis, positions (0, 1, ...) on a category axis. None if not read.
    categories : tuple of str
        Category axis: the names in the order of their positions.
    label : str
        Text of the axis label.
    """

    id: str
    unit: UnitKind = "number"
    limits: tuple[Any, Any] | None = None
    categories: tuple[str, ...] = ()
    label: str = ""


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
    zorder : float
        Drawing order; higher is drawn on top.
    """

    x: tuple[Any, ...]
    y: tuple[Any, ...]
    label: str | None = None
    color: str = "#000000"
    linestyle: str = "-"
    linewidth: float = 1.5
    marker: str | None = None
    zorder: float = 2.0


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


@dataclass(frozen=True)
class Group:
    """Marks that belong together, e.g. a stack of bars.

    Parameters
    ----------
    kind : str
        What the group is: "stack" (bars or areas on each other), "dodge" (bars
        side by side), "with_errors" (a mark and its `ErrorBar`), or a
        library's own name such as "mylib.waterfall".
    marks : tuple of Mark
        The parts, each a complete mark that a client can draw alone.
    """

    kind: str
    marks: tuple[Mark, ...]


Mark = Union[Line, Bar, Area, Point, ErrorBar, Group]  # noqa: UP007 - a runtime alias on Python 3.10


@dataclass(frozen=True)
class Chart:
    """One matplotlib Axes: its axes, marks and texts.

    Parameters
    ----------
    x, y : Axis
        The x and y axes.
    marks : tuple of Mark
        The marks in drawing order.
    title : str
        Text of the axes title.
    legend : bool
        If True, the chart shows a legend.
    unread : tuple of str
        Artists the reader could not read, one description each.
    """

    x: Axis
    y: Axis
    marks: tuple[Mark, ...] = ()
    title: str = ""
    legend: bool = False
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
        Version of plotir.
    """

    charts: tuple[Chart, ...]
    size: tuple[float, float] = (6.4, 4.8)
    meta: dict[str, Any] = field(default_factory=dict)
    version: str = VERSION
