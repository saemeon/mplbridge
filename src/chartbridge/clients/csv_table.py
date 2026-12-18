"""Tables as CSV: the drawn grid, with data values or the texts as drawn."""

from __future__ import annotations

import csv
import datetime
import io
from typing import TYPE_CHECKING, Any

from chartbridge import ir
from chartbridge.client import TableTarget
from chartbridge.table import grid

if TYPE_CHECKING:
    from typing_extensions import Self

__all__ = ["CsvWriter", "to_csv"]


def to_csv(table: ir.Table, *, values: bool = True) -> str:
    """Return a table as CSV text, one line per drawn row.

    A head cell that spans columns repeats its text in each, so every column
    carries its whole header; elsewhere a spanning cell writes its text once, in
    its first position. Styles and notes are left out.

    Parameters
    ----------
    table : chartbridge.ir.Table
        The table.
    values : bool
        If True, data cells give their values with all digits (empty if
        missing), dates as ISO dates; label, head and title cells give their
        texts. If False, every cell gives its text as drawn.
    """
    drawn = grid(table)
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    n_rows, n_cols = drawn.shape
    for r in range(n_rows):
        line = []
        for c in range(n_cols):
            cell = drawn.cell(r, c)
            first = drawn.origin(r, c) == (r, c)
            if not first and drawn.rows[r].region != "header":
                line.append("")
            elif (
                values
                and drawn.rows[r].region == "body"
                and drawn.cols[c].region == "body"
            ):
                line.append(_plain(cell.value))
            else:
                line.append(cell.text)
        writer.writerow(line)
    return out.getvalue()


class CsvWriter(TableTarget):
    """A target that collects tables as CSV texts, for `write_table`.

    Parameters
    ----------
    values : bool
        As in `to_csv`.
    """

    def __init__(self, *, values: bool = True) -> None:
        self.values = values
        self.texts: list[str] = []

    def table(self, table: ir.Table) -> Self:
        """Add a table.

        Parameters
        ----------
        table : chartbridge.ir.Table
            The table.
        """
        self.texts.append(to_csv(table, values=self.values))
        return self


def _plain(value: Any) -> str:
    """Return a value as CSV text: all digits, dates in ISO form, empty if None."""
    if value is None:
        return ""
    if isinstance(value, datetime.datetime):
        if value.time() == datetime.time(0):
            return value.date().isoformat()
        return value.isoformat()
    if isinstance(value, float):
        return repr(value)
    return str(value)
