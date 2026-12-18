"""Tables as Typst markup: a `table(...)` call, without dependencies.

Head rows go to `table.header`, foot rows to `table.footer`. Spans become
`table.cell(colspan:, rowspan:)`, a background `fill`, borders `stroke`, bold
and italic `strong` and `emph`. A caption wraps the table in a `figure`; notes
follow it.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from mplbridge import ir
from mplbridge.clients._cells import CellWriter

if TYPE_CHECKING:
    from mplbridge.table import Grid

__all__ = ["TypstWriter", "to_typst"]

_VALIGN = {"top": "top", "middle": "horizon", "bottom": "bottom"}
_SPECIAL = "\\#*_[]$<>@~`=-+/'\""


def to_typst(table: ir.Table, *, strict: bool = False) -> str:
    """Return a table as Typst markup, with its caption and notes.

    Parameters
    ----------
    table : mplbridge.ir.Table
        The table.
    strict : bool
        If True, raise `ValueError` on the first thing left out.
    """
    return TypstWriter.from_table(table, strict=strict).to_typst()


class TypstWriter(CellWriter):
    """A table client that writes a Typst table.

    It shows spans, fills, bold, italic, text colour, font size and family,
    horizontal and vertical alignment, indents, borders, column widths and row
    heights.
    """

    FORMAT = "Typst"
    FIELDS = frozenset(
        {
            "background",
            "color",
            "bold",
            "italic",
            "fontsize",
            "fontfamily",
            "align",
            "baseline",
            "indent",
            "edges",
            "format",
        }
    )

    def to_typst(self) -> str:
        """Return the table last written as Typst markup."""
        drawn = self._grid()
        table = self.node
        assert table is not None
        n_rows = drawn.shape[0]
        args = [f"columns: {_columns(table)}"]
        if any(s.align is not None for s in table.colspecs):
            aligns = ", ".join(s.align or "auto" for s in table.colspecs)
            args.append(f"align: ({aligns},)")
        if any(drawn.row(r).height is not None for r in range(n_rows)):
            heights = ", ".join(
                "auto" if drawn.row(r).height is None else f"{drawn.row(r).height:g}pt"
                for r in range(n_rows)
            )
            args.append(f"rows: ({heights},)")
        lines = [f"  {arg}," for arg in args]
        head, foot = drawn.where("rows", "header"), drawn.where("rows", "foot")
        if head:
            lines += ["  table.header(", *(f"    {self._row(drawn, r)}" for r in head)]
            lines.append("  ),")
        lines += [
            f"  {self._row(drawn, r)}"
            for r in range(n_rows)
            if r not in head and r not in foot
        ]
        if foot:
            lines += ["  table.footer(", *(f"    {self._row(drawn, r)}" for r in foot)]
            lines.append("  ),")
        text = "table(\n" + "\n".join(lines) + "\n)"
        if table.caption:
            caption = _inlines(table.caption)
            text = f"figure(\n{_indent(text)},\n  caption: [{caption}],\n)"
        text = "#" + text + "\n"
        for note in table.notes:
            text += f"\n#super[{_escape(note.mark)}] {_inlines(note.content)}\n"
        return text

    def _row(self, drawn: Grid, r: int) -> str:
        """Return the cells of one drawn row, each followed by a comma."""
        cells = []
        for c in range(drawn.shape[1]):
            span = self.span_at(r, c)
            if span is None:
                continue
            cells.append(self._cell(drawn, r, c, span) + ",")
        return " ".join(cells)

    def _cell(self, drawn: Grid, r: int, c: int, span: tuple[int, int]) -> str:
        cell = drawn.cell(r, c)
        style = self.style_at(r, c)
        assert self.node is not None
        text = _inlines(cell.content) if cell.content else _escape(cell.text)
        if text and style.italic:
            text = f"#emph[{text}]"
        if text and style.bold:
            text = f"#strong[{text}]"
        font = []
        if style.color is not None:
            font.append(f"fill: {_rgb(style.color)}")
        if style.fontsize is not None:
            font.append(f"size: {style.fontsize:g}pt")
        if style.fontfamily is not None:
            font.append(f"font: {_string(style.fontfamily)}")
        if text and font:
            text = f"#text({', '.join(font)})[{text}]"
        if text and style.indent:
            text = f"#pad(left: {style.indent:g}em)[{text}]"
        text += "".join(f"#super[{_escape(mark)}]" for mark in cell.notes)
        args = []
        rowspan, colspan = span
        if colspan > 1:
            args.append(f"colspan: {colspan}")
        if rowspan > 1:
            args.append(f"rowspan: {rowspan}")
        if style.background is not None:
            args.append(f"fill: {_rgb(style.background)}")
        vertical = _VALIGN[style.baseline] if style.baseline else None
        column = self.node.colspecs[c].align
        # the column's alignment is in the table's `align` already
        horizontal = style.align if style.align != column else None
        if vertical and not horizontal:
            horizontal = column
        aligns = [a for a in (horizontal, vertical) if a]
        if aligns:
            args.append(f"align: {' + '.join(aligns)}")
        if style.edges is not None:
            sides = []
            for side in ("top", "bottom", "left", "right"):
                border = getattr(style.edges, side)
                if border is not None:
                    sides.append(f"{side}: {border.width:g}pt + {_rgb(border.color)}")
            args.append(f"stroke: ({', '.join(sides)})")
        if args:
            return f"table.cell({', '.join(args)})[{text}]"
        return f"[{text}]"


def _columns(table: ir.Table) -> str:
    """Return the `columns` argument: a count, or the widths as fractions."""
    if all(spec.width is None for spec in table.colspecs):
        return str(len(table.colspecs))
    widths = ", ".join(
        "auto" if s.width is None else f"{s.width * 100:g}%" for s in table.colspecs
    )
    return f"({widths},)"


def _rgb(color: str) -> str:
    """Return "#rrggbbaa" as a Typst colour, without the alpha if it is opaque."""
    if not re.fullmatch(r"#[0-9a-fA-F]{8}", color):
        msg = f"colour {color!r}: give it as '#rrggbbaa'"
        raise ValueError(msg)
    found = color[:7] if color[7:].lower() == "ff" else color
    return f'rgb("{found.lower()}")'


def _string(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _indent(text: str) -> str:
    return "\n".join("  " + line for line in text.split("\n"))


def _escape(text: str) -> str:
    """Return plain text with Typst's markup characters escaped.

    A text that starts with "." or "(" gets them escaped too, so it cannot
    continue a function call before it.
    """
    lines = []
    for line in text.split("\n"):
        found = "".join("\\" + char if char in _SPECIAL else char for char in line)
        if found[:1] in (".", "("):
            found = "\\" + found
        lines.append(found)
    return "#linebreak()".join(lines)


def _inlines(content: tuple[ir.Inline, ...]) -> str:
    """Return rich text as Typst markup."""
    parts = []
    for run in content:
        if run.text == "\n":
            parts.append("#linebreak()")
            continue
        text = _escape(run.text)
        if run.emph:
            text = f"#emph[{text}]"
        if run.strong:
            text = f"#strong[{text}]"
        if run.script == "superscript":
            text = f"#super[{text}]"
        elif run.script == "subscript":
            text = f"#sub[{text}]"
        parts.append(text)
    return "".join(parts)
