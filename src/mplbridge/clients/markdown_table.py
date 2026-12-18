"""Tables as Markdown pipe tables, as GitHub Flavored Markdown reads them.

A pipe table has one head row, no spans and no colours. Several head rows are
joined into one per column, a spanning cell writes its text once, and bold and
italic become ``**`` and ``*``. Notes become GFM footnotes, the caption a line
"Table: ..." after the table, as Pandoc reads it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from mplbridge import ir
from mplbridge.clients._cells import CellWriter, first_text

if TYPE_CHECKING:
    from mplbridge.table import Block

__all__ = ["MarkdownWriter", "to_markdown"]

_RULE = {None: "---", "left": ":---", "center": ":---:", "right": "---:"}
_SPECIAL = "\\`*_[]<>|"


def to_markdown(table: ir.Table, *, strict: bool = False) -> str:
    """Return a table as a Markdown pipe table, then its caption and notes.

    What a pipe table cannot show is left out; `MarkdownWriter.from_table`
    keeps it as problems.

    Parameters
    ----------
    table : mplbridge.ir.Table
        The table.
    strict : bool
        If True, raise `ValueError` on the first thing left out.
    """
    return MarkdownWriter.from_table(table, strict=strict).to_markdown()


class MarkdownWriter(CellWriter):
    """A table client that writes a Markdown pipe table.

    It shows bold, italic and the alignment of whole columns. Spans, colours,
    fonts, indents, borders and a cell alignment that is not its column's are
    problems.
    """

    FORMAT = "Markdown"
    FIELDS = frozenset({"bold", "italic", "align", "format"})
    SPANS = False

    def refuse(self, name: str, value: Any, block: Block) -> str | None:
        """Refuse an alignment that differs from the alignment of its columns.

        Parameters
        ----------
        name : str
            The property.
        value : object
            Its value.
        block : tuple of int
            The block.
        """
        if name != "align" or self.node is None:
            return None
        _, _, c0, c1 = block
        if all(self.node.colspecs[c].align == value for c in range(c0, c1)):
            return None
        return "Markdown aligns whole columns only"

    def check_structure(self, table: ir.Table) -> None:
        """Note head rows that are joined into one.

        Parameters
        ----------
        table : mplbridge.ir.Table
            The table.
        """
        if len(table.head) > 1:
            self.note(
                f"Markdown has one head row: {len(table.head)} head rows are "
                "joined per column"
            )

    def to_markdown(self) -> str:
        """Return the table last written as Markdown."""
        drawn = self._grid()
        table = self.node
        assert table is not None
        n_rows, n_cols = drawn.shape
        head = drawn.where("rows", "header")
        header = []
        for c in range(n_cols):
            parts = [self._text(r, c) for r in head]
            header.append(" ".join(dict.fromkeys(p for p in parts if p)))
        lines = [_line(header), _line([_RULE[s.align] for s in table.colspecs])]
        for r in range(n_rows):
            if r in head:
                continue
            cells = [
                self._text(r, c) if first_text(drawn, r, c) else ""
                for c in range(n_cols)
            ]
            lines.append(_line(cells))
        text = "\n".join(lines) + "\n"
        if table.caption:
            text += f"\nTable: {_inlines(table.caption)}\n"
        if table.notes:
            text += "\n" + "".join(
                f"[^{note.mark}]: {_inlines(note.content)}\n" for note in table.notes
            )
        return text

    def _text(self, r: int, c: int) -> str:
        """Return the text of the cell drawn at a position, with its emphasis."""
        drawn = self._grid()
        cell = drawn.cell(r, c)
        text = _inlines(cell.content) if cell.content else _escape(cell.text)
        style = self.style_at(*drawn.origin(r, c))
        if text and style.italic:
            text = f"*{text}*"
        if text and style.bold:
            text = f"**{text}**"
        text += "".join(f"[^{mark}]" for mark in cell.notes)
        return text


def _line(cells: list[str]) -> str:
    return "| " + " | ".join(cells) + " |"


def _escape(text: str) -> str:
    """Return plain text with Markdown's special characters escaped."""
    for char in _SPECIAL:
        text = text.replace(char, "\\" + char)
    return text.replace("\n", "<br>")


def _inlines(content: tuple[ir.Inline, ...]) -> str:
    """Return rich text as Markdown; sub- and superscripts as HTML tags."""
    parts = []
    for run in content:
        if run.text == "\n":
            parts.append("<br>")
            continue
        text = _escape(run.text)
        if run.emph:
            text = f"*{text}*"
        if run.strong:
            text = f"**{text}**"
        if run.script == "superscript":
            text = f"<sup>{text}</sup>"
        elif run.script == "subscript":
            text = f"<sub>{text}</sub>"
        parts.append(text)
    return "".join(parts)
