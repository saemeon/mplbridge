"""Write chartir to a target: one call per mark, problems collected in one place."""

from __future__ import annotations

import dataclasses
from typing import Any

from chartbridge import ir
from chartbridge.client import Target, Unsupported

__all__ = ["write"]


def write(chart: ir.Chart, target: Target, *, strict: bool = False) -> list[str]:
    """Write one chart to a target and return what it could not show.

    Each mark becomes a call of the target's matplotlib-shaped methods. A group
    goes to the target's method of its kind (e.g. `stack`) if the target has
    one, else its parts are written one by one. The problems are also added to
    the target's `problems` list, if it has one.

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

    def attempt(name: str, *args: Any, **kwargs: Any) -> None:
        method = getattr(target, name, None)
        try:
            if method is None:
                raise Unsupported(f"{type(target).__name__} cannot show {name}")
            method(*args, **kwargs)
        except Unsupported as error:
            if strict:
                raise ValueError(str(error)) from error
            problems.append(str(error))

    axes = [("x", chart.x, {}), ("y", chart.y, {})]
    if chart.y2 is not None:
        axes.append(("y", chart.y2, {"yaxis": "y2"}))
    for name, axis, which in axes:  # before the marks and limits: they depend on it
        if axis.scale != "linear":
            attempt(f"set_{name}scale", axis.scale, **which)
    for mark in chart.marks:
        _write_mark(mark, target, attempt)
    if chart.x.limits is not None:
        attempt("set_xlim", *_limits(chart.x))
    if chart.y.limits is not None:
        attempt("set_ylim", *_limits(chart.y))
    if chart.title:
        attempt("set_title", chart.title)
    if chart.x.label:
        attempt("set_xlabel", chart.x.label)
    if chart.y.label:
        attempt("set_ylabel", chart.y.label)
    if chart.y2 is not None:
        if chart.y2.limits is not None:
            attempt("set_ylim", *_limits(chart.y2), yaxis="y2")
        if chart.y2.label:
            attempt("set_ylabel", chart.y2.label, yaxis="y2")
    if chart.x.time_unit is not None:
        attempt("set_xtimeunit", chart.x.time_unit)
    for name, axis, which in axes:
        if axis.format is not None:
            attempt(f"set_{name}format", axis.format, **which)
        if axis.ticks:
            attempt(f"set_{name}ticks", axis.ticks, axis.tick_labels, **which)
    if chart.legend and chart.legend_order:
        attempt("legend", chart.legend_order)
    elif chart.legend:
        attempt("legend")
    problems += [f"not read: {what}" for what in chart.unread]
    found = getattr(target, "problems", None)
    if isinstance(found, list):
        found.extend(problems)
    return problems


#: Groups a target may draw as a whole, and the arguments their parts drop.
GROUPS = {"stack": ("bottom",), "dodge": (), "with_errors": (), "stem": (), "pie": ()}
#: Mark class -> target method and the fields passed as positional data.
CALLS: dict[type, tuple[str, tuple[str, ...]]] = {
    ir.Line: ("line", ("x", "y")),
    ir.Bar: ("bar", ("x", "height")),
    ir.Area: ("area", ("x", "height")),
    ir.Point: ("point", ("x", "y")),
    ir.ErrorBar: ("errorbar", ("x", "y")),
    ir.Rule: ("rule", ("x", "x2", "y", "y2")),
    ir.Rect: ("rect", ("x", "x2", "y", "y2")),
    ir.Text: ("text", ("x", "y", "text")),
    ir.Arc: ("arc", ("x", "y", "radius", "theta", "theta2")),
    ir.Heatmap: ("heatmap", ("x", "y", "values")),
    ir.Box: ("box", ("x",)),
}

#: A part of a group call: (method, keyword arguments) for a mark, or (group kind,
#: list of parts) for a nested group.
Part = tuple[str, Any]


def _write_mark(mark: ir.Mark, target: Target, attempt: Any) -> None:
    if isinstance(mark, ir.Group):
        if mark.kind in GROUPS and _callable(mark):
            parts = _parts(mark, GROUPS[mark.kind])
            try:
                getattr(target, mark.kind)(parts)
                return
            except Unsupported:
                pass  # the target draws the parts instead
        for part in mark.marks:
            _write_mark(part, target, attempt)
        return
    if type(mark) not in CALLS:
        attempt(type(mark).__name__.lower())
        return
    method, data = CALLS[type(mark)]
    attempt(method, *(getattr(mark, f) for f in data), **_style(mark, data))


def _callable(group: ir.Group) -> bool:
    return all(
        type(m) in CALLS
        or (isinstance(m, ir.Group) and m.kind in GROUPS and _callable(m))
        for m in group.marks
    )


def _parts(group: ir.Group, drop: tuple[str, ...]) -> list[Part]:
    parts: list[Part] = []
    for mark in group.marks:
        if isinstance(mark, ir.Group):
            parts.append((mark.kind, _parts(mark, drop)))
        else:
            method, _ = CALLS[type(mark)]
            call = {k: v for k, v in dataclasses.asdict(mark).items() if k not in drop}
            parts.append((method, call))
    return parts


def _style(mark: Any, data: tuple[str, ...]) -> dict[str, Any]:
    return {k: v for k, v in dataclasses.asdict(mark).items() if k not in data}


def _limits(axis: ir.Axis) -> tuple[Any, Any]:
    assert axis.limits is not None
    return axis.limits
