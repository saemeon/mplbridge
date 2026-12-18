"""Helpers over the table node: the drawn grid, cell blocks and style scopes."""

from __future__ import annotations

import dataclasses
import itertools
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from mplbridge import ir

__all__ = [
    "STYLE_FIELDS",
    "Block",
    "Grid",
    "Scope",
    "Track",
    "grid",
    "layers",
    "ranges",
    "rects",
    "scopes",
    "uniform",
]

#: Cells on the drawn grid: (row_start, row_stop, col_start, col_stop), 0-based and
#: half-open as Python slices.
Block = tuple[int, int, int, int]

#: The region of a drawn row ("header", "title", "empty", "body", "foot") or
#: column ("label", "empty", "body").
Region = Literal["header", "title", "empty", "body", "foot", "label"]

#: What a `Scope` covers.
ScopeKind = Literal["rows", "columns", "levels", "cells", "partial"]

#: The fields `ranges`, `uniform` and the style scopes know: those of `ir.CellStyle`,
#: and `format` of `ir.Cell`.
STYLE_FIELDS = (*(f.name for f in dataclasses.fields(ir.CellStyle)), "format")


@dataclass(frozen=True)
class Track:
    """One drawn row or column of a table.

    Parameters
    ----------
    region : str
        Rows: "header", "title", "empty", "body" or "foot". Columns: "label",
        "empty" or "body".
    pos : int
        "body": the data position. "header", "label" and "foot": the order from
        the top or left. "title" and "empty": the data position the track stands
        before (the number of data rows or columns after the last one).
    """

    region: Region
    pos: int


class Grid:
    """The drawn grid of a table, with spans expanded; made by `grid`.

    Attributes
    ----------
    rows, cols : tuple of Track
        One per drawn row, from the top, and per drawn column, from the left.
    """

    def __init__(
        self,
        rows: tuple[Track, ...],
        cols: tuple[Track, ...],
        origins: dict[tuple[int, int], tuple[int, int]],
        cells: dict[tuple[int, int], ir.Cell],
        lines: tuple[ir.Row, ...],
    ) -> None:
        self.rows, self.cols = rows, cols
        self._origins, self._cells, self._lines = origins, cells, lines

    @property
    def shape(self) -> tuple[int, int]:
        """Number of drawn rows and columns."""
        return len(self.rows), len(self.cols)

    def origin(self, row: int, col: int) -> tuple[int, int]:
        """Return the position of the top-left corner of the cell drawn at a position.

        Parameters
        ----------
        row, col : int
            The position on the grid.
        """
        return self._origins[row, col]

    def cell(self, row: int, col: int) -> ir.Cell:
        """Return the cell drawn at a position; a spanning cell is at each of them.

        Parameters
        ----------
        row, col : int
            The position on the grid.
        """
        return self._cells[self._origins[row, col]]

    def row(self, row: int) -> ir.Row:
        """Return the table row of a drawn row.

        Parameters
        ----------
        row : int
            The drawn row.
        """
        return self._lines[row]

    def where(self, axis: Literal["rows", "cols"], *regions: str) -> list[int]:
        """Return the drawn rows or columns of some regions, in order.

        Parameters
        ----------
        axis : {"rows", "cols"}
            Rows or columns.
        *regions : str
            The regions, e.g. "body".
        """
        tracks = self.rows if axis == "rows" else self.cols
        found = [i for i, track in enumerate(tracks) if track.region in regions]
        return found


def grid(table: ir.Table) -> Grid:
    """Return the drawn grid of a table, and check that it is a rectangle.

    Rows, from the top: the head rows, then for each body its title rows and its
    rows, then the foot rows. Columns: the column specs in order. A cell takes
    the first free position of its row; a position a cell above spans down into
    is not free. A span does not cross from one part (head, a body's title rows,
    a body's rows, foot) into the next.

    Parameters
    ----------
    table : mplbridge.ir.Table
        The table.

    Raises
    ------
    ValueError
        If a row does not fill every column, or a span leaves the grid or its part.
    """
    n_cols = len(table.colspecs)
    if not 0 <= table.row_head_columns <= n_cols:
        msg = f"row_head_columns {table.row_head_columns} of {n_cols} columns"
        raise ValueError(msg)
    parts: list[tuple[str, tuple[ir.Row, ...]]] = [("header", table.head)]
    for body in table.bodies:
        parts += [("title", body.head), ("body", body.rows)]
    parts.append(("foot", table.foot))
    origins: dict[tuple[int, int], tuple[int, int]] = {}
    cells: dict[tuple[int, int], ir.Cell] = {}
    rows: list[Track] = []
    lines: list[ir.Row] = []
    counts = {"header": 0, "foot": 0, "data": 0}
    r = 0
    for part, part_rows in parts:
        stop = r + len(part_rows)
        for line in part_rows:
            c = 0
            for cell in line.cells:
                while (r, c) in origins:
                    c += 1
                if c + cell.colspan > n_cols or r + cell.rowspan > stop:
                    msg = (
                        f"the cell {cell.text!r} at row {r}, column {c} leaves its part"
                    )
                    raise ValueError(msg)
                for dr in range(cell.rowspan):
                    for dc in range(cell.colspan):
                        if (r + dr, c + dc) in origins:
                            msg = f"cells overlap at row {r + dr}, column {c + dc}"
                            raise ValueError(msg)
                        origins[r + dr, c + dc] = (r, c)
                cells[r, c] = cell
                c += cell.colspan
            filled = sum((r, col) in origins for col in range(n_cols))
            if filled != n_cols:
                msg = f"row {r} fills {filled} of {n_cols} columns"
                raise ValueError(msg)
            if part in ("header", "foot"):
                rows.append(Track(part, counts[part]))
                counts[part] += 1
            elif part == "title" or line.spacer:
                rows.append(
                    Track("title" if part == "title" else "empty", counts["data"])
                )
            else:
                rows.append(Track("body", counts["data"]))
                counts["data"] += 1
            lines.append(line)
            r += 1
    cols: list[Track] = []
    data = 0
    for c, spec in enumerate(table.colspecs):
        if c < table.row_head_columns:
            cols.append(Track("label", c))
        elif spec.spacer:
            cols.append(Track("empty", data))
        else:
            cols.append(Track("body", data))
            data += 1
    found = Grid(tuple(rows), tuple(cols), origins, cells, tuple(lines))
    return found


def rects(positions: Iterable[tuple[int, int]]) -> tuple[Block, ...]:
    """Return positions as exact, disjoint blocks in row-major order.

    Each run of positions in a row is a block; a run with the same columns in the
    next row extends it. The blocks need not be the fewest.

    Parameters
    ----------
    positions : iterable of (int, int)
        Grid positions (row, column).
    """
    by_row: dict[int, list[int]] = {}
    for r, c in set(positions):
        by_row.setdefault(r, []).append(c)
    open_runs: dict[tuple[int, int], int] = {}  # (col_start, col_stop) -> row_start
    found: list[Block] = []
    last = -2  # no row yet
    for r in sorted(by_row):
        cols = sorted(by_row[r])
        runs = []
        start = cols[0]
        for prev, col in itertools.pairwise(cols):
            if col != prev + 1:
                runs.append((start, prev + 1))
                start = col
        runs.append((start, cols[-1] + 1))
        joined = r - 1 == last
        still = {run: open_runs[run] for run in runs if joined and run in open_runs}
        ended = [(s, last + 1, a, b) for (a, b), s in open_runs.items()]
        found += [block for block in ended if (block[2], block[3]) not in still]
        open_runs = {run: still.get(run, r) for run in runs}
        last = r
    found += [(s, last + 1, a, b) for (a, b), s in open_runs.items()]
    ordered = tuple(sorted(found, key=lambda block: (block[0], block[2])))
    return ordered


def _value(cell: ir.Cell, field: str) -> Any:
    if field == "format":
        return cell.format
    if field not in STYLE_FIELDS:
        msg = f"unknown field {field!r}: use one of {', '.join(STYLE_FIELDS)}"
        raise ValueError(msg)
    return getattr(cell.style, field)


_DEFAULTS = {f.name: f.default for f in dataclasses.fields(ir.CellStyle)} | {
    "format": None
}


def ranges(table: ir.Table, field: str) -> dict[Any, tuple[Block, ...]]:
    """Return, for each value of a style field other than its default, its blocks.

    A cell that spans several positions gives its value at each of them.

    Parameters
    ----------
    table : mplbridge.ir.Table
        The table.
    field : str
        A field of `ir.CellStyle`, or "format".
    """
    drawn = grid(table)
    by_value: dict[Any, list[tuple[int, int]]] = {}
    n_rows, n_cols = drawn.shape
    for r in range(n_rows):
        for c in range(n_cols):
            value = _value(drawn.cell(r, c), field)
            if value != _DEFAULTS[field]:
                by_value.setdefault(value, []).append((r, c))
    found = {value: rects(positions) for value, positions in by_value.items()}
    return found


def uniform(
    table: ir.Table, field: str, by: Literal["row", "column", "level"]
) -> dict[int, Any]:
    """Return the value of a style field where it is the same across a row or column.

    "row" compares the data cells of each data row, "column" those of each data
    column, "level" the head cells above the data columns in each head row.
    Label, spacer and title tracks do not count.

    Parameters
    ----------
    table : mplbridge.ir.Table
        The table.
    field : str
        A field of `ir.CellStyle`, or "format".
    by : {"row", "column", "level"}
        What to compare across.

    Returns
    -------
    dict
        The value by data position ("row", "column") or head row ("level"); a
        position whose cells differ is left out.
    """
    drawn = grid(table)
    body_rows, body_cols = drawn.where("rows", "body"), drawn.where("cols", "body")
    if by == "row":
        lines = [(drawn.rows[r].pos, [(r, c) for c in body_cols]) for r in body_rows]
    elif by == "column":
        lines = [(drawn.cols[c].pos, [(r, c) for r in body_rows]) for c in body_cols]
    elif by == "level":
        head = drawn.where("rows", "header")
        lines = [(drawn.rows[r].pos, [(r, c) for c in body_cols]) for r in head]
    else:
        msg = f"by {by!r}: use 'row', 'column' or 'level'"
        raise ValueError(msg)
    found = {}
    for pos, positions in lines:
        values = {_value(drawn.cell(r, c), field) for r, c in positions}
        if len(values) == 1:
            found[pos] = values.pop()
    return found


@dataclass(frozen=True)
class Scope:
    """Cells of a selection that one style call can take.

    Parameters
    ----------
    kind : {"rows", "columns", "levels", "cells", "partial"}
        Whole data rows, whole data columns, whole head rows, single cells, or
        positions of merged cells that the selection holds only in part.
    index : tuple of int
        Data positions of the rows or columns, head rows of the levels; empty for
        "cells" and "partial".
    labels : bool
        "rows": the rows' label cells are in the selection too.
    header : bool
        "columns": the columns' head cells are in the selection too.
    blocks : tuple of Block
        The grid positions the scope covers, as exact blocks.
    """

    kind: ScopeKind
    index: tuple[int, ...]
    labels: bool
    header: bool
    blocks: tuple[Block, ...]


def scopes(table: ir.Table, blocks: Sequence[Block]) -> tuple[Scope, ...]:
    """Return a selection split into whole rows, whole columns, whole levels and cells.

    A merged cell is styled whole or not at all: if the selection holds only
    part of it, those positions form the scope "partial", which no style method
    takes. Of the rest, a selection covers a data row if it holds every data
    cell of the row; label and spacer columns do not count. It covers a data
    column if it holds every data cell of the column; title and spacer rows do
    not count, so blocks split by them still cover the column, and selected
    title cells stay for the scope "cells". Rows come first, then columns on the
    cells left, then head rows, then single cells. Positions on spacer rows and
    columns hold nothing to style and are dropped. Every other selected position
    is in exactly one scope, and no scope covers a position outside the
    selection.

    Parameters
    ----------
    table : mplbridge.ir.Table
        The table.
    blocks : sequence of Block
        The selection.
    """
    drawn = grid(table)
    selected, partial = _selected(drawn, blocks)
    found = _split(drawn, selected - partial, partial, set())
    return found


def layers(
    table: ir.Table, selections: Mapping[Any, Sequence[Block]]
) -> tuple[tuple[Any, Scope], ...]:
    """Return the scopes of several values of one property, in painter's order.

    For a client whose later style overwrites an earlier one on the same cell
    (`TableClient.layered`). Each value's selection is split as `scopes` does,
    with one change: a data column counts as whole if each of its data cells is
    in the selection or in a whole data row of any value, since those rows are
    painted later. So a column of one colour crossed by a row of another comes
    as the whole column, then the row. The order is: the columns of all
    values, then the rows, then the head rows, then single cells, then the
    "partial" scopes. A column's blocks hold the crossed cells too; every other
    scope holds only cells of its own value.

    Parameters
    ----------
    table : mplbridge.ir.Table
        The table.
    selections : mapping
        The selection of each value, as `ranges` gives them: disjoint across
        values.
    """
    drawn = grid(table)
    split = {value: _selected(drawn, blocks) for value, blocks in selections.items()}
    first = {
        value: _split(drawn, selected - partial, partial, set())
        for value, (selected, partial) in split.items()
    }
    painted = {
        pos
        for found in first.values()
        for scope in found
        if scope.kind == "rows"
        for pos in _positions(scope.blocks)
    }
    order: list[ScopeKind] = ["columns", "rows", "levels", "cells", "partial"]
    every: list[tuple[Any, Scope]] = []
    for value, (selected, partial) in split.items():
        found = _split(drawn, selected - partial, partial, painted)
        every += [(value, scope) for scope in found]
    ordered = tuple(sorted(every, key=lambda item: order.index(item[1].kind)))
    return ordered


def _selected(
    drawn: Grid, blocks: Sequence[Block]
) -> tuple[set[tuple[int, int]], set[tuple[int, int]]]:
    """Return the selected positions off spacers, and those of them that are partial."""
    n_rows, n_cols = drawn.shape
    selected: set[tuple[int, int]] = set()
    for r0, r1, c0, c1 in blocks:
        if not (0 <= r0 <= r1 <= n_rows and 0 <= c0 <= c1 <= n_cols):
            msg = f"block {(r0, r1, c0, c1)} is outside the grid {n_rows} x {n_cols}"
            raise ValueError(msg)
        selected |= {(r, c) for r in range(r0, r1) for c in range(c0, c1)}
    empty_rows, empty_cols = drawn.where("rows", "empty"), drawn.where("cols", "empty")
    selected = {
        (r, c) for r, c in selected if r not in empty_rows and c not in empty_cols
    }
    spacers = {(r, c) for r in empty_rows for c in range(n_cols)}
    spacers |= {(r, c) for r in range(n_rows) for c in empty_cols}
    partial = {
        pos for pos in selected if not _extent(drawn, *pos) - spacers <= selected
    }
    return selected, partial


def _split(
    drawn: Grid,
    left: set[tuple[int, int]],
    partial: set[tuple[int, int]],
    painted: set[tuple[int, int]],
) -> tuple[Scope, ...]:
    """Split selected positions into scopes; `painted` cells count for columns."""
    left = set(left)
    body_rows, body_cols = drawn.where("rows", "body"), drawn.where("cols", "body")
    labels, head = drawn.where("cols", "label"), drawn.where("rows", "header")
    found: list[Scope] = []

    def take(kind: ScopeKind, groups: dict[bool, list[tuple[int, set]]]) -> None:
        for flag in (False, True):
            if groups[flag]:
                index = tuple(pos for pos, _ in groups[flag])
                cells = set().union(*(positions for _, positions in groups[flag]))
                with_labels = flag and kind == "rows"
                with_header = flag and kind == "columns"
                found.append(Scope(kind, index, with_labels, with_header, rects(cells)))

    rows: dict[bool, list[tuple[int, set]]] = {False: [], True: []}
    for r in body_rows:
        if body_cols and all((r, c) in left for c in body_cols):
            with_labels = bool(labels) and all((r, c) in left for c in labels)
            cells = {(r, c) for c in (*body_cols, *(labels if with_labels else ()))}
            left -= cells
            rows[with_labels].append((drawn.rows[r].pos, cells))
    take("rows", rows)
    columns: dict[bool, list[tuple[int, set]]] = {False: [], True: []}
    for c in body_cols:
        column = [(r, c) for r in body_rows]
        whole = all(pos in left or pos in painted for pos in column)
        if body_rows and whole and any(pos in left for pos in column):
            with_head = bool(head) and all((r, c) in left for r in head)
            cells = {*column, *((r, c) for r in (head if with_head else ()))}
            left -= cells
            columns[with_head].append((drawn.cols[c].pos, cells))
    take("columns", columns)
    levels: dict[bool, list[tuple[int, set]]] = {False: [], True: []}
    for r in head:
        if body_cols and all((r, c) in left for c in body_cols):
            cells = {(r, c) for c in body_cols}
            left -= cells
            levels[False].append((drawn.rows[r].pos, cells))
    take("levels", levels)
    if left:
        found.append(Scope("cells", (), False, False, rects(left)))
    if partial:
        found.append(Scope("partial", (), False, False, rects(partial)))
    return tuple(found)


def _positions(blocks: Iterable[Block]) -> list[tuple[int, int]]:
    return [
        (r, c)
        for r0, r1, c0, c1 in blocks
        for r in range(r0, r1)
        for c in range(c0, c1)
    ]


def _extent(drawn: Grid, row: int, col: int) -> set[tuple[int, int]]:
    """Return the positions of the cell drawn at a position, spans included."""
    r0, c0 = drawn.origin(row, col)
    cell = drawn.cell(row, col)
    rows = range(r0, r0 + cell.rowspan)
    found = {(r, c) for r in rows for c in range(c0, c0 + cell.colspan)}
    return found
