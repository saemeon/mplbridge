"""Read a matplotlib figure into plotir."""

from __future__ import annotations

import datetime
from typing import Any

import numpy as np
from matplotlib.axes import Axes
from matplotlib.axis import Axis as MplAxis
from matplotlib.category import StrCategoryConverter
from matplotlib.colors import to_hex
from matplotlib.container import BarContainer
from matplotlib.figure import Figure as MplFigure

from plotbridge import ir

__all__ = ["read_axes", "read_figure", "relate"]


def read_figure(fig: MplFigure) -> ir.Figure:
    """Return the plotir of a matplotlib figure.

    Parameters
    ----------
    fig : matplotlib.figure.Figure
        The figure to read.
    """
    charts = tuple(read_axes(ax) for ax in fig.axes)
    width, height = fig.get_size_inches()
    figure = ir.Figure(charts=charts, size=(float(width), float(height)))
    return figure


def read_axes(ax: Axes) -> ir.Chart:
    """Return the plotir of one matplotlib Axes.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
        The Axes to read.
    """
    x = _axis(ax.xaxis, "x", ax.get_xlim(), ax.get_xlabel())
    y = _axis(ax.yaxis, "y", ax.get_ylim(), ax.get_ylabel())
    marks: list[ir.Mark] = []
    unread: list[str] = []
    in_containers = set()
    for container in ax.containers:
        in_containers.update(id(artist) for artist in container)
        if isinstance(container, BarContainer):
            marks.append(_bar(container, x))
        else:
            unread.append(type(container).__name__)
    for line in ax.lines:
        if id(line) in in_containers:
            continue
        if line.get_transform() != ax.transData:
            unread.append(f"Line2D not in data coordinates ({line.get_label()})")
            continue
        marks.append(_line(line, x))
    chart = ir.Chart(
        x=x,
        y=y,
        marks=tuple(relate(marks)),
        title=ax.get_title(),
        legend=ax.get_legend() is not None,
        unread=tuple(unread),
    )
    return chart


def relate(marks: list[ir.Mark]) -> list[ir.Mark]:
    """Wrap bars that stack on each other in a `Group` of kind "stack".

    A run of two or more bar series forms a stack if each starts where the ones
    before it end, at every position. Only bars with positive heights are
    checked; other marks pass unchanged.

    Parameters
    ----------
    marks : list of Mark
        Marks in drawing order.
    """
    bars = [m for m in marks if isinstance(m, ir.Bar)]
    if len(bars) < 2 or not _is_stack(bars):
        return marks
    group = ir.Group(kind="stack", marks=tuple(bars))
    first = next(i for i, m in enumerate(marks) if isinstance(m, ir.Bar))
    related: list[ir.Mark] = [m for m in marks if not isinstance(m, ir.Bar)]
    related.insert(first, group)
    return related


def _is_stack(bars: list[ir.Bar]) -> bool:
    tops: dict[Any, float] = {}
    for bar in bars:
        for x, height, bottom in zip(bar.x, bar.height, bar.bottom, strict=True):
            if height < 0 or not np.isclose(bottom, tops.get(x, 0.0)):
                return False
            tops[x] = bottom + height
    return any(any(b != 0 for b in bar.bottom) for bar in bars)


def _axis(axis: MplAxis, name: str, limits: tuple[float, float], label: str) -> ir.Axis:
    converter = _converter(axis)
    if isinstance(converter, StrCategoryConverter):
        # private API: UnitData keeps the names by position only in `_mapping`
        mapping = axis.get_units()._mapping
        categories = tuple(sorted(mapping, key=mapping.__getitem__))
        return ir.Axis(name, "category", _floats(limits), categories, label)
    if converter is not None and type(converter).__module__ == "matplotlib.dates":
        low, high = _dates(list(limits))
        return ir.Axis(name, "date", (low, high), label=label)
    return ir.Axis(name, "number", _floats(limits), label=label)


def _converter(axis: MplAxis) -> Any:
    get = getattr(axis, "get_converter", None)  # matplotlib >= 3.10
    return get() if get is not None else axis.converter


def _floats(limits: tuple[float, float]) -> tuple[float, float]:
    return (float(limits[0]), float(limits[1]))


def _values(values: Any, axis: ir.Axis) -> tuple[Any, ...]:
    array = np.asarray(values)
    if axis.unit == "date":
        return tuple(_datetime(v) for v in array.astype("datetime64[us]").tolist())
    if axis.unit == "category":
        return tuple(str(v) for v in array.tolist())
    return tuple(float(v) for v in array.tolist())


def _datetime(value: Any) -> datetime.datetime:
    if isinstance(value, datetime.datetime):
        return value
    return datetime.datetime(value.year, value.month, value.day)


def _label(label: str | None) -> str | None:
    return None if not label or label.startswith("_") else label


def _line(line: Any, x: ir.Axis) -> ir.Line:
    marker = line.get_marker()
    mark = ir.Line(
        x=_values(line.get_xdata(orig=True), x),
        y=tuple(float(v) for v in np.asarray(line.get_ydata(), dtype=float)),
        label=_label(line.get_label()),
        color=to_hex(line.get_color()),
        linestyle=line.get_linestyle(),
        linewidth=float(line.get_linewidth()),
        marker=None if marker in (None, "None", "", " ") else str(marker),
        zorder=float(line.get_zorder()),
    )
    return mark


def _bar(container: BarContainer, x: ir.Axis) -> ir.Bar:
    patches = list(container.patches)
    centres = [p.get_x() + p.get_width() / 2 for p in patches]
    if x.unit == "category":
        positions = [x.categories[round(c)] for c in centres]
    elif x.unit == "date":
        positions = list(_dates(centres))
    else:
        positions = [float(c) for c in centres]
    first = patches[0]
    mark = ir.Bar(
        x=tuple(positions),
        height=tuple(float(v) for v in np.asarray(container.datavalues, dtype=float)),
        bottom=tuple(float(p.get_y()) for p in patches),
        width=float(first.get_width()),
        label=_label(container.get_label()),
        color=to_hex(first.get_facecolor()),
        edgecolor=to_hex(first.get_edgecolor(), keep_alpha=True),
        linewidth=float(first.get_linewidth()),
        orient=container.orientation or "vertical",
        zorder=float(first.get_zorder()),
    )
    return mark


def _dates(numbers: list[float]) -> list[datetime.datetime]:
    from matplotlib.dates import num2date

    return [num2date(n).replace(tzinfo=None) for n in numbers]
