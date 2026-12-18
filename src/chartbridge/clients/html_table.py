"""Tables as HTML: structure, spans, styles as inline CSS, rich text and notes."""

from __future__ import annotations

import html
import re
from typing import TYPE_CHECKING

from chartbridge import ir
from chartbridge.client import TableTarget
from chartbridge.table import Grid, grid

if TYPE_CHECKING:
    from typing_extensions import Self

__all__ = ["HtmlWriter", "css", "to_html"]


def to_html(table: ir.Table) -> str:
    """Return a table as an HTML `<table>`, followed by its notes.

    Head rows go to `<thead>`, each body to a `<tbody>` with its title rows
    (class "title") first, foot rows to `<tfoot>`. Label cells of body rows are
    `<th scope="row">`. Spacer rows have the class "spacer". Styles become inline
    CSS; a cell without an alignment of its own takes its column's.

    Parameters
    ----------
    table : chartbridge.ir.Table
        The table.
    """
    drawn = grid(table)
    lines = ["<table>"]
    if table.caption:
        lines.append(f"<caption>{_inlines(table.caption)}</caption>")
    if any(spec.width is not None for spec in table.colspecs):
        cols = "".join(
            "<col>"
            if s.width is None
            else f'<col style="width: {_number(s.width * 100)}%">'
            for s in table.colspecs
        )
        lines.append(f"<colgroup>{cols}</colgroup>")
    r = 0

    def rows(part_rows: tuple[ir.Row, ...], kind: str) -> None:
        nonlocal r
        for row in part_rows:
            lines.append(_row(table, drawn, r, row, kind))
            r += 1

    if table.head:
        lines.append("<thead>")
        rows(table.head, "head")
        lines.append("</thead>")
    for body in table.bodies:
        lines.append("<tbody>")
        rows(body.head, "title")
        rows(body.rows, "body")
        lines.append("</tbody>")
    if table.foot:
        lines.append("<tfoot>")
        rows(table.foot, "foot")
        lines.append("</tfoot>")
    lines.append("</table>")
    lines += [
        f'<p class="table-note"><sup>{html.escape(note.mark)}</sup> '
        f"{_inlines(note.content)}</p>"
        for note in table.notes
    ]
    text = "\n".join(lines) + "\n"
    return text


class HtmlWriter(TableTarget):
    """A target that collects tables as HTML, for `write_table` and `write_figure`."""

    def __init__(self) -> None:
        self.parts: list[str] = []

    def table(self, table: ir.Table) -> Self:
        """Add a table.

        Parameters
        ----------
        table : chartbridge.ir.Table
            The table.
        """
        self.parts.append(to_html(table))
        return self

    def to_html(self) -> str:
        """Return the tables written so far, one after the other."""
        return "".join(self.parts)


def css(style: ir.CellStyle, align: str | None = None) -> str:
    """Return a cell style as inline CSS declarations.

    Parameters
    ----------
    style : chartbridge.ir.CellStyle
        The style.
    align : {"left", "center", "right"}, optional
        The alignment to use if the style has none, e.g. the column's.
    """
    found = []
    if style.background is not None:
        found.append(f"background-color: {_color(style.background)}")
    if style.color is not None:
        found.append(f"color: {_color(style.color)}")
    if style.bold:
        found.append("font-weight: bold")
    if style.italic:
        found.append("font-style: italic")
    if style.fontsize is not None:
        found.append(f"font-size: {_number(style.fontsize)}pt")
    if style.fontfamily is not None:
        # a font name cannot end the declaration or the attribute
        name = re.sub(r"""[;"'{}<>\\]""", "", style.fontfamily)
        found.append(f"font-family: '{name}'")
    if (style.align or align) is not None:
        found.append(f"text-align: {style.align or align}")
    if style.baseline is not None:
        found.append(f"vertical-align: {style.baseline}")
    if style.indent:
        found.append(f"padding-left: {_number(style.indent)}em")
    if style.edges is not None:
        for side in ("top", "bottom", "left", "right"):
            border = getattr(style.edges, side)
            if border is not None:
                found.append(
                    f"border-{side}: {_number(border.width)}pt solid "
                    f"{_color(border.color)}"
                )
    return "; ".join(found)


def _row(table: ir.Table, drawn: Grid, r: int, row: ir.Row, kind: str) -> str:
    """Return one `<tr>`; `kind` is "head", "title", "body" or "foot"."""
    attrs = ""
    if kind == "title":
        attrs += ' class="title"'
    elif row.spacer:
        attrs += ' class="spacer"'
    if row.height is not None:
        attrs += f' style="height: {_number(row.height)}pt"'
    cells = []
    n_cols = drawn.shape[1]
    for c in range(n_cols):
        if drawn.origin(r, c) != (r, c):
            continue
        cell = drawn.cell(r, c)
        label = c < table.row_head_columns
        if kind in ("head", "title"):
            tag, scope = "th", ""
        elif label and kind == "body":
            tag, scope = "th", ' scope="row"'
        else:
            tag, scope = "td", ""
        spans = ""
        if cell.rowspan > 1:
            spans += f' rowspan="{cell.rowspan}"'
        if cell.colspan > 1:
            spans += f' colspan="{cell.colspan}"'
        style = css(cell.style, table.colspecs[c].align)
        styled = f' style="{html.escape(style)}"' if style else ""
        text = _inlines(cell.content) if cell.content else html.escape(cell.text)
        text += "".join(f"<sup>{html.escape(mark)}</sup>" for mark in cell.notes)
        cells.append(f"<{tag}{scope}{spans}{styled}>{text}</{tag}>")
    return f"<tr{attrs}>{''.join(cells)}</tr>"


def _inlines(content: tuple[ir.Inline, ...]) -> str:
    """Return rich text as HTML."""
    parts = []
    for run in content:
        if run.text == "\n":
            parts.append("<br>")
            continue
        text = html.escape(run.text)
        if run.emph:
            text = f"<em>{text}</em>"
        if run.strong:
            text = f"<strong>{text}</strong>"
        if run.script == "superscript":
            text = f"<sup>{text}</sup>"
        elif run.script == "subscript":
            text = f"<sub>{text}</sub>"
        parts.append(text)
    return "".join(parts)


def _color(color: str) -> str:
    """Return "#rrggbbaa" as CSS: without the alpha if it is opaque."""
    if not re.fullmatch(r"#[0-9a-fA-F]{8}", color):
        msg = f"colour {color!r}: give it as '#rrggbbaa'"
        raise ValueError(msg)
    return color[:7] if color.lower().endswith("ff") and len(color) == 9 else color


def _number(value: float) -> str:
    """Return a number as CSS writes it: 0.5, 14, 25."""
    return f"{value:g}"
