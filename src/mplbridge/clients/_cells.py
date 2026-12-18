"""A base for table writers that keep a style per position of the drawn grid."""

from __future__ import annotations

import dataclasses
from typing import TYPE_CHECKING, Any, ClassVar

from mplbridge import ir
from mplbridge.client import TableClient, Unsupported
from mplbridge.table import Grid, grid

if TYPE_CHECKING:
    from typing_extensions import Self

    from mplbridge.table import Block

_FIELDS = {f.name for f in dataclasses.fields(ir.CellStyle)}


class CellWriter(TableClient):
    """Base of a table writer that takes spans and styles on single cells.

    `set_data` keeps the table and its grid; `merge` keeps each span if the
    format has spans; `style_cells` keeps each property the format shows, per
    position. A subclass renders the table from `drawn`, `spans` and `style_at`.
    What the format cannot show goes to the problems.

    Attributes
    ----------
    drawn : mplbridge.table.Grid or None
        The drawn grid of the table last written.
    spans : dict
        (rowspan, colspan) by the grid position of a spanning cell's corner.
    styles : dict
        The properties set on each grid position, by name.
    """

    #: The name of the format, for problems.
    FORMAT: ClassVar[str] = "this format"
    #: The fields of `ir.CellStyle`, and "format", that the format shows.
    FIELDS: ClassVar[frozenset[str]] = frozenset()
    #: If True, the format shows cells that span rows or columns.
    SPANS: ClassVar[bool] = True

    def __init__(self) -> None:
        super().__init__()
        self.drawn: Grid | None = None
        self.spans: dict[tuple[int, int], tuple[int, int]] = {}
        self.styles: dict[tuple[int, int], dict[str, Any]] = {}
        self._notes: list[str] = []
        self._strict = False

    def write(self, table: ir.Table, *, strict: bool = False) -> list[str]:
        """Write a table and return the problems, those of its structure first.

        Parameters
        ----------
        table : mplbridge.ir.Table
            The table.
        strict : bool
            If True, raise `ValueError` on the first problem.
        """
        self._notes, self._strict = [], strict
        problems = super().write(table, strict=strict)
        found = [*self._notes, *problems]
        return found

    def set_data(self, table: ir.Table) -> Self:
        """Keep the table and its drawn grid; clear the spans and styles.

        Parameters
        ----------
        table : mplbridge.ir.Table
            The table.
        """
        self.drawn = grid(table)
        self.spans, self.styles = {}, {}
        self.check_structure(table)
        return self

    def merge(self, block: Block) -> Self:
        """Keep a span, if the format has spans.

        Parameters
        ----------
        block : tuple of int
            (row_start, row_stop, col_start, col_stop) on the drawn grid.
        """
        if not self.SPANS:
            raise Unsupported(f"{self.FORMAT} has no merged cells")
        r0, r1, c0, c1 = block
        self.spans[r0, c0] = (r1 - r0, c1 - c0)
        return self

    def style_cells(self, blocks: tuple[Block, ...], **props: Any) -> Self:
        """Keep a property on each position of some blocks, if the format shows it.

        Parameters
        ----------
        blocks : tuple of tuple of int
            Exact, disjoint blocks on the drawn grid.
        **props
            One style property and its value.
        """
        ((name, value),) = props.items()
        if name not in self.FIELDS:
            raise Unsupported(f"{self.FORMAT} cannot show {name}")
        left, reasons = [], []
        for block in blocks:
            reason = self.refuse(name, value, block)
            if reason is not None:
                left.append(block)
                reasons.append(reason)
                continue
            r0, r1, c0, c1 = block
            for r in range(r0, r1):
                for c in range(c0, c1):
                    self.styles.setdefault((r, c), {})[name] = value
        if left:
            raise Unsupported("; ".join(dict.fromkeys(reasons)), blocks=tuple(left))
        return self

    def refuse(self, name: str, value: Any, block: Block) -> str | None:
        """Return why the format cannot show a property on a block, or None.

        Parameters
        ----------
        name : str
            The property.
        value : object
            Its value.
        block : tuple of int
            The block.
        """
        return None

    def check_structure(self, table: ir.Table) -> None:
        """Note what the format cannot show of a table's structure, with `note`.

        Parameters
        ----------
        table : mplbridge.ir.Table
            The table.
        """

    def note(self, problem: str) -> None:
        """Add a problem of the table's structure; raise it if strict.

        Parameters
        ----------
        problem : str
            The problem.
        """
        if self.node is not None and self.node.key:
            problem = f"table {self.node.key}: {problem}"
        if self._strict:
            raise ValueError(problem)
        self._notes.append(problem)

    def style_at(self, row: int, col: int) -> ir.CellStyle:
        """Return the style set on a grid position.

        Parameters
        ----------
        row, col : int
            The position.
        """
        props = self.styles.get((row, col), {})
        style = ir.CellStyle(**{k: v for k, v in props.items() if k in _FIELDS})
        return style

    def format_at(self, row: int, col: int) -> str | None:
        """Return the format string set on a grid position.

        Parameters
        ----------
        row, col : int
            The position.
        """
        return self.styles.get((row, col), {}).get("format")

    def span_at(self, row: int, col: int) -> tuple[int, int] | None:
        """Return what a position holds: (rowspan, colspan) of its cell, or None.

        None means the position is covered by a span that starts elsewhere.

        Parameters
        ----------
        row, col : int
            The position.
        """
        if self.drawn is None:
            msg = "write a table to the writer first"
            raise ValueError(msg)
        if (row, col) in self.spans:
            return self.spans[row, col]
        for (r0, c0), (rs, cs) in self.spans.items():
            if r0 <= row < r0 + rs and c0 <= col < c0 + cs:
                return None
        return (1, 1)

    def _grid(self) -> Grid:
        if self.drawn is None or self.node is None:
            msg = "write a table to the writer first"
            raise ValueError(msg)
        return self.drawn


def first_text(drawn: Grid, row: int, col: int) -> bool:
    """Return True if a position holds the text of its cell: its top-left corner.

    Parameters
    ----------
    drawn : mplbridge.table.Grid
        The grid.
    row, col : int
        The position.
    """
    return drawn.origin(row, col) == (row, col)
