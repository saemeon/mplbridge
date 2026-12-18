"""Write chartir to a target: one call per mark or table, problems in one place."""

from __future__ import annotations

from typing import Any

from chartbridge import ir
from chartbridge.client import TableClient, TableTarget, Target, Unsupported

__all__ = ["write", "write_figure", "write_table"]


def write_table(
    table: ir.Table, target: TableTarget, *, strict: bool = False
) -> list[str]:
    """Write one table to a target and return what it could not show.

    The target's `table` method gets the whole table. A `TableClient` writes its
    data, spans and styles and keeps the problems in its `problems`, as its
    `table` method does; another target either shows the table or raises
    `Unsupported`.

    Parameters
    ----------
    table : chartbridge.ir.Table
        The table to write.
    target : chartbridge.client.TableTarget
        The client or writer to write to.
    strict : bool
        If True, raise `ValueError` on the first problem instead of collecting it.
    """
    problems: list[str] = []
    key = f"table {table.key}: " if table.key else ""
    try:
        if isinstance(target, TableClient):
            problems += target.write(table, strict=strict)
        elif hasattr(target, "table"):
            target.table(table)
        else:
            raise Unsupported(f"{type(target).__name__} cannot show tables")
    except Unsupported as error:
        if strict:
            raise ValueError(f"{key}{error}") from error
        problems.append(f"{key}{error}")
    problems += [f"{key}not read: {what}" for what in table.unread]
    if isinstance(target, TableClient):
        target.problems = list(problems)
    return problems


def write_figure(figure: ir.Figure, target: Any, *, strict: bool = False) -> list[str]:
    """Write every chart and table of a figure to one target; return the problems.

    Each chart goes through `write`, each table through `write_table`. A target
    that shows both implements `Target` and `TableTarget`.

    Parameters
    ----------
    figure : chartbridge.ir.Figure
        The figure to write.
    target : object
        The client or writer to write to.
    strict : bool
        If True, raise `ValueError` on the first problem instead of collecting it.
    """
    problems: list[str] = []
    for chart in figure.charts:
        problems += write(chart, target, strict=strict)
    for table in figure.tables:
        problems += write_table(table, target, strict=strict)
    problems += [f"not read: {what}" for what in figure.unread]
    return problems


def write(chart: ir.Chart, target: Target, *, strict: bool = False) -> list[str]:
    """Write one chart to a target and return what it could not show.

    Each mark goes to the target's method of its kind (e.g. `line`). A group goes
    to the method of its kind (e.g. `stack`), or to `group` for a kind with no
    method of its own; if the target cannot show it as a whole, its parts are
    written one by one. Parts drawn alone change the meaning only in a "dodge"
    (they overlap); that fallback is a problem. The target is not asked to keep
    the problems.

    Parameters
    ----------
    chart : chartbridge.ir.Chart
        The chart to write.
    target : chartbridge.client.Target
        The client or target to write to.
    strict : bool
        If True, raise `ValueError` on the first problem instead of collecting it.
    """
    problems: list[str] = []

    def note(problem: str, error: Exception | None = None) -> None:
        if strict:
            raise ValueError(problem) from error
        problems.append(problem)

    def attempt(name: str, *args: Any, **kwargs: Any) -> None:
        method = getattr(target, name, None)
        try:
            if method is None:
                raise Unsupported(f"{type(target).__name__} cannot show {name}")
            method(*args, **kwargs)
        except Unsupported as error:
            note(str(error), error)

    for axis in chart.axes:  # first: a target may need the axes to place the marks
        name = _direction(axis)
        method = getattr(target, f"set_{name}unit", None)
        if method is not None:  # a target that is no `Target` need not have it
            method(axis.unit, axis.categories, orient=axis.orient, **_which(axis))
    for axis in chart.axes:  # before the marks and limits: they depend on it
        if axis.scale != "linear":
            attempt(f"set_{_direction(axis)}scale", axis.scale, **_which(axis))
    for mark in chart.marks:
        _write_mark(mark, target, attempt, note)
    if chart.title:
        attempt("set_title", chart.title)
    for axis in chart.axes:
        name, which = _direction(axis), _which(axis)
        if axis.limits is not None:
            attempt(f"set_{name}lim", *axis.limits, auto=axis.autoscale, **which)
        if axis.label:
            attempt(f"set_{name}label", axis.label, **which)
        if axis.time_unit is not None:
            attempt(f"set_{name}timeunit", axis.time_unit, **which)
        if axis.format is not None:
            scaled = {}
            if axis.format_factor != 1 or axis.format_auto:
                scaled = {"factor": axis.format_factor, "auto": axis.format_auto}
            attempt(f"set_{name}format", axis.format, **which, **scaled)
        if axis.ticks:
            attempt(f"set_{name}ticks", axis.ticks, axis.tick_labels, **which)
        if axis.tick_step is not None:
            attempt(f"set_{name}tickstep", axis.tick_step, **which)
        if axis.grid:
            attempt(f"set_{name}grid", True, **which)
        if not axis.labels:
            attempt(f"set_{name}ticklabels_visible", False, **which)
    for legend in chart.legends:
        attempt("legend", legend)
    problems += [f"not read: {what}" for what in chart.unread]
    return problems


#: Group kinds with a target method of their own.
GROUPS = ("stack", "dodge", "with_errors", "stem", "pie")
#: Mark class -> target method.
CALLS: dict[type, str] = {
    ir.Line: "line",
    ir.Bar: "bar",
    ir.Area: "area",
    ir.Point: "point",
    ir.ErrorBar: "errorbar",
    ir.Rule: "rule",
    ir.Rect: "rect",
    ir.Text: "text",
    ir.Arc: "arc",
    ir.Heatmap: "heatmap",
    ir.Box: "box",
}


def _write_mark(mark: ir.Mark, target: Target, attempt: Any, note: Any) -> None:
    if isinstance(mark, ir.Group):
        method = getattr(target, mark.kind if mark.kind in GROUPS else "group", None)
        reason = None
        if method is not None:
            try:
                method(mark)
                return
            except Unsupported as error:
                reason = error  # the target draws the parts instead
        if mark.kind == "dodge":
            why = f": {reason}" if reason is not None else ""
            note(
                f"{type(target).__name__} drew the bars of a dodge group on top of "
                f"each other{why}",
                reason,
            )
        for part in mark.marks:
            _write_mark(part, target, attempt, note)
        return
    attempt(CALLS.get(type(mark), type(mark).__name__.lower()), mark)


def _direction(axis: ir.Axis) -> str:
    return axis.id[0]


def _which(axis: ir.Axis) -> dict[str, str]:
    """Return the keyword that names a non-main axis, e.g. {"yaxis": "y2"}."""
    if axis.id in ("x", "y"):
        return {}
    return {f"{_direction(axis)}axis": axis.id}
