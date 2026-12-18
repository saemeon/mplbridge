"""Tables as Pandoc's JSON AST, which Pandoc turns into Word, LaTeX, Markdown and more.

The JSON follows pandoc-types 1.23 (`pandoc -f json`). Bold and italic cells
become `Strong` and `Emph`; other styles go to the cell's `style` attribute,
which Pandoc's HTML writer keeps and most other writers drop.
"""

from __future__ import annotations

import dataclasses
import re
from typing import TYPE_CHECKING, Any

from chartbridge import ir
from chartbridge.client import TableTarget
from chartbridge.clients.html_table import css
from chartbridge.table import grid

if TYPE_CHECKING:
    from typing_extensions import Self

__all__ = ["API_VERSION", "PandocWriter", "to_pandoc", "to_pandoc_document"]

#: The pandoc-types version of the JSON form.
API_VERSION = (1, 23, 1)

_ALIGN = {None: "AlignDefault", "left": "AlignLeft", "center": "AlignCenter"}
_ALIGN["right"] = "AlignRight"


def to_pandoc(table: ir.Table) -> list[dict[str, Any]]:
    """Return a table as Pandoc blocks: the `Table`, then a paragraph per note.

    Parameters
    ----------
    table : chartbridge.ir.Table
        The table.
    """
    drawn = grid(table)
    colspecs = [
        [
            {"t": _ALIGN[spec.align]},
            {"t": "ColWidthDefault"}
            if spec.width is None
            else {"t": "ColWidth", "c": spec.width},
        ]
        for spec in table.colspecs
    ]
    r = 0

    def rows(part_rows: tuple[ir.Row, ...]) -> list[Any]:
        nonlocal r
        found = []
        for row in part_rows:
            found.append(_row(drawn, r, row))
            r += 1
        return found

    head = [_attr(), rows(table.head)]
    bodies = []
    for body in table.bodies:
        titles = rows(body.head)
        bodies.append([_attr(), table.row_head_columns, titles, rows(body.rows)])
    foot = [_attr(), rows(table.foot)]
    caption = [None, [_plain(table.caption)] if table.caption else []]
    blocks = [{"t": "Table", "c": [_attr(), caption, colspecs, head, bodies, foot]}]
    for note in table.notes:
        mark = {"t": "Superscript", "c": [{"t": "Str", "c": note.mark}]}
        blocks.append({"t": "Para", "c": [mark, {"t": "Space"}, *_runs(note.content)]})
    return blocks


def to_pandoc_document(figure: ir.Figure) -> dict[str, Any]:
    """Return the tables of a figure as a Pandoc document.

    The figure's `meta["lang"]`, if set, becomes the document's `lang`.

    Parameters
    ----------
    figure : chartbridge.ir.Figure
        The figure.
    """
    meta = {}
    if "lang" in figure.meta:
        meta["lang"] = {"t": "MetaString", "c": str(figure.meta["lang"])}
    blocks = [block for table in figure.tables for block in to_pandoc(table)]
    document = {"pandoc-api-version": list(API_VERSION), "meta": meta, "blocks": blocks}
    return document


class PandocWriter(TableTarget):
    """A target that collects tables as Pandoc blocks, for `write_table`."""

    def __init__(self) -> None:
        self.blocks: list[dict[str, Any]] = []

    def table(self, table: ir.Table) -> Self:
        """Add a table.

        Parameters
        ----------
        table : chartbridge.ir.Table
            The table.
        """
        self.blocks += to_pandoc(table)
        return self

    def to_document(self) -> dict[str, Any]:
        """Return the tables written so far as a Pandoc document."""
        return {
            "pandoc-api-version": list(API_VERSION),
            "meta": {},
            "blocks": self.blocks,
        }


def _attr(classes: tuple[str, ...] = (), style: str = "") -> list[Any]:
    """Return a Pandoc `Attr`: identifier, classes, key-value pairs."""
    pairs = [["style", style]] if style else []
    return ["", list(classes), pairs]


def _row(drawn: Any, r: int, row: ir.Row) -> list[Any]:
    cells = []
    for c in range(drawn.shape[1]):
        if drawn.origin(r, c) != (r, c):
            continue
        cell = drawn.cell(r, c)
        rest = dataclasses.replace(cell.style, bold=False, italic=False, align=None)
        runs = _runs(cell.content) if cell.content else _words(cell.text)
        if cell.style.italic and runs:
            runs = [{"t": "Emph", "c": runs}]
        if cell.style.bold and runs:
            runs = [{"t": "Strong", "c": runs}]
        runs += [
            {"t": "Superscript", "c": [{"t": "Str", "c": mark}]} for mark in cell.notes
        ]
        blocks = [{"t": "Plain", "c": runs}] if runs else []
        attr = _attr(style=css(rest))
        cells.append(
            [attr, {"t": _ALIGN[cell.style.align]}, cell.rowspan, cell.colspan, blocks]
        )
    classes = ("spacer",) if row.spacer else ()
    return [_attr(classes), cells]


def _plain(content: tuple[ir.Inline, ...]) -> dict[str, Any]:
    return {"t": "Plain", "c": _runs(content)}


def _runs(content: tuple[ir.Inline, ...]) -> list[dict[str, Any]]:
    """Return rich text as Pandoc inlines."""
    found: list[dict[str, Any]] = []
    for run in content:
        if run.text == "\n":
            found.append({"t": "LineBreak"})
            continue
        inlines = _words(run.text)
        if run.emph:
            inlines = [{"t": "Emph", "c": inlines}]
        if run.strong:
            inlines = [{"t": "Strong", "c": inlines}]
        if run.script == "superscript":
            inlines = [{"t": "Superscript", "c": inlines}]
        elif run.script == "subscript":
            inlines = [{"t": "Subscript", "c": inlines}]
        found += inlines
    return found


def _words(text: str) -> list[dict[str, Any]]:
    """Return plain text as Pandoc `Str`, `Space` and `LineBreak` inlines."""
    found: list[dict[str, Any]] = []
    for n, line in enumerate(text.split("\n")):
        if n:
            found.append({"t": "LineBreak"})
        for part in re.split(r"(\s+)", line):
            if not part:
                continue
            word = {"t": "Space"} if part.isspace() else {"t": "Str", "c": part}
            found.append(word)
    return found
