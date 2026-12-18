"""Write plotir to a target: one call per mark, problems collected in one place."""

from __future__ import annotations

import dataclasses
from typing import Any

from plotbridge import ir
from plotbridge.client import Target, Unsupported

__all__ = ["write"]


def write(chart: ir.Chart, target: Target, *, strict: bool = False) -> list[str]:
    """Write one chart to a target and return what it could not show.

    Each mark becomes a call of the target's matplotlib-shaped methods. A group
    goes to the target's method of its kind (e.g. `stack`) if the target has
    one, else its parts are written one by one. The problems are also added to
    the target's `problems` list, if it has one.

    Parameters
    ----------
    chart : plotbridge.ir.Chart
        The chart to write.
    target : plotbridge.client.Target
        The client or target to write to.
    strict : bool
        If True, raise `ValueError` on the first problem instead of collecting it.
    """
    problems: list[str] = []

    def attempt(name: str, *args: Any, **kwargs: Any) -> None:
        try:
            getattr(target, name)(*args, **kwargs)
        except Unsupported as error:
            if strict:
                raise ValueError(str(error)) from error
            problems.append(str(error))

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
    if chart.legend:
        attempt("legend")
    problems += [f"not read: {what}" for what in chart.unread]
    found = getattr(target, "problems", None)
    if isinstance(found, list):
        found.extend(problems)
    return problems


#: Groups a target may draw as a whole, and the `bar` arguments its parts drop.
GROUPS = {"stack": ("bottom",), "dodge": ()}


def _write_mark(mark: ir.Mark, target: Target, attempt: Any) -> None:
    if isinstance(mark, ir.Line):
        attempt("line", mark.x, mark.y, **_style(mark, ("x", "y")))
    elif isinstance(mark, ir.Bar):
        attempt("bar", mark.x, mark.height, **_style(mark, ("x", "height")))
    elif isinstance(mark, ir.Group):
        bars = [m for m in mark.marks if isinstance(m, ir.Bar)]
        if mark.kind in GROUPS and len(bars) == len(mark.marks):
            calls = [_bar_call(bar, GROUPS[mark.kind]) for bar in bars]
            try:
                getattr(target, mark.kind)(calls)
                return
            except Unsupported:
                pass  # the target draws the parts instead
        for part in mark.marks:
            _write_mark(part, target, attempt)


def _style(mark: Any, data: tuple[str, ...]) -> dict[str, Any]:
    return {k: v for k, v in dataclasses.asdict(mark).items() if k not in data}


def _bar_call(bar: ir.Bar, drop: tuple[str, ...]) -> dict[str, Any]:
    call = {"x": bar.x, "height": bar.height, **_style(bar, ("x", "height", *drop))}
    return call


def _limits(axis: ir.Axis) -> tuple[Any, Any]:
    assert axis.limits is not None
    return axis.limits
