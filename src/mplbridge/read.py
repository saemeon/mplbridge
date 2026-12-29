"""Read a matplotlib figure into chartir."""

from __future__ import annotations

import dataclasses
import datetime
import itertools
import re
import typing
from collections.abc import Callable, Sequence
from typing import Any

import numpy as np
from matplotlib.axes import Axes
from matplotlib.axis import Axis as MplAxis
from matplotlib.category import StrCategoryConverter
from matplotlib.collections import (
    FillBetweenPolyCollection,
    LineCollection,
    PathCollection,
    PolyCollection,
    PolyQuadMesh,
    QuadMesh,
)
from matplotlib.colors import to_rgba
from matplotlib.container import BarContainer, ErrorbarContainer, StemContainer
from matplotlib.dates import DateConverter
from matplotlib.figure import Figure as MplFigure
from matplotlib.legend import Legend as MplLegend
from matplotlib.lines import AxLine
from matplotlib.markers import MarkerStyle
from matplotlib.patches import FancyArrowPatch, StepPatch, Wedge
from matplotlib.quiver import Quiver

from mplbridge import ir

__all__ = ["Filter", "Inverse", "TableFilter", "read_axes", "read_figure", "relate"]


#: A filter: takes an Axes and the chart read from it, returns the chart to keep.
Filter = Callable[[Axes, ir.Chart], ir.Chart]
#: A table filter: takes an Axes and a table read from it, returns the table to keep.
TableFilter = Callable[[Axes, ir.Table], ir.Table]


def read_figure(
    fig: MplFigure,
    filters: Sequence[Filter] = (),
    table_filters: Sequence[TableFilter] = (),
) -> ir.Figure:
    """Return the chartir of a matplotlib figure.

    A twin Axes is read with the Axes it belongs to: `twinx` as its y2 axis,
    `twiny` as its x2 axis. Colour bars are left out: a `Heatmap` holds its
    colour scale. A table that a library's `__crawl__` returns goes to
    `Figure.tables`; an Axes that holds such tables and no marks gives no chart.

    Parameters
    ----------
    fig : matplotlib.figure.Figure
        The figure to read.
    filters : sequence of callable
        Functions ``filter(ax, chart) -> chart``, applied in order to each chart,
        as `read_axes` does.
    table_filters : sequence of callable
        Functions ``filter(ax, table) -> table``, applied in order to each table.
    """
    twins = {id(twin) for ax in fig.axes for twin, _ in _twins(ax)}
    charts: list[ir.Chart] = []
    tables: list[ir.Table] = []
    unread: list[str] = []
    for ax in fig.axes:
        if id(ax) in twins or ax.get_label() == "<colorbar>":
            continue
        found: list[ir.Table] = []
        chart = _read_axes(ax, filters, found)
        for table in found:
            for keep in table_filters:
                table = keep(ax, table)
            tables.append(table)
        if found and not chart.marks and not chart.legends:
            unread += [f"{_name(ax)}: {what}" for what in chart.unread]
        else:
            charts.append(chart)
    width, height = fig.get_size_inches()
    if fig.legends:
        _drawn(fig)
    legends = tuple(_legend(lg, fig.bbox) for lg in fig.legends if lg.get_visible())
    figure = ir.Figure(
        charts=tuple(charts),
        size=(float(width), float(height)),
        legends=legends,
        tables=tuple(tables),
        unread=tuple(unread),
    )
    return figure


def read_axes(ax: Axes, filters: Sequence[Filter] = ()) -> ir.Chart:
    """Return the chartir of one matplotlib Axes and its twins, if it has any.

    A library extends the reader in two ways. A `Container` (`ax.add_container`)
    or an artist with a method ``__crawl__(x, y)`` is read by that method: it
    gets the `ir.Axis` of x and y and returns a chartir mark (a `Group` for
    several), an `ir.Table`, or None to leave it out; the artists of such a
    container are not read again. A filter gets the Axes and the chart read from
    it and returns a changed chart, e.g. with what the library noted on the Axes.
    Tables belong to the figure: `read_figure` reads them, and here each is
    noted in `unread`.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
        The Axes to read.
    filters : sequence of callable
        Functions ``filter(ax, chart) -> chart``, applied in order.
    """
    found: list[ir.Table] = []
    chart = _read_axes(ax, filters, found)
    if found:
        notes = [f"table ({t.key or 'no key'}): read by read_figure" for t in found]
        chart = dataclasses.replace(chart, unread=(*chart.unread, *notes))
    return chart


def _read_axes(ax: Axes, filters: Sequence[Filter], tables: list[ir.Table]) -> ir.Chart:
    """Return the chart of an Axes and its twins; add the tables found to `tables`."""
    axis_unread: list[str] = []
    x = _axis(ax.xaxis, "x", "bottom", ax.get_xlim(), ax.get_xlabel(), axis_unread)
    y = _axis(ax.yaxis, "y", "left", ax.get_ylim(), ax.get_ylabel(), axis_unread)
    _autoscale(x, ax.get_autoscalex_on())
    _autoscale(y, ax.get_autoscaley_on())
    marks, unread = _read_marks(ax, x, y, tables)
    unread += axis_unread
    if ax.name != "rectilinear":
        unread.append(f"{ax.name} projection: read as x and y")
    readings = [x, y]
    twins = _twins(ax)
    for twin, direction in twins:
        if direction == "y":
            y2 = _axis(
                twin.yaxis, "y2", "right", twin.get_ylim(), twin.get_ylabel(), unread
            )
            _autoscale(y2, twin.get_autoscaley_on())
            twin_marks, twin_unread = _read_marks(twin, x, y2, tables)
            marks += [_on(mark, "x", "y2") for mark in twin_marks]
            readings.append(y2)
        else:
            x2 = _axis(
                twin.xaxis, "x2", "top", twin.get_xlim(), twin.get_xlabel(), unread
            )
            _autoscale(x2, twin.get_autoscalex_on())
            twin_marks, twin_unread = _read_marks(twin, x2, y, tables)
            marks += [_on(mark, "x2", "y") for mark in twin_marks]
            readings.append(x2)
        unread += twin_unread
    axes = tuple(reading.finish(unread) for reading in readings)
    every = (ax, *(t for t, _ in twins))
    legends = _legends(every, ax.get_window_extent)
    handles = [] if any(lg.entries for lg in legends) else _handles(every)
    marks, legends = _named(marks, [*legends, *handles], unread)
    legends = legends[: len(legends) - len(handles)]  # handles name, not shown
    chart = ir.Chart(
        axes=axes,
        marks=tuple(marks),
        title=ax.get_title(),
        legends=tuple(legends),
        unread=tuple(unread),
        **_grid(ax),
    )
    chart = _names_at_ticks(chart)
    for keep in filters:
        chart = keep(ax, chart)
    return chart


def _grid(ax: Axes) -> dict[str, Any]:
    """Return the cells of the subplot grid an Axes takes, and the grid's shape.

    Empty for an Axes off a grid or on a nested grid, whose cells are not
    cells of the figure's grid.
    """
    from matplotlib.gridspec import GridSpec

    spec = ax.get_subplotspec()
    if spec is None or type(spec.get_gridspec()) is not GridSpec:
        return {}
    rows, cols = spec.rowspan, spec.colspan
    found = {
        "grid_position": (rows.start, rows.stop, cols.start, cols.stop),
        "grid_shape": tuple(spec.get_gridspec().get_geometry()),
    }
    return found


def _names_at_ticks(chart: ir.Chart) -> ir.Chart:
    """Return the chart with names at number ticks read as category axes.

    A number axis becomes a category axis if all of these hold, as after
    ``ax.bar(range(n)); ax.set_xticks(range(n), names)`` or
    ``ax.imshow(grid); ax.set_xticks(range(n), names)``:

    - its ticks are named and lie one apart;
    - no name reads as a number;
    - every mark on it is a `Bar` or `Box` along it, a `Line`, `Point` or
      `ErrorBar` without errors along it, or a `Heatmap` whose cells along it
      are one wide and centred on the ticks (in groups too), and no other mark
      uses it;
    - the marks sit exactly on the ticks: each mark position on a tick, and a
      mark on each tick.

    The names become the categories in the order of their ticks, the mark
    positions on the axis become names, and the limits and heatmap edges
    count from the first tick, as category positions do.
    """
    for axis in chart.axes:
        if axis.unit != "number" or not axis.tick_labels:
            continue
        start = axis.ticks[0]
        steps = [start + k for k in range(len(axis.ticks))]
        if not np.allclose(axis.ticks, steps, atol=1e-9):
            continue
        if any(_reads_as_number(name) for name in axis.tick_labels):
            continue
        found = _along(chart.marks, axis.id)
        if not found:
            continue
        offsets = np.asarray(found) - start
        if not np.allclose(offsets, np.round(offsets), atol=1e-9):
            continue
        if {round(o) for o in offsets} != set(range(len(axis.ticks))):
            continue
        low, high = axis.limits if axis.limits is not None else (start, start)
        category = dataclasses.replace(
            axis,
            unit="category",
            categories=axis.tick_labels,
            limits=(low - start, high - start),
            format=None,
            format_factor=1.0,
            format_auto=False,
            ticks=(),
            tick_labels=(),
            tick_step=None,
        )
        marks = tuple(
            _named_positions(m, axis.id, axis.tick_labels, start) for m in chart.marks
        )
        chart = dataclasses.replace(chart.replace_axis(category), marks=marks)
    return chart


def _reads_as_number(name: str) -> bool:
    try:
        float(name.replace("\u2212", "-"))
    except ValueError:
        return False
    return True


def _channels(mark: ir.Mark, axis: str) -> tuple[str, ...] | None:
    """Return the fields of a mark that hold positions on an axis.

    Empty if the mark does not use the axis; None if it uses it in a way that
    a category axis cannot show (values, errors, spans, cells of other widths,
    other marks).
    """
    on_x = getattr(mark, "xaxis", None) == axis
    on_y = getattr(mark, "yaxis", None) == axis
    if not (on_x or on_y):
        return ()
    if isinstance(mark, (ir.Bar, ir.Box)):
        along = "x" if mark.orient == "vertical" else "y"
        return ("x",) if (on_x and along == "x") or (on_y and along == "y") else None
    if isinstance(mark, (ir.Line, ir.Point)):
        return ("x",) if on_x else ("y",)
    if isinstance(mark, ir.ErrorBar):
        if on_x and not (mark.xlow or mark.xhigh):
            return ("x",)
        if on_y and not (mark.ylow or mark.yhigh):
            return ("y",)
    if isinstance(mark, ir.Heatmap):
        name = "x" if on_x else "y"
        centres = getattr(mark, name)
        edges = getattr(mark, f"{name}edges")
        # cells one wide, centred on their positions (edges from the lowest up)
        expected = [*(c - 0.5 for c in centres), centres[-1] + 0.5] if centres else []
        fits = bool(centres) and np.allclose(edges, expected, atol=1e-9)
        return (name,) if fits else None
    return None


def _along(marks: Sequence[ir.Mark], axis: str) -> list[float] | None:
    """Return the positions of the marks on an axis, or None if one cannot move."""
    found: list[float] = []
    for mark in marks:
        if isinstance(mark, ir.Group):
            inner = _along(mark.marks, axis)
            if inner is None:
                return None
            found += inner
            continue
        fields = _channels(mark, axis)
        if fields is None:
            return None
        for name in fields:
            found += [float(v) for v in getattr(mark, name)]
    return found


def _named_positions(
    mark: ir.Mark, axis: str, names: tuple[str, ...], start: float
) -> ir.Mark:
    """Return a mark with its positions on an axis as the names at them."""
    if isinstance(mark, ir.Group):
        parts = tuple(_named_positions(m, axis, names, start) for m in mark.marks)
        return dataclasses.replace(mark, marks=parts)
    changes: dict[str, Any] = {}
    for name in _channels(mark, axis) or ():
        values = getattr(mark, name)
        changes[name] = tuple(names[round(float(v) - start)] for v in values)
        if isinstance(mark, ir.Heatmap):
            edges = getattr(mark, f"{name}edges")
            changes[f"{name}edges"] = tuple(float(e) - start for e in edges)
    return dataclasses.replace(mark, **changes) if changes else mark


def _drawn(fig: Any) -> None:
    """Lay the figure out as a draw does, so legends know where they stand."""
    root = fig
    while getattr(root, "_parent", None) is not None:  # a SubFigure
        root = root._parent
    root.draw_without_rendering()


def _handles(axes: Sequence[Axes]) -> list[ir.Legend]:
    """Return the labelled artists that draw nothing, as the entries of a legend.

    Libraries such as seaborn label only such handles and leave their series
    unlabelled; without a drawn legend they still name the series of their
    colour. The legend is for naming only, not shown.
    """
    entries = []
    for ax in axes:
        for artist in (*ax.lines, *ax.patches, *ax.collections):
            label = str(artist.get_label() or "")
            if label and not label.startswith("_") and _empty(artist):
                entry = _entry(label, artist)
                if entry is not None:
                    entries.append(entry)
    return [ir.Legend(entries=tuple(entries))] if entries else []


def _legends(axes: Sequence[Axes], box: Callable[[], Any]) -> list[ir.Legend]:
    """Return the legends and colour bars of an Axes and its twins.

    `box` gives the Axes's box on the canvas, which legend places refer to.
    """
    legends = [
        lg
        for a in axes
        for lg in (*(b for b in a.artists if isinstance(b, MplLegend)), a.get_legend())
        if lg is not None and lg.get_visible()
    ]
    bars: list[tuple[Any, Any]] = [
        (artist, colorbar)
        for a in axes
        for artist in (*a.collections, *a.images)
        if (colorbar := getattr(artist, "colorbar", None)) is not None
        and colorbar.ax.get_visible()
    ]
    if not legends and not bars:
        return []
    _drawn(axes[0].figure)
    found = [_legend(lg, box()) for lg in legends]
    for mappable, colorbar in bars:
        vertical = colorbar.orientation == "vertical"
        title = colorbar.ax.get_ylabel() if vertical else colorbar.ax.get_xlabel()
        orient, x, y = _place(colorbar.ax.get_window_extent(), box(), 0.0)
        legend = ir.Legend(
            title=title or None,
            orient=orient,
            x=x,
            y=y,
            frame=False,
            scale=_scale(mappable),
        )
        found.append(legend)
    return found


def _legend(legend: Any, box: Any) -> ir.Legend:
    """Return a matplotlib legend: its entries, title and place.

    A handle that draws nothing (seaborn's subtitles) starts a group: its text
    is the group title of the entries below it.
    """
    handles = getattr(legend, "legend_handles", None)  # matplotlib >= 3.7
    if handles is None:
        handles = legend.legendHandles
    entries = []
    group = None
    for text, handle in zip(legend.get_texts(), handles, strict=False):
        entry = _entry(text.get_text(), handle)
        if entry is None:
            group = text.get_text()
        else:
            entries.append(dataclasses.replace(entry, group=group))
    size = legend.prop.get_size_in_points() * legend.figure.dpi / 72
    orient, x, y = _place(legend.get_window_extent(), box, legend.borderaxespad * size)
    found = ir.Legend(
        entries=tuple(entries),
        title=legend.get_title().get_text() or None,
        orient=orient,
        x=x,
        y=y,
        columns=int(legend._ncols),  # private API: matplotlib keeps it only here
        frame=bool(legend.get_frame_on()),
    )
    return found


def _entry(label: str, handle: Any) -> ir.LegendEntry | None:
    """Return the legend entry a handle draws, or None if it draws nothing."""
    from matplotlib.collections import Collection
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch

    if isinstance(handle, Line2D):
        dash = _dash(handle.get_linestyle())
        shape = _shape(handle.get_marker(), 1.0)
        if dash is None and shape is None:
            return None
        face = handle.get_markerfacecolor()
        if dash is None and str(face).lower() != "none":
            color = _hex(face, handle.get_alpha())
        else:
            color = _hex(handle.get_color(), handle.get_alpha())
        return ir.LegendEntry(
            label=label,
            symbol="line" if dash is not None else "point",
            color=color,
            dash=dash,
            shape=None if shape is None else shape[0],
        )
    if isinstance(handle, Patch):
        face = to_rgba(handle.get_facecolor())
        color = _hex(face) if face[3] > 0 else _hex(handle.get_edgecolor())
        return ir.LegendEntry(label=label, symbol="rect", color=color)
    if isinstance(handle, Collection):
        faces = np.asarray(handle.get_facecolors(), float)
        paths = handle.get_paths()
        marker = _marker_of(paths[0]) if paths else "o"
        return ir.LegendEntry(
            label=label,
            symbol="point",
            color=_hex(faces[0]) if len(faces) else "#000000ff",
            shape=(_shape(marker, 1.0) or ("custom",))[0],
        )
    return ir.LegendEntry(label=label, symbol="rect")


def _place(extent: Any, box: Any, pad: float) -> tuple[str, float, float]:
    """Return where a legend box stands in `box`: a Vega-Lite orient and its corner.

    Inside, a legend `pad` pixels from two sides is in that corner. Wholly on one
    side of the box, it is "left", "right", "top" or "bottom". Elsewhere it is
    "none". The corner is the box's top left, in fractions of `box`.
    """
    x = round(float((extent.x0 - box.x0) / box.width), 9)
    y = round(float((extent.y1 - box.y0) / box.height), 9)
    if extent.x0 >= box.x1:
        return "right", x, y
    if extent.x1 <= box.x0:
        return "left", x, y
    if extent.y0 >= box.y1:
        return "top", x, y
    if extent.y1 <= box.y0:
        return "bottom", x, y
    left = abs(extent.x0 - box.x0 - pad) < 1
    right = abs(box.x1 - extent.x1 - pad) < 1
    top = abs(box.y1 - extent.y1 - pad) < 1
    bottom = abs(extent.y0 - box.y0 - pad) < 1
    if (left or right) and (top or bottom):
        return f"{'top' if top else 'bottom'}-{'left' if left else 'right'}", x, y
    return "none", x, y


#: Mark kinds a legend symbol can name: a "line" sample names lines, not bands.
NAMES: dict[str, tuple[type, ...]] = {
    "line": (ir.Line,),
    "point": (ir.Point, ir.Line),
    "bar": (ir.Bar, ir.Area, ir.Box),
    "rect": (ir.Bar, ir.Area, ir.Box),
    "area": (ir.Area,),
    "rule": (ir.Rule,),
}
#: Legend symbol of a mark kind, for an entry a labelled mark carries.
SYMBOLS: dict[type, ir.Symbol] = {
    ir.Line: "line",
    ir.Bar: "bar",
    ir.Area: "area",
    ir.Point: "point",
    ir.Rule: "rule",
    ir.Rect: "rect",
    ir.Box: "bar",
}


def _leaves(marks: Sequence[ir.Mark]) -> list[Any]:
    found: list[Any] = []
    for mark in marks:
        if isinstance(mark, ir.Group):
            found += _leaves(mark.marks)
        else:
            found.append(mark)
    return found


def _colour(mark: Any) -> str | None:
    """Return the one colour of a mark, as "#rrggbb", or None if it has several."""
    if getattr(mark, "colors", ()):
        return None
    if isinstance(mark, ir.Box):
        return (mark.color or mark.edgecolor)[:7]
    if isinstance(mark, ir.Line) and mark.dash is None and mark.markerfill:
        return mark.markerfill[:7]
    color = getattr(mark, "color", None)
    return color[:7] if isinstance(color, str) else None


def _fits(mark: Any, symbol: str) -> bool:
    """Return whether a legend symbol can name the mark."""
    if not isinstance(mark, NAMES.get(symbol, ())):
        return False
    if isinstance(mark, ir.Line):  # a line names lines; a point, markers only
        return (mark.dash is not None) == (symbol == "line")
    return True


def _named(
    marks: list[ir.Mark], legends: list[ir.Legend], unread: list[str]
) -> tuple[list[ir.Mark], list[ir.Legend]]:
    """Return the marks named after legend entries, and the legends.

    An entry with the label of a mark takes the mark's symbol. Else unlabelled
    series marks of its colour, of a kind its symbol can name, take its label
    (seaborn labels only its legend handles). Else an unlabelled `Point` whose
    point colours are all entry colours gets `classes`.
    """
    leaves = _leaves(marks)
    labelled = {m.label: m for m in reversed(leaves) if getattr(m, "label", None)}
    names: dict[int, str] = {}
    classes: dict[int, tuple[str, ...]] = {}
    left: list[ir.LegendEntry] = []
    for legend in legends:
        for entry in legend.entries:
            if entry.label in labelled:
                continue
            hits = [
                m
                for m in leaves
                if getattr(m, "label", "") is None
                and id(m) not in names
                and _fits(m, entry.symbol)
                and _colour(m) == entry.color[:7]
            ]
            for mark in hits:
                names[id(mark)] = entry.label
            if len(hits) > 1:
                unread.append(
                    f"legend entry {entry.label!r} names {len(hits)} marks by colour"
                )
            if not hits:
                left.append(entry)
    by_colour: dict[str, str] = {}
    for entry in left:
        by_colour.setdefault(entry.color[:7], entry.label)
    for mark in leaves:
        if isinstance(mark, ir.Point) and mark.label is None and mark.colors:
            found = [by_colour.get(c[:7]) for c in mark.colors]
            if all(found):
                classes[id(mark)] = tuple(str(f) for f in found)

    def relabel(mark: Any) -> Any:
        if isinstance(mark, ir.Group):
            return dataclasses.replace(
                mark, marks=tuple(relabel(m) for m in mark.marks)
            )
        if id(mark) in names:
            return dataclasses.replace(mark, label=names[id(mark)])
        if id(mark) in classes:
            return dataclasses.replace(mark, classes=classes[id(mark)])
        return mark

    labelled.update({names[id(m)]: m for m in reversed(leaves) if id(m) in names})

    def symbol(entry: ir.LegendEntry) -> ir.LegendEntry:
        mark = labelled.get(entry.label)
        kind = SYMBOLS.get(type(mark)) if mark is not None else None
        if kind is None or entry.symbol in ("line", "point"):
            return entry
        return dataclasses.replace(entry, symbol=kind)

    legends = [
        dataclasses.replace(lg, entries=tuple(symbol(e) for e in lg.entries))
        for lg in legends
    ]
    return [relabel(m) for m in marks], legends


def _autoscale(axis: _AxisReading, on: bool) -> None:
    axis.ir = dataclasses.replace(axis.ir, autoscale=bool(on))


def _twins(ax: Axes) -> list[tuple[Axes, str]]:
    """Return the Axes that `twinx` and `twiny` made, with the direction they add.

    A twin comes later in the figure, in the same place, and shares x (`twinx`, a
    second "y") or y (`twiny`, a second "x") with `ax`.
    """
    axes = ax.figure.axes
    later = axes[axes.index(ax) + 1 :] if ax in axes else []
    twins: list[tuple[Axes, str]] = []
    for other in later:
        if other.get_position().bounds != ax.get_position().bounds:
            continue
        if ax.get_shared_x_axes().joined(ax, other):
            twins.append((other, "y"))
        elif ax.get_shared_y_axes().joined(ax, other):
            twins.append((other, "x"))
    return twins[:1] + [t for t in twins[1:] if t[1] != twins[0][1]][:1]


def _on(mark: ir.Mark, xaxis: str, yaxis: str) -> ir.Mark:
    """Return a mark on other axes, e.g. on the twin "y2"."""
    if isinstance(mark, ir.Group):
        parts = tuple(_on(m, xaxis, yaxis) for m in mark.marks)
        return dataclasses.replace(mark, marks=parts)
    return dataclasses.replace(mark, xaxis=xaxis, yaxis=yaxis)


def _read_marks(
    ax: Axes, x: _AxisReading, y: _AxisReading, tables: list[ir.Table]
) -> tuple[list[ir.Mark], list[str]]:
    """Return the related marks of one Axes in drawing order, and what is unread.

    matplotlib draws by zorder, and in the order the artists were added where the
    zorder is the same. Tables that `__crawl__` returns are added to `tables`.
    """
    position = {id(artist): i for i, artist in enumerate(ax.get_children())}
    found: list[tuple[Any, ir.Mark]] = []
    unread: list[str] = []

    def add(artist: Any, read: Callable[..., Any], *args: Any) -> None:
        try:
            mark = read(*args)
        except Exception as error:
            mark = f"{_name(artist)}: {type(error).__name__}: {error}"
        if isinstance(mark, str):
            unread.append(mark)
        elif isinstance(mark, ir.Table):
            tables.append(_keyed_table(mark, artist))
        elif isinstance(mark, list):  # one artist drew several marks
            found.extend((artist, _keyed(part, artist)) for part in mark)
        elif mark is not None:
            found.append((artist, _keyed(mark, artist)))

    of_bars = {
        id(c.errorbar)
        for c in ax.containers
        if isinstance(c, BarContainer) and c.errorbar is not None
    }
    done = set()  # artists read, or left out on purpose
    dodged = _dodged(ax.containers)
    ranks = {}  # first artist of a dodged container -> its place in the dodge
    # artists a library's container reads itself, e.g. the bars `hist` adds
    held = {
        id(artist)
        for container in ax.containers
        if hasattr(container, "__crawl__")
        for artist in _flat(container)
    }
    for container in ax.containers:
        artists = _flat(container)
        done.update(id(artist) for artist in artists)
        first = artists[0] if artists else None
        if not any(_shown(artist) for artist in artists):
            continue
        if not hasattr(container, "__crawl__") and all(id(a) in held for a in artists):
            continue
        if hasattr(container, "__crawl__"):
            add(first, _crawled, container, x, y)
        elif isinstance(container, BarContainer):
            rank, middles = dodged.get(id(container), (None, None))
            add(first, _bars_and_errors, container, x, y, unread, middles)
            if rank is not None:
                ranks[id(first)] = rank
        elif isinstance(container, ErrorbarContainer):
            if id(container) not in of_bars:
                add(first, _errorbar_mark, container, x, y, unread)
        elif isinstance(container, StemContainer):
            add(first, _stems, container, ax, x, y)
        else:
            unread.append(f"{_name(container)}: a container the reader does not know")
    artists = [*ax.collections, *ax.lines, *ax.patches, *ax.texts, *ax.images]
    for artist in [*artists, *ax.artists, *ax.tables]:
        if id(artist) in done:
            continue
        if not _shown(artist) or _empty(artist):
            done.add(id(artist))
        elif hasattr(artist, "__crawl__"):
            add(artist, _crawled, artist, x, y)
            done.add(id(artist))
    try:
        boxes, used = _boxplots(ax, x, y, done)
    except Exception as error:  # one artist must not stop the read
        unread.append(f"box plots: {type(error).__name__}: {error}")
        boxes, used = [], set()
    for artist, box in boxes:
        add(artist, lambda mark: mark, box)
    done.update(used)
    for collection in ax.collections:
        if id(collection) in done:
            continue
        if isinstance(collection, Quiver):
            add(collection, _quiver, collection, x, y)
        elif isinstance(collection, FillBetweenPolyCollection):
            add(collection, _area, collection, x, y)
        elif isinstance(collection, PathCollection) and _in_data(ax, collection):
            add(collection, _point, collection, x, y)
        elif isinstance(collection, (QuadMesh, PolyQuadMesh)):
            add(collection, _mesh, collection, ax, x, y)
        elif isinstance(collection, LineCollection) and _paths_in_data(ax, collection):
            add(collection, _segments, collection, x, y)
        elif type(collection) is PolyCollection and _paths_in_data(ax, collection):
            add(collection, _boxes, collection, x, y)
        else:
            unread.append(
                f"{_name(collection)}: only areas, markers, meshes, straight "
                "segments, rectangles and quiver are read of collections"
            )
    for line in ax.lines:
        if id(line) in done:
            continue
        transform = line.get_transform()
        if isinstance(line, AxLine):
            add(line, _axline, line, ax, x, y)
        elif transform is ax.transData:
            add(line, _line, line, x, y)
        elif (shift := _shifted(transform, ax)) and shift[0] in ACROSS:
            add(line, _rule, line, ax, x, y)
        elif shift and shift[0] == ("data", "data"):
            dx, dy = shift[1]
            unread.append(
                f"{_name(line)}: shifted by ({dx:g}, {dy:g}) points from its "
                "data position (only lines across the plot keep a shift)"
            )
        else:
            unread.append(
                f"{_name(line)}: not in data coordinates, nor across the plot"
            )
    for patch in ax.patches:
        if id(patch) in done:
            continue
        if isinstance(patch, StepPatch):
            add(patch, _stairs, patch, ax, x)
        elif isinstance(patch, Wedge):
            add(patch, _arc, patch, ax)
        elif isinstance(patch, FancyArrowPatch):
            add(patch, _arrow_patch, patch, ax, x, y)
        else:
            add(patch, _rect, patch, ax, x, y)
    for text in ax.texts:
        if id(text) not in done:
            add(text, _text, text, ax, x, y)
    for image in ax.images:
        if id(image) not in done:
            add(image, _image, image, ax, x, y)
    unread += [
        f"{_name(a)}: an artist added with add_artist"
        for a in ax.artists
        if id(a) not in done and not isinstance(a, MplLegend)  # read as legends
    ]
    unread += [
        f"table ({_name(table)})" for table in ax.tables if id(table) not in done
    ]
    unread += [f"inset or secondary axes ({_name(child)})" for child in ax.child_axes]
    found.sort(key=lambda pair: (_zorder(pair[1]), position.get(id(pair[0]), 0)))
    found = _dodge_group(found, ranks, unread)
    marks = relate([mark for _, mark in found])
    return marks, unread


def _plain_table(table: ir.Table) -> ir.Table:
    """Return a table whose values and keys are JSON values (`ir.to_dict`).

    numpy scalars become Python numbers, NaN, NaT and `pandas.NA` None, a
    `pandas.Timestamp` or `numpy.datetime64` a `datetime.datetime`, and a
    `pandas.Period` key its text, with its start in `ColSpec.start`.
    """

    def row(line: ir.Row) -> ir.Row:
        cells = tuple(
            dataclasses.replace(cell, value=_plain(cell.value)) for cell in line.cells
        )
        return dataclasses.replace(line, cells=cells, key=_plain(line.key))

    def rows(lines: tuple[ir.Row, ...]) -> tuple[ir.Row, ...]:
        return tuple(row(line) for line in lines)

    def colspec(spec: ir.ColSpec) -> ir.ColSpec:
        start = spec.start
        if start is None and hasattr(spec.key, "start_time"):  # a pandas.Period
            start = spec.key.start_time
        return dataclasses.replace(spec, key=_plain(spec.key), start=_plain(start))

    bodies = tuple(
        dataclasses.replace(body, rows=rows(body.rows), head=rows(body.head))
        for body in table.bodies
    )
    plain = dataclasses.replace(
        table,
        colspecs=tuple(colspec(spec) for spec in table.colspecs),
        head=rows(table.head),
        bodies=bodies,
        foot=rows(table.foot),
    )
    return plain


def _plain(value: Any) -> Any:
    """Return a value of a table as a JSON value of chartir."""
    if isinstance(value, tuple):
        return tuple(_plain(v) for v in value)
    if isinstance(value, np.datetime64):
        if np.isnat(value):
            return None
        return value.astype("datetime64[us]").item()
    if isinstance(value, np.generic):
        value = value.item()
    if type(value).__module__.startswith("pandas"):
        if hasattr(value, "to_pydatetime"):  # Timestamp, or NaT
            return None if value != value else value.to_pydatetime()
        if hasattr(value, "start_time"):  # Period
            return str(value)
        if str(value) == "<NA>":
            return None
    if isinstance(value, float) and value != value:
        return None
    return value


def _keyed_table(table: ir.Table, artist: Any) -> ir.Table:
    """Return a table with the artist's `gid` as its key, if it has none."""
    gid = artist.get_gid() if hasattr(artist, "get_gid") else None
    if gid is None or table.key is not None:
        return table
    return dataclasses.replace(table, key=str(gid))


def _keyed(mark: ir.Mark, artist: Any) -> ir.Mark:
    """Return a mark with the artist's `gid` as its key, if it has one."""
    gid = artist.get_gid() if hasattr(artist, "get_gid") else None
    if gid is None:
        return mark
    if isinstance(mark, ir.Group):
        return dataclasses.replace(
            mark, marks=tuple(_keyed(m, artist) for m in mark.marks)
        )
    if mark.key is not None:
        return mark
    return dataclasses.replace(mark, key=str(gid))


class _Pattern(typing.TypedDict):
    pattern: str | None
    patterncolor: str | None


def _pattern(artist: Any) -> _Pattern:
    """Return the fill pattern of an artist and the colour of its lines."""
    hatch = artist.get_hatch()
    if not hatch:
        return {"pattern": None, "patterncolor": None}
    if hasattr(artist, "get_hatchcolor"):  # matplotlib >= 3.11
        color = artist.get_hatchcolor()
    else:
        color = getattr(artist, "_hatch_color", None)
    if color is not None and np.ndim(color) == 2:  # a collection gives one per path
        color = color[0] if len(color) else None
    return {
        "pattern": str(hatch),
        "patterncolor": None if color is None else _hex(color),
    }


def _name(artist: Any) -> str:
    """Return how an unread note names an artist: its type and its label, if any."""
    label = _label(artist.get_label()) if hasattr(artist, "get_label") else None
    return f"{type(artist).__name__} {label!r}" if label else type(artist).__name__


def _shown(artist: Any) -> bool:
    return bool(artist.get_visible()) if hasattr(artist, "get_visible") else True


def _empty(artist: Any) -> bool:
    """Return whether an artist draws nothing: a legend handle only, a blank text."""
    from matplotlib.lines import Line2D
    from matplotlib.patches import Rectangle
    from matplotlib.text import Text

    if isinstance(artist, Line2D):
        return len(artist.get_xdata()) == 0
    if isinstance(artist, Text):
        arrow = getattr(artist, "arrow_patch", None)  # an annotation's arrow
        return not artist.get_text().strip() and arrow is None
    if isinstance(artist, PathCollection):
        return len(artist.get_offsets()) == 0
    if isinstance(artist, Rectangle):  # e.g. seaborn's legend handles
        return artist.get_width() == 0 and artist.get_height() == 0
    return False


def _bars_and_errors(
    container: Any,
    x: _AxisReading,
    y: _AxisReading,
    unread: list[str],
    middles: list[float] | None = None,
) -> ir.Mark | str:
    bar = _bar(container, x, y, middles)
    if not isinstance(bar, str) and container.errorbar is not None:
        return _bar_with_errors(bar, container, x, y, unread)
    return bar


def _crawled(
    artist: Any, x: _AxisReading, y: _AxisReading
) -> ir.Mark | ir.Table | str | None:
    """Return what an artist's or container's own `__crawl__` method reads.

    Its series positions on a date axis vote for the axis's time unit, as the
    marks the reader reads itself do. A table is returned as it is.
    """
    mark = artist.__crawl__(x.ir, y.ir)
    if isinstance(mark, ir.Table):
        return _plain_table(mark)
    if mark is not None and not isinstance(mark, MARKS):
        return (
            f"{type(artist).__name__}.__crawl__ gave {type(mark).__name__}, not a mark"
        )
    if mark is not None:
        _vote(mark, x, y)
    return mark


#: Marks whose positions are series values; annotations do not vote.
SERIES = (ir.Line, ir.Bar, ir.Area, ir.Point, ir.ErrorBar, ir.Box)


def _vote(mark: ir.Mark, x: _AxisReading, y: _AxisReading) -> None:
    """Run the axis's inverse over a mark's date positions, for the time unit only."""
    if isinstance(mark, ir.Group):
        for part in mark.marks:
            _vote(part, x, y)
        return
    if not isinstance(mark, SERIES):
        return
    across = isinstance(mark, (ir.Bar, ir.Box, ir.Area)) and mark.orient == "horizontal"
    pairs = [(mark.x, y if across else x)]
    if isinstance(mark, (ir.Line, ir.Point, ir.ErrorBar)):
        pairs.append((mark.y, y))
    for values, axis in pairs:
        if axis.unit != "date" or axis.inverse is None or not len(values):
            continue
        numbers = np.asarray(axis.mpl.convert_units(list(values)), dtype=float)
        axis.to_dates(numbers.tolist())


#: The chartir mark classes `__crawl__` may return.
MARKS = typing.get_args(ir.Mark)


def _zorder(mark: ir.Mark) -> float:
    if isinstance(mark, ir.Group):
        return min(_zorder(m) for m in mark.marks)
    return mark.zorder


def _errorbar_mark(
    container: Any, x: _AxisReading, y: _AxisReading, unread: list[str]
) -> ir.Mark | str:
    """Return the error bars of `ax.errorbar`, with their data line if drawn."""
    data_line = container.lines[0]
    label = _label(container.get_label())
    if data_line is None:
        return _errors(container, x, y, None, label, unread)
    line = dataclasses.replace(_line(data_line, x, y), label=label)
    drawn = np.asarray(data_line.get_xydata(), dtype=float)
    errors = _errors(container, x, y, (line.x, line.y), None, unread, drawn)
    if isinstance(errors, str):
        return errors
    return ir.Group(kind="with_errors", marks=(line, errors))


def _bar_with_errors(
    bar: ir.Bar,
    bars: BarContainer,
    x: _AxisReading,
    y: _AxisReading,
    unread: list[str],
) -> ir.Mark:
    tops = tuple(b + h for b, h in zip(bar.bottom, bar.height, strict=True))
    centres = (tops, bar.x) if bar.orient == "horizontal" else (bar.x, tops)
    drawn = np.column_stack([_centres(bars)[0], tops])  # where the bars stand
    if bar.orient == "horizontal":
        drawn = drawn[:, ::-1]
    errors = _errors(bars.errorbar, x, y, centres, None, unread, drawn)
    if isinstance(errors, str):
        unread.append(errors)
        return bar
    return ir.Group(kind="with_errors", marks=(bar, errors))


def _errors(
    container: Any,
    x: _AxisReading,
    y: _AxisReading,
    centres: tuple[tuple[Any, ...], tuple[Any, ...]] | None,
    label: str | None,
    unread: list[str],
    drawn: np.ndarray | None = None,
) -> ir.ErrorBar | str:
    """Return the error bars of a container.

    `centres` are the values the errors belong to, `drawn` their numbers as
    drawn, one row (x, y) per centre. With `errorevery`, only some centres have
    errors: the ErrorBar keeps those.
    """
    _, caps, columns = container.lines
    arrows = [cap for cap in caps if cap.get_marker() in LIMIT_ARROWS]
    caps = [cap for cap in caps if cap.get_marker() in ("|", "_")]
    ends: dict[str, Any] = {}
    at: dict[str, Any] = {}
    for column in columns:
        segments = np.array(column.get_segments(), dtype=float)
        if np.allclose(segments[:, 0, 0], segments[:, 1, 0]):  # vertical: y errors
            at["x"] = segments[:, 0, 0]
            ends["ylow"], ends["yhigh"] = segments[:, 0, 1], segments[:, 1, 1]
        else:
            at["y"] = segments[:, 0, 1]
            ends["xlow"], ends["xhigh"] = segments[:, 0, 0], segments[:, 1, 0]
    limits = _limits(arrows, at, ends)
    if centres is None:  # the value is the end away from a limit's arrow
        xs = at.get("x", _value_ends(ends, "x", limits.get("xuplims")))
        ys = at.get("y", _value_ends(ends, "y", limits.get("uplims")))
        if xs is None or ys is None:
            return f"{_name(container)}: error bars without bars"
        positions = _positions(list(xs), x), _positions(list(ys), y)
        if positions[0] is None or positions[1] is None:
            return f"{_name(container)}: error bars between category positions"
        centres = (positions[0], positions[1])
    elif drawn is not None:
        kept = _drawn_at(drawn, at)
        if kept is None:
            return f"{_name(container)}: error bars away from their centres"
        if len(kept) < len(centres[0]):
            centres = (
                tuple(centres[0][i] for i in kept),
                tuple(centres[1][i] for i in kept),
            )
    first = columns[0]
    mark = ir.ErrorBar(
        x=centres[0],
        y=centres[1],
        xlow=_coords(ends.get("xlow"), x),
        xhigh=_coords(ends.get("xhigh"), x),
        ylow=_coords(ends.get("ylow"), y),
        yhigh=_coords(ends.get("yhigh"), y),
        lolims=limits.get("lolims", ()),
        uplims=limits.get("uplims", ()),
        xlolims=limits.get("xlolims", ()),
        xuplims=limits.get("xuplims", ()),
        color=_hex(np.asarray(first.get_color(), float)[0]),
        linewidth=float(np.asarray(first.get_linewidth(), float)[0]),
        capsize=float(caps[0].get_markersize()) / 2 if caps else 0.0,
        capthick=float(caps[0].get_markeredgewidth()) if caps else 1.0,
        label=label,
        zorder=float(first.get_zorder()),
    )
    return mark


#: Marker of a limit arrow of `errorbar` -> (`ir.ErrorBar` field, end it is at).
LIMIT_ARROWS: dict[Any, tuple[str, str]] = {
    10: ("lolims", "yhigh"),  # CARETUPBASE
    11: ("uplims", "ylow"),  # CARETDOWNBASE
    9: ("xlolims", "xhigh"),  # CARETRIGHTBASE
    8: ("xuplims", "xlow"),  # CARETLEFTBASE
}


def _value_ends(
    ends: dict[str, Any], axis: str, uplims: tuple[bool, ...] | None
) -> Any:
    """Return the values of error bars without centres: low ends, or high ends."""
    low, high = ends.get(f"{axis}low"), ends.get(f"{axis}high")
    if low is None or not uplims:
        return low
    return np.where(np.asarray(uplims), high, low)


def _limits(
    arrows: list[Any], at: dict[str, Any], ends: dict[str, Any]
) -> dict[str, tuple[bool, ...]]:
    """Return the limit flags of error bars from the arrows drawn at their ends."""
    found: dict[str, tuple[bool, ...]] = {}
    for arrow in arrows:
        field, end = LIMIT_ARROWS[arrow.get_marker()]
        across = "x" if end.startswith("y") else "y"  # where each bar stands
        stands, tips = at.get(across), ends.get(end)
        if stands is None or tips is None:
            continue
        flags = [False] * len(tips)
        for px, py in np.asarray(arrow.get_xydata(), float):
            point = (px, py) if across == "x" else (py, px)
            hits = np.isclose(stands, point[0]) & np.isclose(tips, point[1])
            for i in np.flatnonzero(hits):
                flags[i] = True
        found[field] = tuple(flags)
    return found


def _drawn_at(drawn: np.ndarray, at: dict[str, Any]) -> list[int] | None:
    """Return the rows of `drawn` that the error segments stand at, in order."""
    column, positions = (0, at["x"]) if "x" in at else (1, at.get("y"))
    if positions is None:
        return list(range(len(drawn)))
    kept: list[int] = []
    start = 0
    for position in positions:
        for row in range(start, len(drawn)):
            if np.isclose(drawn[row, column], position):
                kept.append(row)
                start = row + 1
                break
        else:
            return None
    return kept


def _coords(numbers: Any, axis: _AxisReading) -> tuple[Any, ...]:
    """Return coordinates in data units: dates on a date axis, else floats."""
    if numbers is None:
        return ()
    if axis.unit == "date":
        return tuple(axis.to_dates([float(n) for n in numbers]))
    return tuple(float(n) for n in numbers)


def _across_x(ax: Axes) -> Any:
    """Transform of `axhline` and `axhspan`: x in axes fractions, y in data."""
    return ax.get_yaxis_transform(which="grid")


def _across_y(ax: Axes) -> Any:
    """Transform of `axvline` and `axvspan`: x in data, y in axes fractions."""
    return ax.get_xaxis_transform(which="grid")


def _refs(transform: Any, ax: Axes) -> tuple[ir.Ref, ir.Ref] | None:
    """Return what the coordinates of a transform refer to, or None if unknown.

    Transforms are compared by identity: a transform in figure fractions can
    equal `transAxes` by value when the Axes fills the figure.
    """
    if transform is ax.transData:
        return "data", "data"
    if transform is _across_x(ax):
        return "axes", "data"
    if transform is _across_y(ax):
        return "data", "axes"
    if transform is ax.transAxes:
        return "axes", "axes"
    return None


def _shifted(
    transform: Any, ax: Axes
) -> tuple[tuple[ir.Ref, ir.Ref], tuple[float, float]] | None:
    """Return the refs of a transform and its shift in points, or None.

    The transform is one `_refs` knows, or one of those followed by a pure
    shift in the display (`ScaledTranslation`, or `offset_copy` in any unit).
    """
    refs = _refs(transform, ax)
    if refs is not None:
        return refs, (0.0, 0.0)
    # private API: a composite transform has no getter for its parts
    first, then = getattr(transform, "_a", None), getattr(transform, "_b", None)
    if first is None or then is None or not then.is_affine:
        return None
    refs = _refs(first, ax)
    matrix = then.get_matrix()
    if refs is None or not np.allclose(matrix[:2, :2], np.eye(2)):
        return None
    points = np.round(matrix[:2, 2] * 72 / ax.figure.dpi, 9)  # no float noise
    return refs, (float(points[0]), float(points[1]))


#: The refs of a line across the plot (`axhline`, `axvline`).
ACROSS = (("axes", "data"), ("data", "axes"))


def _coord(value: float, ref: str, axis: _AxisReading) -> Any:
    """Return one coordinate of an annotation (rule, rectangle, text, stem)."""
    if ref == "axes":
        return float(value)
    if axis.unit == "date":
        return axis.to_dates([value], series=False)[0]
    return _coords([value], axis)[0]


def _hex(color: Any, alpha: float | None = None) -> str:
    """Return a colour as hex with alpha, "#rrggbbaa".

    Each channel is rounded half up, as Agg does when it draws: 0.3 is 77/255,
    not 76/255 (`to_hex` rounds half to even).
    """
    rgba = to_rgba(color, alpha)
    return "#" + "".join(f"{int(channel * 255 + 0.5):02x}" for channel in rgba)


def _edge(color: Any) -> str | None:
    """Return an edge colour as hex with alpha, or None if it is transparent."""
    rgba = to_rgba(color)
    return None if rgba[3] == 0 else _hex(rgba)


#: matplotlib line style -> `ir.Dash`; None for no line.
DASHES: dict[str, ir.Dash | None] = {
    "-": "solid",
    "solid": "solid",
    "--": "dashed",
    "dashed": "dashed",
    ":": "dotted",
    "dotted": "dotted",
    "-.": "dashdot",
    "dashdot": "dashdot",
}


def _dash(linestyle: Any) -> ir.Dash | None:
    return DASHES.get(str(linestyle))


def _rule(line: Any, ax: Axes, x: _AxisReading, y: _AxisReading) -> ir.Rule:
    shift = _shifted(line.get_transform(), ax)
    (xref, yref), offset = shift or (("data", "data"), (0.0, 0.0))
    xs, ys = list(line.get_xdata()), list(line.get_ydata())
    mark = ir.Rule(
        x=_coord(_number(xs[0], ax.xaxis), xref, x),
        x2=_coord(_number(xs[-1], ax.xaxis), xref, x),
        y=_coord(_number(ys[0], ax.yaxis), yref, y),
        y2=_coord(_number(ys[-1], ax.yaxis), yref, y),
        xref=xref,
        yref=yref,
        offset=offset,
        color=_hex(line.get_color(), line.get_alpha()),
        dash=_dash(line.get_linestyle()) or "solid",
        linewidth=float(line.get_linewidth()),
        label=_label(line.get_label()),
        zorder=float(line.get_zorder()),
    )
    return mark


def _number(value: Any, axis: MplAxis) -> float:
    """Return a value as matplotlib stores it on the axis: dates as date numbers."""
    return float(axis.convert_units(value))


def _rect(patch: Any, ax: Axes, x: _AxisReading, y: _AxisReading) -> ir.Rect | str:
    from matplotlib.patches import Rectangle

    refs = _refs(patch.get_data_transform(), ax)
    if not isinstance(patch, Rectangle):
        return (
            f"{_name(patch)}: only rectangles, wedges, stairs and straight arrows "
            "are read of patches"
        )
    if refs is None:
        return f"{_name(patch)}: not in data or axes coordinates"
    if patch.get_angle() != 0:
        return f"{_name(patch)}: rotated by {patch.get_angle():g} degrees"
    xref, yref = refs
    (left, bottom), width, height = (
        patch.get_xy(),
        patch.get_width(),
        patch.get_height(),
    )
    left, bottom = _number(left, ax.xaxis), _number(bottom, ax.yaxis)
    right = left + _number(width, ax.xaxis) if xref == "data" else left + width
    top = bottom + _number(height, ax.yaxis) if yref == "data" else bottom + height
    face = to_rgba(patch.get_facecolor())
    mark = ir.Rect(
        x=_coord(left, xref, x),
        x2=_coord(right, xref, x),
        y=_coord(bottom, yref, y),
        y2=_coord(top, yref, y),
        xref=xref,
        yref=yref,
        color=None if not patch.get_fill() or face[3] == 0 else _hex(face),
        **_pattern(patch),
        edgecolor=_edge(patch.get_edgecolor()),
        linewidth=float(patch.get_linewidth()),
        label=_label(patch.get_label()),
        zorder=float(patch.get_zorder()),
    )
    return mark


def _text(text: Any, ax: Axes, x: _AxisReading, y: _AxisReading) -> ir.Text | str:
    from matplotlib.text import Annotation

    arrow: dict[str, Any] = {}
    offset = (0.0, 0.0)
    if isinstance(text, Annotation):
        anncoords = text.anncoords if isinstance(text.anncoords, str) else ""
        ref = ANNOTATION_REFS.get(anncoords)
        if anncoords in OFFSETS and isinstance(text.xycoords, str):
            ref = ANNOTATION_REFS.get(text.xycoords)
        if ref is None or (text.arrowprops and text.xycoords != "data"):
            return (
                f"text {text.get_text()!r}: an annotation at {text.anncoords!r}, "
                f"pointing at {text.xycoords!r} (only data or axes fraction, or "
                "an offset from them; arrows only to data)"
            )
        props = dict(text.arrowprops or {})
        if props and (set(props) - ARROWPROPS or "arrowstyle" not in props):
            other = ", ".join(sorted(set(props) - ARROWPROPS)) or "no arrowstyle"
            return f"annotation arrow with {other} ({text.get_text()!r})"
        position = text.xyann
        if anncoords in OFFSETS:  # placed at xy, shifted by xyann
            scale = 1.0 if anncoords == "offset points" else 72 / ax.figure.dpi
            offset = (float(position[0]) * scale, float(position[1]) * scale)
            position = text.xy
        xref = yref = ref
        if props:
            ends = ARROWS.get(str(props["arrowstyle"]))
            if ends is None:
                style = props["arrowstyle"]
                return f"annotation arrow of style {style!r} ({text.get_text()!r})"
            tip = (_number(text.xy[0], ax.xaxis), _number(text.xy[1], ax.yaxis))
            if not text.get_text().strip():  # an arrow alone: its drawn ends
                start = (_number(position[0], ax.xaxis), _number(position[1], ax.yaxis))
                if offset != (0.0, 0.0):  # the start in data, where it is drawn
                    pixels = ax.transData.transform(start)
                    pixels += np.multiply(offset, ax.figure.dpi / 72)
                    start = tuple(ax.transData.inverted().transform(pixels))
                    offset = (0.0, 0.0)
                position, tip = _shrunk(
                    ax, start, tip, props.get("shrinkA", 2), props.get("shrinkB", 2)
                )
            width = props.get("linewidth", props.get("lw"))
            arrow = {
                "arrow_x": _coord(tip[0], "data", x),
                "arrow_y": _coord(tip[1], "data", y),
                "arrowtail": ends[0],
                "arrowhead": ends[1],
                "arrowcolor": _hex(props.get("color", "black")),
                "arrowwidth": None if width is None else float(width),
            }
    else:
        shift = _shifted(text.get_transform(), ax)
        if shift is None:
            return f"text {text.get_text()!r}: not in data or axes coordinates"
        (xref, yref), offset = shift
        position = text.get_position()
    mark = ir.Text(
        x=_coord(
            _number(position[0], ax.xaxis) if xref == "data" else position[0], xref, x
        ),
        y=_coord(
            _number(position[1], ax.yaxis) if yref == "data" else position[1], yref, y
        ),
        text=text.get_text(),
        xref=xref,
        yref=yref,
        offset=offset,
        color=_hex(text.get_color()),
        fontsize=float(text.get_fontsize()),
        align=text.get_ha(),
        baseline=BASELINES[text.get_va()],
        rotation=float(text.get_rotation()),
        zorder=float(text.get_zorder()),
        **arrow,
    )
    return mark


#: Annotation coordinates the reader reads -> `ir.Text.xref` and `yref`.
ANNOTATION_REFS: dict[str, ir.Ref] = {"data": "data", "axes fraction": "axes"}
#: Annotation offsets the reader reads.
OFFSETS = ("offset points", "offset pixels")
#: Annotation `arrowprops` the reader reads.
ARROWPROPS = {"arrowstyle", "color", "linewidth", "lw", "shrinkA", "shrinkB"}


def _shrunk(
    ax: Axes, start: tuple[float, float], end: tuple[float, float], a: float, b: float
) -> tuple[tuple[float, float], tuple[float, float]]:
    """Return the ends of a straight arrow moved in by `a` and `b` points, as drawn."""
    if a == 0 and b == 0:
        return start, end
    to_px = ax.transData
    p0, p1 = np.asarray(to_px.transform([start, end]), float)
    length = float(np.hypot(*(p1 - p0)))
    if length == 0:
        return start, end
    unit = (p1 - p0) / length
    px = ax.figure.dpi / 72
    q0, q1 = p0 + unit * a * px, p1 - unit * b * px
    back = to_px.inverted().transform([q0, q1])
    ends = (
        (float(back[0][0]), float(back[0][1])),
        (float(back[1][0]), float(back[1][1])),
    )
    return ends


def _arrow_patch(
    patch: Any, ax: Axes, x: _AxisReading, y: _AxisReading
) -> ir.Text | str:
    """Return a straight `FancyArrowPatch` between two points in data as an arrow.

    The ends are where it is drawn: moved in by `shrinkA` and `shrinkB` points.
    """
    ends = patch._posA_posB  # private: matplotlib keeps the two points only here
    style = type(patch.get_arrowstyle()).__name__
    connection = patch.get_connectionstyle()
    if ends is None or patch.get_transform() is not ax.transData:
        return f"{_name(patch)}: not a straight arrow between two points in data"
    if getattr(connection, "rad", 0) != 0 or type(connection).__name__ != "Arc3":
        return f"{_name(patch)}: an arrow that bends ({type(connection).__name__})"
    tails = PATCH_ARROWS.get(style)
    if tails is None:
        return f"{_name(patch)}: an arrow of style {style}"
    start = (_number(ends[0][0], ax.xaxis), _number(ends[0][1], ax.yaxis))
    end = (_number(ends[1][0], ax.xaxis), _number(ends[1][1], ax.yaxis))
    start, end = _shrunk(ax, start, end, patch.shrinkA, patch.shrinkB)
    color = (
        patch.get_edgecolor() if style.startswith("Curve") else patch.get_facecolor()
    )
    mark = ir.Text(
        x=_coord(start[0], "data", x),
        y=_coord(start[1], "data", y),
        text="",
        arrow_x=_coord(end[0], "data", x),
        arrow_y=_coord(end[1], "data", y),
        arrowtail=tails[0],
        arrowhead=tails[1],
        arrowcolor=_hex(color),
        arrowwidth=float(patch.get_linewidth()),
        zorder=float(patch.get_zorder()),
    )
    return mark


#: matplotlib `ArrowStyle` class -> (`ir.Text.arrowtail`, `ir.Text.arrowhead`).
PATCH_ARROWS: dict[str, tuple[Any, Any]] = {
    "Curve": ("none", "none"),
    "CurveB": ("none", "open"),
    "CurveA": ("open", "none"),
    "CurveAB": ("open", "open"),
    "CurveFilledB": ("none", "filled"),
    "CurveFilledA": ("filled", "none"),
    "CurveFilledAB": ("filled", "filled"),
    "Simple": ("none", "filled"),
    "Fancy": ("none", "filled"),
    "Wedge": ("none", "filled"),
}


def _quiver(quiver: Any, x: _AxisReading, y: _AxisReading) -> list[ir.Mark] | str:
    """Return the arrows of a `Quiver` in data units, one per vector.

    Only `angles="xy"`, `scale_units="xy"` and a set `scale` give arrows in data
    units; the tip, middle or tail sits at the point as `pivot` says.
    """
    if quiver.angles != "xy" or quiver.scale_units != "xy" or quiver.scale is None:
        return (
            "quiver (only in data units: angles='xy', scale_units='xy' and a set "
            f"scale; got angles={quiver.angles!r}, scale_units={quiver.scale_units!r})"
        )
    points = np.asarray(quiver.get_offsets(), float)
    u = np.ravel(np.asarray(quiver.U, float)) / quiver.scale
    v = np.ravel(np.asarray(quiver.V, float)) / quiver.scale
    shift = {"tail": 0.0, "mid": 0.5, "middle": 0.5, "tip": 1.0}[quiver.pivot]
    faces = np.asarray(quiver.get_facecolors(), float)
    marks: list[ir.Mark] = []
    for i, (px, py) in enumerate(points):
        start = (px - shift * u[i], py - shift * v[i])
        color = _hex(faces[i % len(faces)]) if len(faces) else "#000000ff"
        arrow = ir.Text(
            x=_coord(float(start[0]), "data", x),
            y=_coord(float(start[1]), "data", y),
            text="",
            arrow_x=_coord(float(start[0] + u[i]), "data", x),
            arrow_y=_coord(float(start[1] + v[i]), "data", y),
            arrowhead="filled",
            arrowcolor=color,
            zorder=float(quiver.get_zorder()),
        )
        marks.append(arrow)
    return marks


#: matplotlib arrow style -> (`ir.Text.arrowtail`, `ir.Text.arrowhead`).
ARROWS: dict[str, tuple[Any, Any]] = {
    "-": ("none", "none"),
    "->": ("none", "open"),
    "<-": ("open", "none"),
    "<->": ("open", "open"),
    "-|>": ("none", "filled"),
    "<|-": ("filled", "none"),
    "<|-|>": ("filled", "filled"),
}
#: matplotlib vertical alignment -> `ir.Text.baseline`.
BASELINES: dict[str, Any] = {
    "top": "top",
    "center": "middle",
    "center_baseline": "middle",
    "bottom": "bottom",
    "baseline": "alphabetic",
}


def _arc(patch: Any, ax: Axes) -> ir.Arc | str:
    if patch.get_transform() != ax.transData:
        return f"{_name(patch)}: not in data coordinates"
    radius = float(patch.r)
    arc = ir.Arc(
        x=float(patch.center[0]),
        y=float(patch.center[1]),
        radius=radius,
        theta=float(patch.theta1),
        theta2=float(patch.theta2),
        inner_radius=0.0 if patch.width is None else radius - float(patch.width),
        color=_hex(patch.get_facecolor()),
        edgecolor=_edge(patch.get_edgecolor()),
        linewidth=float(patch.get_linewidth()),
        label=_label(patch.get_label()),
        zorder=float(patch.get_zorder()),
    )
    return arc


def _pies(marks: list[ir.Mark]) -> list[ir.Mark]:
    """Wrap slices with the same centre and radii that follow each other in a pie."""
    related: list[ir.Mark] = []
    slices: list[ir.Arc] = []

    def close() -> None:
        if len(slices) > 1:
            related.append(ir.Group(kind="pie", marks=tuple(slices)))
        else:
            related.extend(slices)
        slices.clear()

    for mark in marks:
        if isinstance(mark, ir.Arc):
            if slices and _ring(slices[0]) != _ring(mark):
                close()
            slices.append(mark)
        else:
            close()
            related.append(mark)
    close()
    return related


def _ring(arc: ir.Arc) -> tuple[float, float, float, float]:
    return arc.x, arc.y, arc.radius, arc.inner_radius


def _mesh(mesh: Any, ax: Axes, x: _AxisReading, y: _AxisReading) -> ir.Heatmap | str:
    """Return the cells of `pcolormesh` or `pcolor` on a rectilinear grid."""
    corners = np.asarray(mesh.get_coordinates(), dtype=float)  # (rows+1, cols+1, 2)
    xs, ys = corners[0, :, 0], corners[:, 0, 1]
    rectilinear = np.allclose(corners[..., 0], xs) and np.allclose(
        corners[..., 1], ys[:, None]
    )
    if not rectilinear or mesh.get_transform() != ax.transData:
        return f"{type(mesh).__name__} not on a rectilinear grid in data units"
    values = np.ma.masked_invalid(np.ma.asarray(mesh.get_array(), dtype=float))
    if values.ndim != 2:
        return f"{type(mesh).__name__} of colours, not values"
    return _cells(mesh, values, xs, ys, x, y)


def _image(image: Any, ax: Axes, x: _AxisReading, y: _AxisReading) -> ir.Heatmap | str:
    """Return the cells of `imshow`: each pixel of the image is a cell."""
    values = np.ma.masked_invalid(np.ma.asarray(image.get_array(), dtype=float))
    if values.ndim != 2 or image.get_transform() != ax.transData:
        return "image of colours, or not in data units (imshow)"
    left, right, bottom, top = image.get_extent()
    rows, columns = values.shape
    xs = np.linspace(left, right, columns + 1)
    first, last = (top, bottom) if image.origin == "upper" else (bottom, top)
    ys = np.linspace(first, last, rows + 1)
    return _cells(image, values, xs, ys, x, y)


def _cells(
    artist: Any, values: Any, xs: Any, ys: Any, x: _AxisReading, y: _AxisReading
) -> ir.Heatmap:
    """Return a heatmap with columns and rows in increasing order."""
    if xs[-1] < xs[0]:
        xs, values = xs[::-1], values[:, ::-1]
    if ys[-1] < ys[0]:
        ys, values = ys[::-1], values[::-1]
    colors = np.asarray(artist.to_rgba(values, alpha=artist.get_alpha()), dtype=float)
    mask: list[list[bool]] = np.ma.getmaskarray(values).tolist()
    edges = artist.get_edgecolor() if hasattr(artist, "get_edgecolor") else []
    edge = edges[0] if len(edges) else (0, 0, 0, 0)
    widths = np.asarray(getattr(artist, "get_linewidth", lambda: [0.0])(), float)
    heatmap = ir.Heatmap(
        x=_coords((xs[:-1] + xs[1:]) / 2, x),
        y=_coords((ys[:-1] + ys[1:]) / 2, y),
        values=tuple(
            tuple(None if m else float(v) for v, m in zip(row, gaps, strict=True))
            for row, gaps in zip(values.filled(np.nan).tolist(), mask, strict=True)
        ),
        xedges=_coords(xs, x),
        yedges=_coords(ys, y),
        colors=tuple(
            tuple(None if m else _hex(c) for c, m in zip(row, gaps, strict=True))
            for row, gaps in zip(colors.tolist(), mask, strict=True)
        ),
        scale=_scale(artist),
        edgecolor=_edge(edge),
        linewidth=float(widths.ravel()[0]) if widths.size else 0.0,
        label=_label(artist.get_label()),
        zorder=float(artist.get_zorder()),
    )
    return heatmap


def _scale(mappable: Any) -> ir.Scale:
    """Return the colour scale of a mappable: classes, or a continuous colour map.

    Classes come from a `BoundaryNorm`, or from a colour map with few colours and
    a plain norm (equal classes from vmin to vmax).
    """
    from matplotlib.colors import BoundaryNorm, ListedColormap

    cmap, norm = mappable.get_cmap(), mappable.norm
    if isinstance(norm, BoundaryNorm):
        edges = [float(b) for b in norm.boundaries]
    elif (
        isinstance(cmap, ListedColormap)
        and cmap.N < 256
        and type(norm).__name__ == "Normalize"
    ):
        edges = [float(b) for b in np.linspace(norm.vmin, norm.vmax, cmap.N + 1)]
    else:
        colors = cmap(np.linspace(0, 1, cmap.N), alpha=mappable.get_alpha())
        scale = ir.Scale(
            type="linear",
            domain=(float(norm.vmin), float(norm.vmax)),
            range=tuple(_hex(c) for c in colors),
        )
        return scale
    middles = [(low + high) / 2 for low, high in itertools.pairwise(edges)]
    colors = cmap(norm(middles), alpha=mappable.get_alpha())
    scale = ir.Scale(
        type="threshold",
        domain=tuple(edges),
        range=tuple(_hex(c) for c in colors),
        names=tuple(f"{low:g} to {high:g}" for low, high in itertools.pairwise(edges)),
    )
    return scale


def _stairs(patch: Any, ax: Axes, x: _AxisReading) -> ir.Line | ir.Area | str:
    """Return `ax.stairs` as a step line, or as a step area down to the baseline.

    The last value is repeated at the last edge. The sides that unfilled stairs
    draw down to the baseline are not read.
    """
    values, edges, baseline = patch.get_data()
    label = _label(patch.get_label())
    if patch.orientation != "vertical" or patch.get_transform() != ax.transData:
        return f"{_name(patch)}: stairs not vertical or not in data coordinates"
    if patch.get_fill() and baseline is None:
        return f"{_name(patch)}: filled stairs without a baseline"
    xs = _values(np.asarray(edges), x)
    top = [float(v) for v in values]
    top.append(top[-1])
    if not patch.get_fill():
        line = ir.Line(
            x=xs,
            y=tuple(top),
            label=label,
            color=_hex(patch.get_edgecolor()),
            dash=_dash(patch.get_linestyle()),
            linewidth=float(patch.get_linewidth()),
            interpolate="step-after",
            zorder=float(patch.get_zorder()),
        )
        return line
    bottom = [
        float(b) for b in np.broadcast_to(np.asarray(baseline, float), len(values))
    ]
    bottom.append(bottom[-1])
    area = ir.Area(
        x=xs,
        height=tuple(t - b for t, b in zip(top, bottom, strict=True)),
        bottom=tuple(bottom),
        label=label,
        color=_hex(patch.get_facecolor()),
        **_pattern(patch),
        edgecolor=_edge(patch.get_edgecolor()),
        linewidth=float(patch.get_linewidth()),
        interpolate="step-after",
        zorder=float(patch.get_zorder()),
    )
    return area


def _stems(
    container: Any, ax: Axes, x: _AxisReading, y: _AxisReading
) -> ir.Group | str:
    """Return a stem plot: its heads as `Point`, a `Rule` per stem, and the base."""
    heads, stems, base = container.markerline, container.stemlines, container.baseline
    segments = np.asarray(stems.get_segments(), dtype=float).reshape(-1, 2, 2)
    if not np.allclose(segments[:, 0, 0], segments[:, 1, 0]):
        return f"{_name(container)}: horizontal stems"
    marks: list[ir.Mark] = []
    shape = _shape(heads.get_marker(), float(heads.get_markersize()) ** 2)
    if shape is not None:
        face = _hex(heads.get_markerfacecolor(), heads.get_alpha())
        edge = _hex(heads.get_markeredgecolor(), heads.get_alpha())
        marks.append(
            ir.Point(
                x=_values(heads.get_xdata(orig=True), x),
                y=_coords(np.asarray(heads.get_ydata(), float), y),
                size=shape[1],
                color=face,
                shape=shape[0],
                edgecolor="face" if edge == face else edge,
                linewidth=float(heads.get_markeredgewidth()),
                label=_label(container.get_label()),
                zorder=float(heads.get_zorder()),
            )
        )
    color = _hex(stems.get_colors()[0], stems.get_alpha())
    style = _collection_style(stems)
    for (x0, y0), (x1, y1) in segments:
        marks.append(
            ir.Rule(
                x=_coord(x0, "data", x),
                x2=_coord(x1, "data", x),
                y=_coord(y0, "data", y),
                y2=_coord(y1, "data", y),
                color=color,
                dash=style,
                linewidth=float(np.asarray(stems.get_linewidths(), float)[0]),
                zorder=float(stems.get_zorder()),
            )
        )
    if base.get_visible() and base.get_linestyle() not in ("None", "", " ", "none"):
        (x0, y0), (x1, y1) = np.asarray(base.get_xydata(), dtype=float)[[0, -1]]
        marks.append(
            ir.Rule(
                x=_coord(x0, "data", x),
                x2=_coord(x1, "data", x),
                y=_coord(y0, "data", y),
                y2=_coord(y1, "data", y),
                color=_hex(base.get_color(), base.get_alpha()),
                dash=_dash(base.get_linestyle()) or "solid",
                linewidth=float(base.get_linewidth()),
                zorder=float(base.get_zorder()),
            )
        )
    return ir.Group(kind="stem", marks=tuple(marks))


def _boxplots(
    ax: Axes, x: _AxisReading, y: _AxisReading, done: set[int]
) -> tuple[list[tuple[Any, ir.Box]], set[int]]:
    """Return the box plots that `Axes.boxplot` drew as plain artists.

    `boxplot` leaves no container, so a box is found by its shape: a closed
    rectangle (a line, or a PathPatch with `patch_artist`), a median line across
    it, and a whisker from each end of the box along its centre. Caps, outliers
    and a mean marker are taken if found. Boxes of the same style next to each
    other become one `Box`. Returns the boxes with an artist for drawing order,
    and the ids of all artists used.
    """
    from matplotlib.lines import Line2D
    from matplotlib.patches import PathPatch

    lines = [
        line
        for line in ax.lines
        if type(line) is Line2D
        and id(line) not in done
        and line.get_transform() is ax.transData
    ]
    patches = [
        p
        for p in ax.patches
        if type(p) is PathPatch
        and id(p) not in done
        and p.get_data_transform() is ax.transData
    ]
    points = {id(a): np.asarray(a.get_xydata(), float) for a in lines}
    points.update({id(p): np.asarray(p.get_path().vertices, float) for p in patches})
    used: set[int] = set()
    found = []
    for outline in [*lines, *patches]:
        corners = points[id(outline)]
        if len(corners) == 6:  # a patch's path repeats the start to close it
            corners = corners[:5]
        if len(corners) != 5 or not np.allclose(corners[0], corners[-1]):
            continue
        for along in (0, 1):  # 0: positions on x (vertical boxes); 1: on y
            box = _one_box(outline, corners, along, lines, points, used)
            if box is not None:
                found.append(box)
                break
    groups: list[list[dict[str, Any]]] = []
    for box in found:
        if groups and groups[-1][-1]["style"] == box["style"]:
            groups[-1].append(box)
        else:
            groups.append([box])
    marks = []
    for group in groups:
        first = group[0]
        orient, width, edgecolor, fill, zorder, has_mean = first["style"]
        axis = y if orient == "horizontal" else x
        positions = _positions([b["centre"] for b in group], axis)
        if positions is None:
            continue
        mark = ir.Box(
            x=positions,
            lowerfence=tuple(b["stats"][0] for b in group),
            q1=tuple(b["stats"][1] for b in group),
            median=tuple(b["stats"][2] for b in group),
            q3=tuple(b["stats"][3] for b in group),
            upperfence=tuple(b["stats"][4] for b in group),
            outliers=tuple(b["outliers"] for b in group),
            mean=tuple(b["mean"] for b in group) if has_mean else (),
            width=width,
            orient=orient,
            color=fill,
            edgecolor=edgecolor,
            label=_label(first["outline"].get_label()),
            zorder=zorder,
        )
        marks.append((first["outline"], mark))
        for box in group:
            used.update(box["used"])
    return marks, used


def _one_box(
    outline: Any,
    corners: np.ndarray,
    along: int,
    lines: list[Any],
    points: dict[int, np.ndarray],
    used: set[int],
) -> dict[str, Any] | None:
    """Return one box of a box plot, if the lines around `outline` make one."""
    value = 1 - along
    low, high = np.unique(corners[:, along])[[0, -1]]
    q1, q3 = np.unique(corners[:, value])[[0, -1]]
    if len(np.unique(corners[:, along])) != 2 or len(np.unique(corners[:, value])) != 2:
        return None
    centre = (low + high) / 2
    free = [line for line in lines if id(line) not in used and line is not outline]

    def pick(test: Callable[[np.ndarray], bool]) -> Any:
        for line in free:
            xy = points[id(line)]
            if id(line) not in taken and test(xy):
                taken.add(id(line))
                return line
        return None

    taken: set[int] = set()

    def segment(xy: np.ndarray) -> bool:
        return len(xy) == 2

    median = pick(
        lambda xy: (
            segment(xy)
            and np.isclose(xy[0, value], xy[1, value])
            and q1 <= xy[0, value] <= q3
            and np.allclose(sorted(xy[:, along]), (low, high))
        )
    )

    def whisker(end: float, outwards: int) -> Any:
        return pick(
            lambda xy: (
                segment(xy)
                and np.allclose(xy[:, along], centre)
                and np.isclose(xy[0, value], end)
                and (xy[1, value] - end) * outwards >= 0
            )
        )

    lower, upper = whisker(q1, -1), whisker(q3, 1)
    if median is None or lower is None or upper is None:
        return None
    lowerfence = float(points[id(lower)][1, value])
    upperfence = float(points[id(upper)][1, value])
    for fence in (lowerfence, upperfence):
        pick(
            lambda xy, fence=fence: (
                segment(xy)
                and np.allclose(xy[:, value], fence)
                and np.isclose(xy[:, along].mean(), centre)
            )
        )
    marker_only = [
        line
        for line in free
        if id(line) not in taken
        and line.get_linestyle() in ("None", "")
        and len(points[id(line)])
        and np.allclose(points[id(line)][:, along], centre)
    ]
    mean = None
    outliers: tuple[float, ...] = ()
    for line in marker_only:
        values = points[id(line)][:, value]
        if len(values) == 1 and q1 <= values[0] <= q3 and mean is None:
            mean = float(values[0])
        else:
            outliers = tuple(float(v) for v in values)
        taken.add(id(line))
    from matplotlib.lines import Line2D

    if isinstance(outline, Line2D):
        edgecolor, fill = _hex(outline.get_color(), outline.get_alpha()), None
    else:
        edgecolor = _hex(outline.get_edgecolor())
        face = to_rgba(outline.get_facecolor())
        fill = None if not outline.get_fill() or face[3] == 0 else _hex(face)
    orient = "vertical" if along == 0 else "horizontal"
    style = (
        orient,
        round(float(high - low), 9),  # widths computed per box differ in the last bit
        edgecolor,
        fill,
        float(outline.get_zorder()),
        mean is not None,
    )
    return {
        "outline": outline,
        "centre": float(centre),
        "stats": (
            lowerfence,
            float(q1),
            float(points[id(median)][0, value]),
            float(q3),
            upperfence,
        ),
        "outliers": outliers,
        "mean": mean,
        "style": style,
        "used": {id(outline), *taken},
    }


def _segments(collection: Any, x: _AxisReading, y: _AxisReading) -> list[ir.Mark] | str:
    """Return a `Rule` per straight segment of a LineCollection (`vlines`, `hlines`).

    The label goes on the first rule only, so a legend shows it once.
    """
    paths = collection.get_segments()
    if any(len(segment) != 2 for segment in paths):
        return _name(collection)
    colors = collection.get_colors()
    widths = np.atleast_1d(np.asarray(collection.get_linewidths(), float))
    dash = _collection_style(collection)
    label = _label(collection.get_label())
    rules: list[ir.Mark] = []
    for i, segment in enumerate(paths):
        (x1, y1), (x2, y2) = np.asarray(segment, float)
        rules.append(
            ir.Rule(
                x=_coord(x1, "data", x),
                x2=_coord(x2, "data", x),
                y=_coord(y1, "data", y),
                y2=_coord(y2, "data", y),
                color=_hex(colors[i % len(colors)]),
                dash=dash,
                linewidth=float(widths[i % len(widths)]),
                label=label if i == 0 else None,
                zorder=float(collection.get_zorder()),
            )
        )
    return rules


def _boxes(collection: Any, x: _AxisReading, y: _AxisReading) -> list[ir.Mark] | str:
    """Return a `Rect` per polygon of a PolyCollection that is an upright rectangle.

    `broken_barh` draws such rectangles. The label goes on the first only.
    """
    faces = collection.get_facecolors()
    edges = collection.get_edgecolors()
    widths = np.atleast_1d(np.asarray(collection.get_linewidths(), float))
    label = _label(collection.get_label())
    rects: list[ir.Mark] = []
    for i, path in enumerate(collection.get_paths()):
        corners = np.asarray(path.vertices, float)
        xs, ys = np.unique(corners[:, 0]), np.unique(corners[:, 1])
        if len(xs) != 2 or len(ys) != 2 or len(corners) not in (4, 5):
            return _name(collection)
        rects.append(
            ir.Rect(
                x=_coord(xs[0], "data", x),
                x2=_coord(xs[1], "data", x),
                y=_coord(ys[0], "data", y),
                y2=_coord(ys[1], "data", y),
                color=_hex(faces[i % len(faces)]) if len(faces) else None,
                **_pattern(collection),
                edgecolor=_edge(edges[i % len(edges)]) if len(edges) else None,
                linewidth=float(widths[i % len(widths)]),
                label=label if i == 0 else None,
                zorder=float(collection.get_zorder()),
            )
        )
    return rects


def _axline(
    line: Any, ax: Axes, x: _AxisReading, y: _AxisReading
) -> ir.Rule | str | None:
    """Return an `axline` as a `Rule`.

    A horizontal or vertical axline spans the plot, as `axhline` and `axvline`
    do. chartir has no sloped line without ends: a sloped axline runs from one
    edge of the view to the other, and a client that changes the limits shows a
    segment.
    """
    # private API: AxLine keeps the transform of its points only in `_transform`
    if line._transform is not ax.transData:
        return f"{_name(line)}: an axline not in data coordinates"
    x1, y1 = _number_pair(line.get_xy1(), ax)
    if line.get_xy2() is not None:
        x2, y2 = _number_pair(line.get_xy2(), ax)
        slope = np.inf if x2 == x1 else (y2 - y1) / (x2 - x1)
    else:
        slope = line.get_slope()
    dash = _dash(line.get_linestyle())
    if dash is None:  # no line drawn
        return None
    if np.isinf(slope):  # across the plot, as `axvline`
        ends = ((x1, "data"), (x1, "data"), (0.0, "axes"), (1.0, "axes"))
    elif slope == 0:  # across the plot, as `axhline`
        ends = ((0.0, "axes"), (1.0, "axes"), (y1, "data"), (y1, "data"))
    else:  # clipped to the view in x and in y
        low, high = sorted(ax.get_xlim())
        bottom, top = sorted(ax.get_ylim())
        at_bottom, at_top = sorted(x1 + (v - y1) / slope for v in (bottom, top))
        left, right = max(low, at_bottom), min(high, at_top)
        if left >= right:  # the line misses the view
            return None
        ends = (
            (left, "data"),
            (right, "data"),
            (y1 + slope * (left - x1), "data"),
            (y1 + slope * (right - x1), "data"),
        )
    (xa, xref), (xb, _), (ya, yref), (yb, _) = ends
    mark = ir.Rule(
        x=_coord(xa, xref, x),
        x2=_coord(xb, xref, x),
        y=_coord(ya, yref, y),
        y2=_coord(yb, yref, y),
        xref=xref,
        yref=yref,
        color=_hex(line.get_color(), line.get_alpha()),
        dash=dash,
        linewidth=float(line.get_linewidth()),
        label=_label(line.get_label()),
        zorder=float(line.get_zorder()),
    )
    return mark


def _number_pair(point: Any, ax: Axes) -> tuple[float, float]:
    return _number(point[0], ax.xaxis), _number(point[1], ax.yaxis)


def _collection_style(collection: Any) -> ir.Dash:
    """Return the dash of a LineCollection, e.g. "dashed"."""
    import matplotlib as mpl

    _offset, dashes = collection.get_linestyle()[0]
    if dashes is None:
        return "solid"
    width = float(np.asarray(collection.get_linewidths(), float)[0]) or 1.0
    scale = width if mpl.rcParams["lines.scale_dashes"] else 1.0
    patterns: dict[ir.Dash, Any] = {
        "dashed": mpl.rcParams["lines.dashed_pattern"],
        "dotted": mpl.rcParams["lines.dotted_pattern"],
        "dashdot": mpl.rcParams["lines.dashdot_pattern"],
    }
    for name, given in patterns.items():
        pattern = np.asarray(given, float) * scale
        if len(pattern) == len(dashes) and np.allclose(pattern, dashes):
            return name
    return tuple(float(d) for d in dashes)


def _flat(items: Any) -> list[Any]:
    """Return the artists of a container, also those in nested tuples."""
    flat = []
    for item in items:
        if isinstance(item, (tuple, list)):
            flat += _flat(item)
        elif item is not None:
            flat.append(item)
    return flat


def relate(marks: list[ir.Mark]) -> list[ir.Mark]:
    """Wrap bar series that stand in relation in a `Group`.

    Lines without a label that only trace the top of an area, as pandas'
    `plot.area` draws them, are dropped. Areas that each start where the one
    before ends, the first at 0 (as `stackplot` draws them), become a "stack".
    Bars, "stack": the bars at each position stack up from 0, each on the one before;
    positive and negative bars stack apart, as matplotlib draws them, and the
    order of the series does not matter. Other marks pass unchanged. Bars side by
    side ("dodge") are found while the Axes is read, from the drawn numbers.

    Parameters
    ----------
    marks : list of Mark
        Marks in drawing order.
    """
    marks = _pies(_stack_areas(_without_area_edges(marks)))
    hosts = [m for m in marks if _bar_of(m) is not None]
    bars = [b for m in hosts if (b := _bar_of(m)) is not None]
    if len(bars) < 2 or len({b.orient for b in bars}) > 1:
        return marks
    if not _is_stack(bars):
        return marks
    group = ir.Group(kind="stack", marks=tuple(hosts))
    first = next(i for i, m in enumerate(marks) if _bar_of(m) is not None)
    related: list[ir.Mark] = [m for m in marks if _bar_of(m) is None]
    related.insert(first, group)
    return related


def _bar_of(mark: ir.Mark) -> ir.Bar | None:
    """Return the bars of a mark: the mark itself, or the bars that carry errors."""
    if isinstance(mark, ir.Bar):
        return mark
    if isinstance(mark, ir.Group) and mark.kind == "with_errors":
        host = mark.marks[0]
        return host if isinstance(host, ir.Bar) else None
    return None


def _without_area_edges(marks: list[ir.Mark]) -> list[ir.Mark]:
    areas = [m for m in marks if isinstance(m, ir.Area) and m.orient == "vertical"]

    def edge(line: ir.Mark) -> bool:
        return (
            isinstance(line, ir.Line)
            and line.label is None
            and any(
                area.color[:7] == line.color[:7]  # the fill may be transparent
                and area.x == line.x
                and np.allclose(
                    np.add(area.bottom, area.height), line.y, equal_nan=True
                )
                for area in areas
            )
        )

    return [m for m in marks if not edge(m)]


def _stack_areas(marks: list[ir.Mark]) -> list[ir.Mark]:
    areas = [m for m in marks if isinstance(m, ir.Area)]
    if any(a.orient != "vertical" for a in areas):  # stackplot is vertical
        return marks
    if len(areas) < 2 or not np.allclose(areas[0].bottom, 0):
        return marks
    for below, above in itertools.pairwise(areas):
        top = np.add(below.bottom, below.height)
        if above.x != below.x or not np.allclose(above.bottom, top, equal_nan=True):
            return marks
    group = ir.Group(kind="stack", marks=tuple(areas))
    first = next(i for i, m in enumerate(marks) if isinstance(m, ir.Area))
    related: list[ir.Mark] = [m for m in marks if not isinstance(m, ir.Area)]
    related.insert(first, group)
    return related


def _is_stack(bars: list[ir.Bar]) -> bool:
    """Return whether the bars at each position stack up from 0, by sign."""
    stacks: dict[tuple[Any, bool], list[tuple[float, float]]] = {}
    for bar in bars:
        for x, height, bottom in zip(bar.x, bar.height, bar.bottom, strict=True):
            if not np.isnan(height) and height != 0:
                stacks.setdefault((x, height < 0), []).append((bottom, height))
    signs: dict[Any, set[bool]] = {}
    for x, negative in stacks:
        signs.setdefault(x, set()).add(negative)
    # bars share a position if they stack on each other, or if one goes up and
    # another down from 0 there
    shared = any(len(parts) > 1 for parts in stacks.values()) or any(
        len(both) == 2 for both in signs.values()
    )
    if not shared:
        return False
    for parts in stacks.values():
        top = 0.0
        for bottom, height in sorted(parts, key=lambda part: abs(part[0])):
            if not np.isclose(bottom, top):
                return False
            top = bottom + height
    return True


def _centres(container: BarContainer) -> tuple[list[float], float]:
    """Return the drawn centres of a container's bars and their thickness."""
    patches = list(container.patches)
    if container.orientation == "horizontal":
        return [p.get_y() + p.get_height() / 2 for p in patches], patches[
            0
        ].get_height()
    return [p.get_x() + p.get_width() / 2 for p in patches], patches[0].get_width()


def _dodged(containers: Sequence[Any]) -> dict[int, tuple[int, list[float]]]:
    """Return the bar containers that stand side by side, if all of them do.

    The test runs on the drawn numbers, before any unit conversion: each series
    is moved by the same amount at every position, and the moves are one bar
    width apart. Returns, per container id, its place from left (or bottom) and
    the middles of the positions.
    """
    bars = [
        c
        for c in containers
        if isinstance(c, BarContainer)
        and not hasattr(c, "__crawl__")
        and len(c.patches)
        and any(_shown(a) for a in _flat(c))
    ]
    if len(bars) < 2 or len({c.orientation for c in bars}) > 1:
        return {}
    readings = [_centres(c) for c in bars]
    width = readings[0][1]
    if len({len(c) for c, _ in readings}) > 1 or not all(
        np.isclose(w, width) for _, w in readings
    ):
        return {}
    xs = np.array([c for c, _ in readings], dtype=float)
    middles = xs.mean(axis=0)
    moves = xs - middles
    if not np.allclose(moves, moves[:, :1]):
        return {}
    order = np.argsort(moves[:, 0])
    if not np.allclose(np.diff(moves[order, 0]), width):
        return {}
    ranks = np.empty(len(bars), dtype=int)
    ranks[order] = np.arange(len(bars))
    return {
        id(c): (int(rank), middles.tolist())
        for c, rank in zip(bars, ranks, strict=True)
    }


def _dodge_group(
    found: list[tuple[Any, ir.Mark]], ranks: dict[int, int], unread: list[str]
) -> list[tuple[Any, ir.Mark]]:
    """Return the found marks with the dodged bars in one "dodge" group."""
    if not ranks:
        return found
    parts = [(ranks[id(a)], i, m) for i, (a, m) in enumerate(found) if id(a) in ranks]
    if len(parts) < len(ranks):
        unread.append("bars side by side, read in part: read as single series")
        return found
    first = min(i for _, i, _ in parts)
    group = ir.Group(kind="dodge", marks=tuple(m for _, _, m in sorted(parts)))
    rest = [pair for pair in found if id(pair[0]) not in ranks]
    rest.insert(first, (found[first][0], group))
    return rest


#: An inverse of an axis's unit conversion: numbers -> (values, time unit or None).
Inverse = Callable[[Sequence[float]], tuple[Sequence[Any], "str | None"]]


@dataclasses.dataclass
class _AxisReading:
    """An axis while it is read: its chartir node and the inverse of its conversion.

    The inverse turns the numbers matplotlib draws back into values. Each call
    reports a time unit ("quarter", ...) or None; the axis gets a time unit only
    if all calls on marks report the same one.
    """

    ir: ir.Axis
    mpl: MplAxis
    inverse: Inverse | None = None
    time_units: set[str | None] = dataclasses.field(default_factory=set)

    @property
    def unit(self) -> str:
        return self.ir.unit

    @property
    def categories(self) -> tuple[str, ...]:
        return self.ir.categories

    def to_dates(
        self, numbers: Sequence[float], series: bool = True
    ) -> list[datetime.datetime]:
        """Return the values of axis numbers on a date axis.

        Only the numbers of series (not of annotations) decide the time unit.
        """
        if self.inverse is None:
            return _dates(list(numbers))
        values, time_unit = self.inverse([float(n) for n in numbers])
        if series:
            self.time_units.add(time_unit)
        return [_datetime(v) for v in values]

    def finish(self, unread: list[str]) -> ir.Axis:
        """Return the chartir axis, with the time unit all its marks agree on."""
        units = self.time_units
        if len(units) == 1 and None not in units:
            return dataclasses.replace(self.ir, time_unit=next(iter(units)))
        if len(units) > 1 and units != {None}:
            unread.append(
                f"periods and dates mixed on the {self.ir.id} axis: read as dates"
            )
        return self.ir


def _inverse(axis: MplAxis) -> Inverse | None:
    """Return the inverse of the axis's conversion, if a library gives one.

    Looked for as a method ``__crawl_values__(axis, numbers)`` on the converter,
    the major locator and the major formatter, in this order; mplbridge brings
    the inverse of pandas' own time axis.
    """
    for owner in (
        _converter(axis),
        axis.get_major_locator(),
        axis.get_major_formatter(),
    ):
        method = getattr(owner, "__crawl_values__", None)
        if method is not None:
            return lambda numbers, method=method: method(axis, numbers)
    return _pandas_inverse(axis.get_major_formatter())


def _axis(
    axis: MplAxis,
    name: str,
    orient: ir.Orient,
    limits: tuple[float, float],
    label: str,
    unread: list[str],
) -> _AxisReading:
    converter = _converter(axis)
    grid, labels = _grid_and_labels(axis)
    if isinstance(converter, StrCategoryConverter):
        # private API: UnitData keeps the names by position only in `_mapping`
        mapping = axis.get_units()._mapping
        categories = tuple(sorted(mapping, key=mapping.__getitem__))
        return _AxisReading(
            ir.Axis(
                name,
                orient,
                "category",
                _floats(limits),
                categories,
                label,
                grid=grid,
                labels=labels,
            ),
            axis,
        )
    inverse = _inverse(axis)
    date_numbers = converter is not None and (
        type(converter).__module__ == "matplotlib.dates"
        or isinstance(converter, DateConverter)  # also pandas' DatetimeConverter
    )
    pandas_periods = _pandas_inverse(axis.get_major_formatter()) is not None
    if inverse is not None or date_numbers:
        # a limit is an end of the plot, not a value: date numbers convert
        # directly, as an inverse may snap a value to the start of its period
        if inverse is None or (date_numbers and not pandas_periods):
            low, high = _dates(list(limits))
        else:
            low, high = (_datetime(d) for d in inverse([float(n) for n in limits])[0])
        result = ir.Axis(
            name,
            orient,
            "date",
            (low, high),
            label=label,
            format=_date_format(axis),
            grid=grid,
            labels=labels,
        )
        return _AxisReading(result, axis, inverse)
    ticks, names = _tick_names(axis)
    template, factor, auto = (
        (None, 1.0, False)
        if names or _hides_labels(axis)
        else _number_format(axis, unread)
    )
    result = ir.Axis(
        name,
        orient,
        "number",
        _floats(limits),
        label=label,
        scale=axis.get_scale(),
        format=template,
        format_factor=factor,
        format_auto=auto,
        ticks=ticks,
        tick_labels=names,
        tick_step=_tick_step(axis, name, unread),
        grid=grid,
        labels=labels,
    )
    return _AxisReading(result, axis)


def _grid_and_labels(axis: MplAxis) -> tuple[bool, bool]:
    """Return whether an axis draws grid lines and tick labels.

    Read on the first major tick, which matplotlib makes from the axis's tick
    settings (`grid`, `tick_params`). A hidden axis or Axes draws neither; a
    `NullFormatter` or empty fixed labels (`set_ticklabels([])`) draw no labels.
    """
    if not (axis.get_visible() and axis.axes.axison):
        return False, False
    (tick,) = axis.get_major_ticks(1)
    grid = bool(tick.gridline.get_visible())
    labels = bool(tick.label1.get_visible() or tick.label2.get_visible())
    return grid, labels and not _hides_labels(axis)


def _hides_labels(axis: MplAxis) -> bool:
    """Return True if the formatter writes no tick labels: none, or all empty."""
    from matplotlib.ticker import FixedFormatter, NullFormatter

    formatter = axis.get_major_formatter()
    hides = isinstance(formatter, NullFormatter) or (
        isinstance(formatter, FixedFormatter) and not any(formatter.seq)
    )
    return hides


def _tick_step(axis: MplAxis, name: str, unread: list[str]) -> float | None:
    """Return the step of major ticks at multiples of it (`MultipleLocator`)."""
    from matplotlib.ticker import MultipleLocator

    locator = axis.get_major_locator()
    if not isinstance(locator, MultipleLocator):
        return None
    # the base has no public getter: around 0 the locator gives at least two
    # ticks, -step and 0 without an offset
    first, second = (float(v) for v in locator.tick_values(0.0, 0.0)[:2])
    step = second - first
    offset = float(np.remainder(first, step))
    if min(offset, step - offset) > 1e-9 * step:
        unread.append(
            f"ticks of the {name} axis are offset by {offset:g}: read as multiples "
            "of the step"
        )
    return step


def _date_format(axis: MplAxis) -> str | None:
    """Return the strftime format of a `DateFormatter`; None for other formatters."""
    from matplotlib.dates import DateFormatter

    formatter = axis.get_major_formatter()
    return str(formatter.fmt) if isinstance(formatter, DateFormatter) else None


#: The first letters of a pandas period frequency -> `ir.Axis.time_unit`.
TIME_UNITS = {
    "Y": "year",
    "A": "year",
    "Q": "quarter",
    "M": "month",
    "W": "week",
    "D": "day",
}


def _pandas_inverse(formatter: Any) -> Inverse | None:
    """Return the inverse of pandas' time axis: period numbers to period starts.

    pandas plots a series with a `PeriodIndex`, or a `DatetimeIndex` with a
    regular frequency, at period numbers (2024Q1 is 216) and keeps the frequency
    in its own formatter. A number between two periods lies between their starts.
    """
    if type(formatter).__name__ != "TimeSeries_DateFormatter" or not type(
        formatter
    ).__module__.startswith("pandas."):
        return None
    import pandas as pd

    freq = formatter.freq

    def period(ordinal: int) -> Any:  # pandas types it as Period or NaT
        return pd.Period(ordinal=ordinal, freq=freq)

    code = period(0).freqstr.split("-")[0].upper()
    time_unit = TIME_UNITS.get(code)

    def inverse(numbers: Sequence[float]) -> tuple[list[datetime.datetime], str | None]:
        starts = []
        for number in numbers:
            whole = int(np.floor(number))
            start = period(whole).start_time
            if number != whole:
                end = period(whole + 1).start_time
                start = start + (end - start) * (number - whole)
            starts.append(start.to_pydatetime())
        return starts, time_unit

    return inverse


def _tick_names(axis: MplAxis) -> tuple[tuple[float, ...], tuple[str, ...]]:
    """Return fixed ticks whose labels name them, e.g. `set_yticks(ticks, labels)`.

    Labels that a formatter computes and that show their position as a number
    are not names; labels set as text (`FixedFormatter`) are kept as they are.
    """
    from matplotlib.ticker import FixedFormatter, FixedLocator, ScalarFormatter

    locator, formatter = axis.get_major_locator(), axis.get_major_formatter()
    if not isinstance(locator, FixedLocator) or isinstance(formatter, ScalarFormatter):
        return (), ()
    ticks = [float(t) for t in locator()]
    names = [str(name) for name in formatter.format_ticks(ticks)]

    def shows_position(position: float, name: str) -> bool:
        try:
            return bool(np.isclose(float(name.replace("\u2212", "-")), position))
        except ValueError:
            return False

    pairs = [(t, n) for t, n in zip(ticks, names, strict=True) if n]
    if not isinstance(formatter, FixedFormatter) and all(
        shows_position(t, n) for t, n in pairs
    ):
        return (), ()
    return tuple(t for t, _ in pairs), tuple(n for _, n in pairs)


def _number_format(axis: MplAxis, unread: list[str]) -> tuple[str | None, float, bool]:
    """Return how the tick labels show the values: format string, factor, auto.

    Reads `StrMethodFormatter`, `FormatStrFormatter` ("%.1f", "%d") and
    `PercentFormatter` with any `xmax`, `decimals` and `symbol`; the automatic
    formats give None.
    """
    from matplotlib.ticker import (
        FormatStrFormatter,
        LogFormatter,
        PercentFormatter,
        ScalarFormatter,
        StrMethodFormatter,
    )

    formatter = axis.get_major_formatter()
    if isinstance(formatter, (ScalarFormatter, LogFormatter)):
        return None, 1.0, False
    if isinstance(formatter, StrMethodFormatter):
        return formatter.fmt, 1.0, False
    if isinstance(formatter, FormatStrFormatter):
        match = re.fullmatch(r"(.*?)%(,?)([di]|\.\d+f)(.*)", formatter.fmt)
        if match and "%" not in match.group(1) + match.group(4).replace("%%", ""):
            prefix, comma, kind, suffix = match.groups()
            spec = comma + ("d" if kind in "di" else kind)
            text = "{x:" + spec + "}"
            return _brace(prefix) + text + _brace(suffix.replace("%%", "%")), 1.0, False
    if isinstance(formatter, PercentFormatter):
        decimals = formatter.decimals
        auto = decimals is None
        if auto:  # as matplotlib chooses them for the current view
            low, high = axis.get_view_interval()
            shown = formatter.format_pct(0.0, abs(float(high) - float(low)))
            found = re.search(r"\.(\d+)", shown)
            decimals = len(found.group(1)) if found else 0
        symbol = formatter.symbol or ""
        if formatter.xmax == 1 and symbol == "%":
            return "{x:." + str(decimals) + "%}", 1.0, auto
        factor = 100.0 / float(formatter.xmax)
        return "{x:." + str(decimals) + "f}" + _brace(symbol), factor, auto
    name = "x" if axis is axis.axes.xaxis else "y"
    unread.append(f"tick labels of the {name} axis by {type(formatter).__name__}")
    return None, 1.0, False


def _brace(text: str) -> str:
    """Return text with its braces doubled, for a Python format string."""
    return text.replace("{", "{{").replace("}", "}}")


def _converter(axis: MplAxis) -> Any:
    get = getattr(axis, "get_converter", None)  # matplotlib >= 3.10
    return get() if get is not None else axis.converter


def _floats(limits: tuple[float, float]) -> tuple[float, float]:
    return (float(limits[0]), float(limits[1]))


def _values(values: Any, axis: _AxisReading) -> tuple[Any, ...]:
    array = np.asarray(values)
    if axis.unit == "date" and axis.inverse is not None:
        numbers = np.asarray(axis.mpl.convert_units(values), dtype=float)
        return tuple(axis.to_dates(numbers.tolist()))
    if axis.unit == "date":
        # the numbers as drawn: a converter may draw a period at its start
        numbers = np.asarray(axis.mpl.convert_units(values), dtype=float)
        return tuple(_dates(numbers.tolist()))
    if axis.unit == "category":
        return tuple(str(v) for v in array.tolist())
    return tuple(float(v) for v in array.tolist())


def _datetime(value: Any) -> datetime.datetime:
    if isinstance(value, datetime.datetime):
        return value
    return datetime.datetime(value.year, value.month, value.day)


def _label(label: str | None) -> str | None:
    return None if not label or label.startswith("_") else label


def _line(line: Any, x: _AxisReading, y: _AxisReading) -> ir.Line:
    shape = _shape(line.get_marker(), float(line.get_markersize()) ** 2)
    color = _hex(line.get_color(), line.get_alpha())
    face = line.get_markerfacecolor()
    filled = shape is None or str(face).lower() != "none"
    fill = _hex(face, line.get_alpha()) if shape is not None and filled else color
    mark = ir.Line(
        x=_values(line.get_xdata(orig=True), x),
        y=_values(line.get_ydata(orig=True), y)
        if y.unit != "number"
        else tuple(float(v) for v in np.asarray(line.get_ydata(), dtype=float)),
        label=_label(line.get_label()),
        color=color,
        dash=_dash(line.get_linestyle()),
        linewidth=float(line.get_linewidth()),
        shape=None if shape is None else shape[0],
        size=36.0 if shape is None else shape[1],
        filled=filled,
        markerfill=None if fill == color else fill,
        interpolate=INTERPOLATIONS.get(line.get_drawstyle(), "linear"),
        zorder=float(line.get_zorder()),
    )
    return mark


#: matplotlib draw style -> `ir.Line.interpolate`.
INTERPOLATIONS: dict[str, ir.Interpolate] = {
    "steps": "step-before",
    "steps-pre": "step-before",
    "steps-mid": "step",
    "steps-post": "step-after",
}
#: matplotlib marker -> `ir.Point.shape`.
SHAPES = {
    "o": "circle",
    "s": "square",
    "D": "diamond",
    "d": "diamond-tall",
    "^": "triangle-up",
    "v": "triangle-down",
    "<": "triangle-left",
    ">": "triangle-right",
    "P": "cross",
    "+": "cross-thin",
    "X": "x",
    "x": "x-thin",
    "p": "pentagon",
    "h": "hexagon",
    "*": "star",
}


def _shape(marker: Any, size: float) -> tuple[str, float] | None:
    """Return a marker's shape and area in points squared; None for no marker.

    The point marker "." is a circle of half the diameter.
    """
    if marker in (None, "None", "none", "", " "):
        return None
    if marker == ".":
        return "circle", size / 4
    return SHAPES.get(str(marker), "custom"), size


def _bar(
    container: BarContainer,
    x: _AxisReading,
    y: _AxisReading,
    middles: list[float] | None = None,
) -> ir.Bar | str:
    """Return the bars of a container; dodged bars stand at `middles`."""
    patches = list(container.patches)
    horizontal = container.orientation == "horizontal"
    centres, width = _centres(container)
    if middles is not None:
        centres = middles
    if horizontal:  # positions along y, values along x
        bottom = [p.get_x() for p in patches]
    else:
        bottom = [p.get_y() for p in patches]
    positions = _positions(centres, y if horizontal else x)
    if positions is None:
        return f"{_name(container)}: bars between category positions"
    first = patches[0]
    faces = [_hex(p.get_facecolor()) for p in patches]
    mark = ir.Bar(
        x=positions,
        height=tuple(float(v) for v in np.asarray(container.datavalues, dtype=float)),
        bottom=tuple(float(b) for b in bottom),
        width=float(width),
        label=_label(container.get_label()),
        color=_hex(first.get_facecolor()),
        colors=() if len(set(faces)) == 1 else tuple(faces),
        **_pattern(first),
        edgecolor=_hex(first.get_edgecolor()),
        linewidth=float(first.get_linewidth()),
        orient="horizontal" if horizontal else "vertical",
        zorder=float(first.get_zorder()),
    )
    return mark


def _positions(centres: list[float], axis: _AxisReading) -> tuple[Any, ...] | None:
    """Return positions in data units, or None if they are not on the categories."""
    if axis.unit == "category":
        indices = [round(c) for c in centres]
        if not np.allclose(indices, centres) or not all(
            0 <= i < len(axis.categories) for i in indices
        ):
            return None
        return tuple(axis.categories[i] for i in indices)
    if axis.unit == "date":
        return tuple(axis.to_dates(centres))
    return tuple(float(c) for c in centres)


def _area(collection: Any, x: _AxisReading, y: _AxisReading) -> ir.Area | str | None:
    """Return the area of a `fill_between`, read from its polygons.

    A polygon of n points is: the first point of edge 2, the n points of edge 1
    (`y1`), the last point of edge 2, the n points of edge 2 (`y2`) backwards, and
    the closing point. Gaps (NaN) split the area into several polygons. With
    `step="post"`, every second point of an edge is a data point. A
    `fill_betweenx` is the same with x and y swapped.
    """
    label = collection.get_label()
    across = collection.t_direction == "y"
    step = collection._step  # private API: no getter for the step
    if step not in (None, "post"):
        return f"{_name(collection)}: fill_between with step={step!r}"
    paths = collection.get_paths()
    if not paths:
        return None
    every = 2 if step == "post" else 1
    xs, lows, highs = [], [], []
    for path in paths:
        v = np.asarray(path.vertices)
        if across:
            v = v[:, ::-1]
        n = (len(v) - 3) // 2
        xs.append(v[1 : 1 + n : every, 0])
        lows.append(v[1 : 1 + n : every, 1])
        highs.append(v[2 + n : 2 + 2 * n, 1][::-1][::every])
    low, high = np.concatenate(lows), np.concatenate(highs)
    positions = _positions([float(v) for v in np.concatenate(xs)], y if across else x)
    if positions is None:
        return f"{_name(collection)}: an area between category positions"
    edges = collection.get_edgecolor()
    mark = ir.Area(
        x=positions,
        height=tuple(float(v) for v in high - low),
        bottom=tuple(float(v) for v in low),
        orient="horizontal" if across else "vertical",
        label=_label(label),
        color=_hex(collection.get_facecolor()[0]),
        **_pattern(collection),
        edgecolor=_hex(edges[0]) if len(edges) else None,
        linewidth=float(collection.get_linewidth()[0]),
        interpolate="linear" if step is None else "step-after",
        zorder=float(collection.get_zorder()),
    )
    return mark


#: Markers that `_marker_of` recognises by their shape; "." last, as it is a circle.
MARKERS = (*SHAPES, ".")


def _in_data(ax: Axes, collection: Any) -> bool:
    """Return whether a collection's offsets (e.g. scatter's points) are in data."""
    return collection.get_offset_transform().contains_branch(ax.transData)


def _paths_in_data(ax: Axes, collection: Any) -> bool:
    """Return whether a collection's paths are in data, with no offsets."""
    offsets = np.asarray(collection.get_offsets(), dtype=float)
    return collection.get_transform() is ax.transData and not offsets.any()


def _point(collection: Any, x: _AxisReading, y: _AxisReading) -> ir.Point | str | None:
    """Return the markers of `ax.scatter`; colours mapped by value are resolved."""
    label = collection.get_label()
    xy = np.asarray(collection.get_offsets(), dtype=float)
    if not len(xy):
        return None
    values: tuple[float, ...] = ()
    if collection.get_array() is not None:
        collection.update_scalarmappable()  # maps values to colours, as drawing does
        array = np.ma.filled(np.ma.asarray(collection.get_array(), float), np.nan)
        if array.size == len(xy):
            values = tuple(float(v) for v in array.ravel())
    faces = np.broadcast_to(
        np.asarray(collection.get_facecolors(), float), (len(xy), 4)
    )
    edges = np.asarray(collection.get_edgecolors(), dtype=float)
    sizes = np.broadcast_to(np.asarray(collection.get_sizes(), float), (len(xy),))
    xs, ys = _positions(list(xy[:, 0]), x), _positions(list(xy[:, 1]), y)
    if xs is None or ys is None:
        return f"{_name(collection)}: markers between category positions"
    same_color = bool(np.allclose(faces, faces[0]))
    if not len(edges):
        edgecolor = None
    elif len(edges) in (1, len(faces)) and np.allclose(edges, faces):
        edgecolor = "face"
    else:
        edgecolor = _hex(edges[0])
    paths = collection.get_paths()
    marker = _marker_of(paths[0]) if paths else "o"
    shrink = 4 if marker == "." else 1  # "." is a circle of half the diameter
    mark = ir.Point(
        x=xs,
        y=ys,
        size=float(sizes[0]) / shrink,
        sizes=()
        if np.allclose(sizes, sizes[0])
        else tuple(float(s) / shrink for s in sizes),
        color=_hex(faces[0]),
        colors=() if same_color else tuple(_hex(f) for f in faces),
        values=values,
        scale=None if not values else _scale(collection),
        shape="custom" if marker == "custom" else (_shape(marker, 1.0) or ("",))[0],
        edgecolor=edgecolor,
        linewidth=float(np.asarray(collection.get_linewidths(), float)[0]),
        label=_label(label),
        zorder=float(collection.get_zorder()),
    )
    return mark


def _marker_of(path: Any) -> str:
    """Return the matplotlib marker whose shape `path` has, "custom" if none."""
    for marker in MARKERS:
        style = MarkerStyle(marker)
        shape = np.asarray(style.get_path().transformed(style.get_transform()).vertices)
        vertices = np.asarray(path.vertices)
        if shape.shape == vertices.shape and np.allclose(shape, vertices):
            return marker
    return "custom"


def _dates(numbers: list[float]) -> list[datetime.datetime]:
    from matplotlib.dates import num2date

    return [num2date(n).replace(tzinfo=None) for n in numbers]
