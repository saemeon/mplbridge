"""Clients that chartir is written to: the target protocol and the base classes."""

from __future__ import annotations

import copy
from collections.abc import Callable, Mapping, Sequence
from typing import TYPE_CHECKING, Any, ClassVar

if TYPE_CHECKING:
    from typing_extensions import Self

    from chartbridge import ir
    from chartbridge.table import Block

__all__ = [
    "Change",
    "ChartClient",
    "RestChartClient",
    "TableClient",
    "TableTarget",
    "Target",
    "Unsupported",
    "merge",
]

#: What `ChartClient.update_config` takes: settings by path, or a function.
Change = Mapping[str, Any] | Callable[[dict[str, Any]], "dict[str, Any] | None"]


class Unsupported(Exception):  # noqa: N818 - reads as "raise Unsupported(...)"
    """Raised by a target that cannot show what it was asked to show.

    Parameters
    ----------
    *args
        The message.
    blocks : sequence of tuple of int, optional
        For `TableClient.style_cells`: the blocks it left out, after it set the
        property on the others. If None, it left out all of them.
    """

    def __init__(self, *args: object, blocks: Sequence[Block] | None = None) -> None:
        super().__init__(*args)
        self.blocks = None if blocks is None else tuple(blocks)


class Target:
    """The methods `chartbridge.write` calls, named after matplotlib's Axes API.

    A mark method gets the chartir mark; a group method gets the `ir.Group`.
    Each method raises `Unsupported` here. A target overrides the ones it can
    show; `write` turns every other call into a problem, or, for a group, draws
    its parts instead. A method that raises `Unsupported` must do so before it
    draws anything.
    """

    def line(self, mark: ir.Line) -> Self:
        """Add a line through points.

        Parameters
        ----------
        mark : chartbridge.ir.Line
            The line.
        """
        raise Unsupported(f"{type(self).__name__} cannot show a line")

    def bar(self, mark: ir.Bar) -> Self:
        """Add a series of bars.

        Parameters
        ----------
        mark : chartbridge.ir.Bar
            The bars.
        """
        raise Unsupported(f"{type(self).__name__} cannot show bars")

    def area(self, mark: ir.Area) -> Self:
        """Add a filled area.

        Parameters
        ----------
        mark : chartbridge.ir.Area
            The area.
        """
        raise Unsupported(f"{type(self).__name__} cannot show an area")

    def point(self, mark: ir.Point) -> Self:
        """Add markers at points.

        Parameters
        ----------
        mark : chartbridge.ir.Point
            The markers.
        """
        raise Unsupported(f"{type(self).__name__} cannot show points")

    def errorbar(self, mark: ir.ErrorBar) -> Self:
        """Add error bars.

        Parameters
        ----------
        mark : chartbridge.ir.ErrorBar
            The error bars.
        """
        raise Unsupported(f"{type(self).__name__} cannot show error bars")

    def rule(self, mark: ir.Rule) -> Self:
        """Add a straight line.

        Parameters
        ----------
        mark : chartbridge.ir.Rule
            The line.
        """
        raise Unsupported(f"{type(self).__name__} cannot show a rule")

    def rect(self, mark: ir.Rect) -> Self:
        """Add a rectangle.

        Parameters
        ----------
        mark : chartbridge.ir.Rect
            The rectangle.
        """
        raise Unsupported(f"{type(self).__name__} cannot show a rectangle")

    def text(self, mark: ir.Text) -> Self:
        """Add a text, optionally with an arrow.

        Parameters
        ----------
        mark : chartbridge.ir.Text
            The text.
        """
        raise Unsupported(f"{type(self).__name__} cannot show a text")

    def arc(self, mark: ir.Arc) -> Self:
        """Add a slice of a circle or ring.

        Parameters
        ----------
        mark : chartbridge.ir.Arc
            The slice.
        """
        raise Unsupported(f"{type(self).__name__} cannot show an arc")

    def box(self, mark: ir.Box) -> Self:
        """Add box plots from their numbers.

        Parameters
        ----------
        mark : chartbridge.ir.Box
            The boxes.
        """
        raise Unsupported(f"{type(self).__name__} cannot show box plots")

    def heatmap(self, mark: ir.Heatmap) -> Self:
        """Add cells on a grid, coloured by their values.

        Parameters
        ----------
        mark : chartbridge.ir.Heatmap
            The cells.
        """
        raise Unsupported(f"{type(self).__name__} cannot show a heatmap")

    def stack(self, group: ir.Group) -> Self:
        """Add series stacked on each other.

        Parameters
        ----------
        group : chartbridge.ir.Group
            Kind "stack": bars or areas from the lowest series up; a part may be
            a "with_errors" group.
        """
        raise Unsupported(f"{type(self).__name__} cannot stack series")

    def dodge(self, group: ir.Group) -> Self:
        """Add bar series that stand side by side.

        Parameters
        ----------
        group : chartbridge.ir.Group
            Kind "dodge": a `Bar` per series, all with the shared positions as
            `x`; the client sets them one bar width apart, in their order,
            centred on `x`. A part may be a "with_errors" group.
        """
        raise Unsupported(f"{type(self).__name__} cannot dodge bars")

    def with_errors(self, group: ir.Group) -> Self:
        """Add a mark together with its error bars.

        Parameters
        ----------
        group : chartbridge.ir.Group
            Kind "with_errors": the mark, then its `ErrorBar`.
        """
        raise Unsupported(f"{type(self).__name__} cannot attach error bars")

    def stem(self, group: ir.Group) -> Self:
        """Add a stem plot.

        Parameters
        ----------
        group : chartbridge.ir.Group
            Kind "stem": the `Point` heads if drawn, a `Rule` per stem, then the
            base `Rule` if drawn.
        """
        raise Unsupported(f"{type(self).__name__} cannot show stems as a whole")

    def pie(self, group: ir.Group) -> Self:
        """Add a pie: slices with one centre that follow each other.

        Parameters
        ----------
        group : chartbridge.ir.Group
            Kind "pie": an `Arc` per slice, in drawing order.
        """
        raise Unsupported(f"{type(self).__name__} cannot show a pie as a whole")

    def group(self, group: ir.Group) -> Self:
        """Add a group of a kind that has no method of its own.

        A library's own kinds (e.g. "mylib.waterfall") come here.

        Parameters
        ----------
        group : chartbridge.ir.Group
            The group.
        """
        raise Unsupported(f"{type(self).__name__} cannot show a {group.kind!r} group")

    def set_title(self, title: str) -> Self:
        """Set the chart title.

        Parameters
        ----------
        title : str
            The text.
        """
        raise Unsupported(f"{type(self).__name__} cannot show a title")

    def set_xlabel(self, label: str, xaxis: str = "x") -> Self:
        """Set the label of an x axis.

        Parameters
        ----------
        label : str
            The text.
        xaxis : str
            ID of the x axis, as in `ir.Axis.id`.
        """
        raise Unsupported(f"{type(self).__name__} cannot show an x-axis label")

    def set_ylabel(self, label: str, yaxis: str = "y") -> Self:
        """Set the label of a y axis.

        Parameters
        ----------
        label : str
            The text.
        yaxis : str
            ID of the y axis, as in `ir.Axis.id`.
        """
        raise Unsupported(f"{type(self).__name__} cannot show a y-axis label")

    def set_xlim(
        self, left: Any, right: Any, xaxis: str = "x", auto: bool = False
    ) -> Self:
        """Set the ends of an x axis.

        Parameters
        ----------
        left, right : float or datetime.datetime
            The ends in data units; on a category axis, positions.
        xaxis : str
            ID of the x axis, as in `ir.Axis.id`.
        auto : bool
            If True, the ends followed the data (`ir.Axis.autoscale`); a client
            may then leave the range to its own autoscaling.
        """
        raise Unsupported(f"{type(self).__name__} cannot set x limits")

    def set_ylim(
        self, bottom: Any, top: Any, yaxis: str = "y", auto: bool = False
    ) -> Self:
        """Set the ends of a y axis.

        Parameters
        ----------
        bottom, top : float or datetime.datetime
            The ends in data units; on a category axis, positions.
        yaxis : str
            ID of the y axis, as in `ir.Axis.id`.
        auto : bool
            As in `set_xlim`.
        """
        raise Unsupported(f"{type(self).__name__} cannot set y limits")

    def set_xtimeunit(self, unit: str, xaxis: str = "x") -> Self:
        """Say that the values of an x axis stand for periods, each at its start.

        Parameters
        ----------
        unit : {"year", "quarter", "month", "week", "day"}
            The period.
        xaxis : str
            ID of the x axis, as in `ir.Axis.id`.
        """
        raise Unsupported(f"{type(self).__name__} cannot show x values as periods")

    def set_ytimeunit(self, unit: str, yaxis: str = "y") -> Self:
        """Say that the values of a y axis stand for periods, each at its start.

        Parameters
        ----------
        unit : {"year", "quarter", "month", "week", "day"}
            The period.
        yaxis : str
            ID of the y axis, as in `ir.Axis.id`.
        """
        raise Unsupported(f"{type(self).__name__} cannot show y values as periods")

    def set_xunit(
        self,
        unit: str,
        categories: Sequence[str] = (),
        *,
        orient: str = "bottom",
        xaxis: str = "x",
    ) -> Self:
        """Say what the values of an x axis are, before any mark is written.

        `write` calls it once for every x axis, ahead of all other calls, so that a
        target which turns values into positions knows each axis before the marks.
        The default does nothing: the marks carry their values.

        Parameters
        ----------
        unit : {"number", "date", "category"}
            The kind of value, as in `ir.Axis.unit`.
        categories : sequence of str
            The names of a category axis, in their order; empty for other units.
        orient : {"bottom", "top"}
            The side of the plot the axis is drawn on.
        xaxis : str
            ID of the x axis, as in `ir.Axis.id`.
        """
        return self

    def set_yunit(
        self,
        unit: str,
        categories: Sequence[str] = (),
        *,
        orient: str = "left",
        yaxis: str = "y",
    ) -> Self:
        """Say what the values of a y axis are, before any mark is written.

        `write` calls it once for every y axis, ahead of all other calls, so that a
        target which turns values into positions knows each axis before the marks.
        The default does nothing: the marks carry their values.

        Parameters
        ----------
        unit : {"number", "date", "category"}
            The kind of value, as in `ir.Axis.unit`.
        categories : sequence of str
            The names of a category axis, in their order; empty for other units.
        orient : {"left", "right"}
            The side of the plot the axis is drawn on.
        yaxis : str
            ID of the y axis, as in `ir.Axis.id`.
        """
        return self

    def set_xscale(self, value: str, xaxis: str = "x") -> Self:
        """Set the scale of an x axis.

        Parameters
        ----------
        value : str
            The scale type, as in `ir.Axis.scale`, e.g. "log".
        xaxis : str
            ID of the x axis, as in `ir.Axis.id`.
        """
        raise Unsupported(f"{type(self).__name__} cannot show an x scale {value!r}")

    def set_yscale(self, value: str, yaxis: str = "y") -> Self:
        """Set the scale of a y axis.

        Parameters
        ----------
        value : str
            The scale type, as in `ir.Axis.scale`, e.g. "log".
        yaxis : str
            ID of the y axis, as in `ir.Axis.id`.
        """
        raise Unsupported(f"{type(self).__name__} cannot show a y scale {value!r}")

    def set_xformat(
        self,
        template: str,
        xaxis: str = "x",
        *,
        factor: float = 1.0,
        auto: bool = False,
    ) -> Self:
        """Set how the tick labels of an x axis show the values.

        Parameters
        ----------
        template : str
            Python format string with the value as x, e.g. "{x:,.2f}", "{x:.0%}";
            on a date axis, a strftime format, e.g. "%Y-%m", as `ir.Axis.format`.
        factor : float
            The labels show the value times this factor, as `ir.Axis.format_factor`.
        auto : bool
            If True, the decimals follow the view, as `ir.Axis.format_auto`.
        xaxis : str
            ID of the x axis, as in `ir.Axis.id`.
        """
        raise Unsupported(f"{type(self).__name__} cannot format x tick labels")

    def set_yformat(
        self,
        template: str,
        yaxis: str = "y",
        *,
        factor: float = 1.0,
        auto: bool = False,
    ) -> Self:
        """Set how the tick labels of a y axis show the values.

        Parameters
        ----------
        template : str
            Python format string with the value as x, e.g. "{x:,.2f}", "{x:.0%}";
            on a date axis, a strftime format, e.g. "%Y-%m", as `ir.Axis.format`.
        factor : float
            The labels show the value times this factor, as `ir.Axis.format_factor`.
        auto : bool
            If True, the decimals follow the view, as `ir.Axis.format_auto`.
        yaxis : str
            ID of the y axis, as in `ir.Axis.id`.
        """
        raise Unsupported(f"{type(self).__name__} cannot format y tick labels")

    def set_xticks(
        self, ticks: Sequence[float], labels: Sequence[str], xaxis: str = "x"
    ) -> Self:
        """Set fixed ticks with names on an x axis.

        Parameters
        ----------
        ticks : sequence of float
            Tick positions in data units.
        labels : sequence of str
            The name at each tick.
        xaxis : str
            ID of the x axis, as in `ir.Axis.id`.
        """
        raise Unsupported(f"{type(self).__name__} cannot name x ticks")

    def set_yticks(
        self, ticks: Sequence[float], labels: Sequence[str], yaxis: str = "y"
    ) -> Self:
        """Set fixed ticks with names on a y axis.

        Parameters
        ----------
        ticks : sequence of float
            Tick positions in data units.
        labels : sequence of str
            The name at each tick.
        yaxis : str
            ID of the y axis, as in `ir.Axis.id`.
        """
        raise Unsupported(f"{type(self).__name__} cannot name y ticks")

    def set_xgrid(self, visible: bool, xaxis: str = "x") -> Self:
        """Show or hide grid lines at the major ticks of an x axis.

        Parameters
        ----------
        visible : bool
            If True, grid lines are drawn, as `ir.Axis.grid`.
        xaxis : str
            ID of the x axis, as in `ir.Axis.id`.
        """
        raise Unsupported(f"{type(self).__name__} cannot show x grid lines")

    def set_ygrid(self, visible: bool, yaxis: str = "y") -> Self:
        """Show or hide grid lines at the major ticks of a y axis.

        Parameters
        ----------
        visible : bool
            If True, grid lines are drawn, as `ir.Axis.grid`.
        yaxis : str
            ID of the y axis, as in `ir.Axis.id`.
        """
        raise Unsupported(f"{type(self).__name__} cannot show y grid lines")

    def set_xticklabels_visible(self, visible: bool, xaxis: str = "x") -> Self:
        """Show or hide the tick labels of an x axis.

        Parameters
        ----------
        visible : bool
            If False, the axis shows no tick labels, as `ir.Axis.labels`.
        xaxis : str
            ID of the x axis, as in `ir.Axis.id`.
        """
        raise Unsupported(f"{type(self).__name__} cannot hide x tick labels")

    def set_yticklabels_visible(self, visible: bool, yaxis: str = "y") -> Self:
        """Show or hide the tick labels of a y axis.

        Parameters
        ----------
        visible : bool
            If False, the axis shows no tick labels, as `ir.Axis.labels`.
        yaxis : str
            ID of the y axis, as in `ir.Axis.id`.
        """
        raise Unsupported(f"{type(self).__name__} cannot hide y tick labels")

    def set_xtickstep(self, step: float, xaxis: str = "x") -> Self:
        """Set major ticks at the multiples of a step on an x axis.

        Parameters
        ----------
        step : float
            The step in data units, as `ir.Axis.tick_step`.
        xaxis : str
            ID of the x axis, as in `ir.Axis.id`.
        """
        raise Unsupported(f"{type(self).__name__} cannot set an x tick step")

    def set_ytickstep(self, step: float, yaxis: str = "y") -> Self:
        """Set major ticks at the multiples of a step on a y axis.

        Parameters
        ----------
        step : float
            The step in data units, as `ir.Axis.tick_step`.
        yaxis : str
            ID of the y axis, as in `ir.Axis.id`.
        """
        raise Unsupported(f"{type(self).__name__} cannot set a y tick step")

    def legend(self, legend: ir.Legend) -> Self:
        """Show a legend, after the marks; called once per legend of the chart.

        Parameters
        ----------
        legend : chartbridge.ir.Legend
            Its entries name the marks with the same label; an entry no mark
            carries is shown in the legend only. With a `scale`, a colour bar.
        """
        raise Unsupported(f"{type(self).__name__} cannot show a legend")


class TableTarget:
    """What `chartbridge.write.write_table` calls: one method that takes a whole table.

    A writer of a format (HTML, CSV, Pandoc) walks the node with the helpers of
    `chartbridge.table` and raises `Unsupported` for a table it cannot show.
    """

    def table(self, table: ir.Table) -> Self:
        """Show a table.

        Parameters
        ----------
        table : chartbridge.ir.Table
            The table.
        """
        raise Unsupported(f"{type(self).__name__} cannot show a table")


class TableClient(TableTarget):
    """Base of a client that builds a table for a service, on cell blocks.

    `table` hands the values and texts to `set_data`, each spanning cell to
    `merge`, and each style field to `style`. `style` splits a selection of cell
    blocks into whole data rows, whole data columns, whole head rows and single
    cells (`chartbridge.table.scopes`) and calls `style_rows`, `style_columns`,
    `style_levels` and `style_cells`, once per property. Each raises
    `Unsupported` here; a subclass overrides what its service can do, and raises
    `Unsupported` for a property it cannot set at that scope. Cells that a
    coarse scope refuses go to `style_cells`; what no method takes goes to
    `problem`, which words it. Properties at their default (no background, not
    bold, `align` None) are not dispatched. A selection is never widened.

    Attributes
    ----------
    node : chartbridge.ir.Table or None
        The table last written, whose grid the blocks refer to.
    problems : list of str
        What the client could not show of that table, and of later `style` calls.
    """

    def __init__(self) -> None:
        self.node: ir.Table | None = None
        self.problems: list[str] = []

    @classmethod
    def from_table(cls, table: ir.Table, *, strict: bool = False) -> Self:
        """Return a client with a table written to it, and keep the problems.

        Parameters
        ----------
        table : chartbridge.ir.Table
            The table to write.
        strict : bool
            If True, raise `ValueError` on the first problem.
        """
        from chartbridge.write import write_table

        client = cls()
        client.problems = write_table(table, client, strict=strict)
        return client

    def table(self, table: ir.Table) -> Self:
        """Write a table: its data, its spans and its styles; keep the problems.

        Parameters
        ----------
        table : chartbridge.ir.Table
            The table.
        """
        self.problems = self.write(table)
        return self

    def write(self, table: ir.Table, *, strict: bool = False) -> list[str]:
        """Write a table as `table` does and return the problems.

        Parameters
        ----------
        table : chartbridge.ir.Table
            The table.
        strict : bool
            If True, raise `ValueError` on the first problem.
        """
        from chartbridge import table as tables

        self.node = table
        problems: list[str] = []
        key = f"table {table.key}: " if table.key else ""
        drawn = tables.grid(table)
        try:
            self.set_data(table)
        except Unsupported as error:
            _note(problems, f"{key}{error}", strict, error)
        n_rows, n_cols = drawn.shape
        for r in range(n_rows):
            for c in range(n_cols):
                cell = drawn.cell(r, c)
                spans = cell.rowspan > 1 or cell.colspan > 1
                if drawn.origin(r, c) != (r, c) or not spans:
                    continue
                block = (r, r + cell.rowspan, c, c + cell.colspan)
                try:
                    self.merge(block)
                except Unsupported as error:
                    problem = f"{key}cannot merge {block}: {error}"
                    _note(problems, problem, strict, error)
        for field in tables.STYLE_FIELDS:
            for value, blocks in tables.ranges(table, field).items():
                problems += self._style(blocks, {field: value}, strict)
        return problems

    def style(
        self, blocks: Sequence[Block], *, strict: bool = False, **props: Any
    ) -> Self:
        """Set style properties on a selection of the table last written.

        Parameters
        ----------
        blocks : sequence of tuple of int
            The selection: blocks (row_start, row_stop, col_start, col_stop) on
            the drawn grid (`chartbridge.table.grid`).
        strict : bool
            If True, raise `ValueError` on the first problem.
        **props
            Fields of `ir.CellStyle`, or `format`, and their values.
        """
        self.problems += self._style(blocks, props, strict)
        return self

    def set_data(self, table: ir.Table) -> Self:
        """Set the values and texts of the table, and its structure.

        Parameters
        ----------
        table : chartbridge.ir.Table
            The table.
        """
        raise Unsupported(f"{type(self).__name__} cannot set the data of a table")

    def merge(self, block: Block) -> Self:
        """Make one cell span a block.

        Parameters
        ----------
        block : tuple of int
            (row_start, row_stop, col_start, col_stop) on the drawn grid.
        """
        raise Unsupported(f"{type(self).__name__} cannot merge cells")

    def style_rows(self, rows: tuple[int, ...], labels: bool, **props: Any) -> Self:
        """Style whole data rows.

        Parameters
        ----------
        rows : tuple of int
            Data positions of the rows.
        labels : bool
            If True, the rows' label cells too.
        **props
            One style property and its value.
        """
        raise Unsupported(f"{type(self).__name__} cannot style rows")

    def style_columns(
        self, columns: tuple[int, ...], header: bool, **props: Any
    ) -> Self:
        """Style whole data columns.

        Parameters
        ----------
        columns : tuple of int
            Data positions of the columns.
        header : bool
            If True, the columns' head cells too.
        **props
            One style property and its value.
        """
        raise Unsupported(f"{type(self).__name__} cannot style columns")

    def style_levels(self, levels: tuple[int, ...], **props: Any) -> Self:
        """Style whole head rows, above the data columns.

        Parameters
        ----------
        levels : tuple of int
            The head rows, 0 at the top.
        **props
            One style property and its value.
        """
        raise Unsupported(f"{type(self).__name__} cannot style header levels")

    def style_cells(self, blocks: tuple[Block, ...], **props: Any) -> Self:
        """Style single cells or rectangles.

        To set the property on some blocks only, set it on those and raise
        `Unsupported` with the others as `blocks`.

        Parameters
        ----------
        blocks : tuple of tuple of int
            Exact, disjoint blocks on the drawn grid, in row-major order.
        **props
            One style property and its value.
        """
        raise Unsupported(f"{type(self).__name__} cannot style single cells")

    def _style(
        self, blocks: Sequence[Block], props: Mapping[str, Any], strict: bool
    ) -> list[str]:
        """Dispatch each property to the scopes of a selection; return the problems."""
        from chartbridge import table as tables

        if self.node is None:
            msg = "write a table to the client before styling it"
            raise ValueError(msg)
        problems: list[str] = []
        parts = tables.scopes(self.node, blocks)
        calls = {
            "rows": lambda s, p: self.style_rows(s.index, s.labels, **p),
            "columns": lambda s, p: self.style_columns(s.index, s.header, **p),
            "levels": lambda s, p: self.style_levels(s.index, **p),
        }
        for name, value in props.items():
            prop = {name: value}
            refused: list[Block] = []
            for scope in parts:
                if scope.kind == "partial":
                    error = Unsupported("part of a merged cell")
                    problem = self.problem(scope.blocks, name, value, error)
                    if problem is not None:
                        _note(problems, problem, strict, error)
                    continue
                if scope.kind == "cells":
                    refused += scope.blocks
                    continue
                try:
                    calls[scope.kind](scope, prop)
                except Unsupported:
                    refused += scope.blocks
            if not refused:
                continue
            cells = tables.rects(
                (r, c)
                for r0, r1, c0, c1 in refused
                for r in range(r0, r1)
                for c in range(c0, c1)
            )
            try:
                self.style_cells(cells, **prop)
            except Unsupported as error:
                left = cells if error.blocks is None else error.blocks
                if not left:
                    continue
                problem = self.problem(left, name, value, error)
                if problem is not None:
                    _note(problems, problem, strict, error)
        return problems

    def problem(
        self, blocks: tuple[Block, ...], name: str, value: Any, error: Unsupported
    ) -> str | None:
        """Return the problem of a style property that no scope took.

        Override it to word the problem, or to count what is left out and
        report it in another way: None adds no problem.

        Parameters
        ----------
        blocks : tuple of tuple of int
            The cells left out, as exact, disjoint blocks on the drawn grid.
        name : str
            The property: a field of `ir.CellStyle`, or "format".
        value : object
            Its value.
        error : chartbridge.client.Unsupported
            Why `style_cells` refused it.
        """
        key = (
            f"table {self.node.key}: "
            if self.node is not None and self.node.key
            else ""
        )
        problem = f"{key}cannot set {name}={value!r} on {list(blocks)}: {error}"
        return problem


def _note(problems: list[str], problem: str, strict: bool, error: Exception) -> None:
    if strict:
        raise ValueError(problem) from error
    problems.append(problem)


class ChartClient(Target):
    """Base of a client that builds a chart config and its data, with no server.

    A client keeps the raw config it was made from (`from_config`) and lays the
    parts it builds over it, so settings it has no method for survive. Changes
    from `update_config` apply last. Methods that build return the client, so
    calls chain.

    Attributes
    ----------
    problems : list of str
        What the client could not show of the chart it was made from
        (`from_chart`); `check` reports them.
    """

    def __init__(self) -> None:
        self._raw: dict[str, Any] = {}
        self._raw_data: Any = None
        self._changes: list[tuple[Change, bool]] = []
        self.problems: list[str] = []

    @classmethod
    def from_chart(cls, chart: ir.Chart, *, strict: bool = False) -> Self:
        """Return a client with a chart written to it, and keep the problems.

        Parameters
        ----------
        chart : chartbridge.ir.Chart
            The chart to write.
        strict : bool
            If True, raise `ValueError` on the first problem.
        """
        from chartbridge.write import write

        client = cls()
        client.problems = write(chart, client, strict=strict)
        return client

    @classmethod
    def from_config(cls, config: Mapping[str, Any], data: Any = None) -> Self:
        """Return a client of an existing chart.

        Parameters
        ----------
        config : dict
            The chart config, as the client's service reads it.
        data : object, optional
            The data, as `to_data` gives it.
        """
        client = cls()
        client._raw = copy.deepcopy(dict(config))
        client._raw_data = copy.deepcopy(data)
        client._load(client._raw, client._raw_data)
        return client

    def to_config(self) -> dict[str, Any]:
        """Return the config: the raw config, the built parts, then the changes."""
        config = merge(self._raw, self._config())
        for change, overwrite in self._changes:
            config = _apply(config, change, overwrite)
        return config

    def to_data(self) -> Any:
        """Return the data that goes with the config, or None if the config holds it."""
        return self._data()

    def update_config(self, change: Change, *, overwrite: bool = False) -> Self:
        """Change the config directly; the change applies when the config is made.

        Parameters
        ----------
        change : dict or callable
            Settings by path, merged as `merge` does; or a function that gets a
            copy of the config and returns the changed one (or changes the copy).
        overwrite : bool
            If True, a dict replaces each top-level entry it names instead of
            merging into it.
        """
        if not isinstance(change, Mapping) and not callable(change):
            msg = f"a change is a dict or a function, not a {type(change).__name__}"
            raise TypeError(msg)
        self._changes.append((change, overwrite))
        return self

    def check(self) -> list[str]:
        """Return the problems: what could not be shown, and what the client refuses."""
        problems = [*self.problems, *self._check()]
        return problems

    def copy(self) -> Self:
        """Return a deep copy, e.g. to make a variant of a chart."""
        return copy.deepcopy(self)

    def show(self) -> None:
        """Show the chart; a subclass shows it in its own way."""
        msg = f"{type(self).__name__} has no show"
        raise NotImplementedError(msg)

    # hooks for subclasses -----------------------------------------------------------

    def _load(self, config: dict[str, Any], data: Any) -> None:
        """Read builder state from a loaded config; the default keeps it raw only."""

    def _config(self) -> dict[str, Any]:
        """Return the parts of the config the builder made."""
        return {}

    def _data(self) -> Any:
        """Return the data; the default is the data the client was made from."""
        return copy.deepcopy(self._raw_data)

    def _check(self) -> list[str]:
        """Return the client's own problems with the config and the data."""
        return []


class RestChartClient(ChartClient):
    """Base of a client of a chart service, with REST verbs.

    A subclass implements `_send`, the one call to its service. Local edits never
    touch the service; only `get`, `create`, `update`, `publish`, `delete`,
    `duplicate` and the exports do.
    """

    #: Actions `_send` receives.
    ACTIONS: ClassVar[tuple[str, ...]] = (
        "get",
        "create",
        "update",
        "publish",
        "delete",
        "duplicate",
        "export",
    )

    def __init__(self) -> None:
        super().__init__()
        self.chart_id: str | None = None

    @classmethod
    def get(cls, chart_id: str) -> Self:
        """Return the client of a chart on the service.

        Parameters
        ----------
        chart_id : str
            The chart's ID on the service.
        """
        config, data = cls._send("get", chart_id)
        client = cls.from_config(config, data)
        client.chart_id = chart_id
        return client

    def create(self, *, strict: bool = True) -> Self:
        """Create the chart on the service and keep its new ID.

        Parameters
        ----------
        strict : bool
            If True, raise `ValueError` when `check` finds problems.
        """
        self._before_sending(strict)
        self.chart_id = self._send("create", None, self.to_config(), self.to_data())
        return self

    def update(self, *, strict: bool = True) -> Self:
        """Send the whole config and data to the chart on the service.

        Parameters
        ----------
        strict : bool
            If True, raise `ValueError` when `check` finds problems.
        """
        self._before_sending(strict)
        self._send("update", self._id(), self.to_config(), self.to_data())
        return self

    def publish(self) -> Self:
        """Publish the chart on the service."""
        self._send("publish", self._id())
        return self

    def delete(self) -> None:
        """Delete the chart on the service and forget its ID."""
        self._send("delete", self._id())
        self.chart_id = None

    def duplicate(self) -> Self:
        """Copy the chart on the service and return the client of the copy."""
        new_id = self._send("duplicate", self._id())
        return type(self).get(new_id)

    def export_png(self) -> bytes:
        """Return the service's PNG image of the chart."""
        return self._send("export", self._id(), format="png")

    def export_svg(self) -> bytes:
        """Return the service's SVG image of the chart."""
        return self._send("export", self._id(), format="svg")

    def export_pdf(self) -> bytes:
        """Return the service's PDF of the chart."""
        return self._send("export", self._id(), format="pdf")

    @classmethod
    def _send(
        cls,
        action: str,
        chart_id: str | None,
        config: dict[str, Any] | None = None,
        data: Any = None,
        **options: Any,
    ) -> Any:
        """Call the service; a subclass implements it with its raw client.

        Returns, by action: "get" (config, data); "create" and "duplicate" the
        new chart ID; "export" bytes; the others anything.
        """
        msg = f"{cls.__name__} has no transport: implement _send"
        raise NotImplementedError(msg)

    def _id(self) -> str:
        if self.chart_id is None:
            msg = "the chart has no ID on the service: create() or get() first"
            raise ValueError(msg)
        return self.chart_id

    def _before_sending(self, strict: bool) -> None:
        problems = self.check()
        if strict and problems:
            msg = "the chart has problems: " + "; ".join(problems)
            raise ValueError(msg)


def merge(base: Mapping[str, Any], change: Mapping[str, Any]) -> dict[str, Any]:
    """Return `base` with `change` merged in; neither is changed.

    A dict merges key by key, and None removes a setting. In a list whose entries
    are dicts with a "key", an entry changes the one with its key or is added.
    Any other value replaces the one in `base`.

    Parameters
    ----------
    base : dict
        The config.
    change : dict
        The settings to merge in.
    """
    result = copy.deepcopy(dict(base))
    for name, value in change.items():
        if value is None:
            result.pop(name, None)
        elif isinstance(value, Mapping):
            before = result.get(name)
            result[name] = merge(before if isinstance(before, Mapping) else {}, value)
        elif _keyed(value) and _keyed(result.get(name)):
            entries = {entry["key"]: entry for entry in result[name]}
            for entry in value:
                entries[entry["key"]] = merge(entries.get(entry["key"], {}), entry)
            result[name] = list(entries.values())
        else:
            result[name] = copy.deepcopy(value)
    return result


def _keyed(value: Any) -> bool:
    return (
        isinstance(value, list)
        and bool(value)
        and all(isinstance(v, Mapping) and "key" in v for v in value)
    )


def _apply(config: dict[str, Any], change: Change, overwrite: bool) -> dict[str, Any]:
    if isinstance(change, Mapping):
        if not overwrite:
            return merge(config, change)
        result = copy.deepcopy(config)
        for name, value in change.items():
            if value is None:
                result.pop(name, None)
            else:
                result[name] = copy.deepcopy(value)
        return result
    given = copy.deepcopy(config)
    returned = change(given)
    return given if returned is None else returned
