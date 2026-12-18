"""Tables as Excel sheets through openpyxl (the optional extra `mplbridge[excel]`).

Data cells keep their values, with an Excel number format translated from
`Cell.format`; other cells hold their texts. Spans become merged cells, and
styles become fills, fonts, alignments and borders.
"""

from __future__ import annotations

import datetime
import re
from typing import TYPE_CHECKING, Any

from mplbridge import ir
from mplbridge.clients._cells import CellWriter

if TYPE_CHECKING:
    from openpyxl import Workbook
    from openpyxl.worksheet.worksheet import Worksheet

    from mplbridge.table import Block

__all__ = ["ExcelWriter", "number_format", "to_excel"]

_DATE_CODES = {
    "%Y": "yyyy",
    "%y": "yy",
    "%m": "mm",
    "%d": "dd",
    "%b": "mmm",
    "%B": "mmmm",
    "%H": "hh",
    "%M": "mm",
    "%S": "ss",
    "%%": "%",
}
_VALIGN = {"top": "top", "middle": "center", "bottom": "bottom"}


def to_excel(table: ir.Table, *, strict: bool = False) -> Workbook:
    """Return a table as an openpyxl workbook with one sheet.

    What Excel cannot show is left out; `ExcelWriter.from_table` keeps it as
    problems.

    Parameters
    ----------
    table : mplbridge.ir.Table
        The table.
    strict : bool
        If True, raise `ValueError` on the first thing left out.
    """
    return ExcelWriter.from_table(table, strict=strict).to_excel()


def number_format(template: str) -> str | None:
    """Return the Excel number format of a format string, or None if it has none.

    Numbers: "{x:,.1f}" gives "#,##0.0", "{x:.0%}" gives "0%", "{x:d}" gives "0";
    "e", "g" and formats without a type or digits give None;
    text around the value is quoted. Dates: the strftime codes of years, months,
    days, hours, minutes and seconds, e.g. "{x:%Y-%m}" gives "yyyy-mm".

    Parameters
    ----------
    template : str
        A format string with the value as x, as `ir.Cell.format`.
    """
    match = re.fullmatch(r"([^{}]*)\{x:([^{}]*)\}([^{}]*)", template)
    if match is None:
        return None
    before, spec, after = match.groups()
    dates = re.search(r"%[a-zA-Z]", spec) is not None
    core = _date_format(spec) if dates else _number_spec(spec)
    if core is None:
        return None
    found = _quoted(before) + core + _quoted(after)
    return found


class ExcelWriter(CellWriter):
    """A table client that writes an Excel sheet with openpyxl.

    It shows values with number formats, merged cells, fills, fonts (bold,
    italic, colour, size, family), horizontal and vertical alignment, indents
    (rounded to whole levels) and borders; a cell without an alignment of its
    own takes its column's. A note becomes a cell comment, and
    its mark follows the text of a text cell. The caption goes above the table,
    the notes below it. A transparent colour, and a format with no Excel number
    format, are problems.
    """

    FORMAT = "Excel"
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

    def refuse(self, name: str, value: Any, block: Block) -> str | None:
        """Refuse a transparent colour and a format with no Excel number format.

        Parameters
        ----------
        name : str
            The property.
        value : object
            Its value.
        block : tuple of int
            The block.
        """
        if name in ("background", "color") and _argb(value) is None:
            return "Excel has no transparent colours"
        if name == "edges":
            sides = (value.top, value.bottom, value.left, value.right)
            if any(s is not None and _argb(s.color) is None for s in sides):
                return "Excel has no transparent colours"
        if name == "format" and number_format(value) is None:
            return "no Excel number format for it"
        return None

    def to_excel(self) -> Workbook:
        """Return the table last written as an openpyxl workbook with one sheet."""
        from openpyxl import Workbook

        book = Workbook()
        sheet = book.active
        assert sheet is not None
        if self.node is not None and self.node.key:
            sheet.title = re.sub(r"[\\/*?:\[\]]", "_", self.node.key)[:31]
        self.to_sheet(sheet)
        return book

    def to_sheet(self, sheet: Worksheet, row: int = 1, col: int = 1) -> Worksheet:
        """Write the table last written into a sheet, from a top-left cell.

        Parameters
        ----------
        sheet : openpyxl.worksheet.worksheet.Worksheet
            The sheet.
        row, col : int
            The top-left cell, 1-based as Excel counts.
        """
        from openpyxl.comments import Comment

        drawn = self._grid()
        table = self.node
        assert table is not None
        notes = {note.mark: _plain(note.content) for note in table.notes}
        if table.caption:
            sheet.cell(row, col, _plain(table.caption))
            row += 1
        n_rows, n_cols = drawn.shape
        for r in range(n_rows):
            if drawn.row(r).height is not None:
                sheet.row_dimensions[row + r].height = drawn.row(r).height
            for c in range(n_cols):
                target = sheet.cell(row + r, col + c)
                self._format_cell(target, r, c)
                if drawn.origin(r, c) != (r, c):
                    continue
                cell = drawn.cell(r, c)
                data = drawn.rows[r].region == "body" and drawn.cols[c].region == "body"
                if data and _is_value(cell.value):
                    target.value = cell.value
                    found = self.format_at(r, c)
                    if found is not None:
                        target.number_format = number_format(found)
                else:
                    target.value = _rich(cell)
                if cell.notes:
                    text = "\n".join(f"{m} {notes.get(m, '')}" for m in cell.notes)
                    target.comment = Comment(text.strip(), "mplbridge")
        for (r0, c0), (rs, cs) in self.spans.items():
            sheet.merge_cells(
                start_row=row + r0,
                start_column=col + c0,
                end_row=row + r0 + rs - 1,
                end_column=col + c0 + cs - 1,
            )
        for n, note in enumerate(table.notes):
            sheet.cell(row + n_rows + n, col, f"{note.mark} {_plain(note.content)}")
        return sheet

    def _format_cell(self, target: Any, r: int, c: int) -> None:
        """Set the style of a grid position on an openpyxl cell."""
        from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

        style = self.style_at(r, c)
        if style.background is not None:
            color = _argb(style.background)
            target.fill = PatternFill("solid", fgColor=color)
        font = {}
        if style.bold:
            font["b"] = True
        if style.italic:
            font["i"] = True
        if style.color is not None:
            font["color"] = _argb(style.color)
        if style.fontsize is not None:
            font["sz"] = style.fontsize
        if style.fontfamily is not None:
            font["name"] = style.fontfamily
        if font:
            target.font = Font(**font)
        align = {}
        assert self.node is not None
        horizontal = style.align or self.node.colspecs[c].align
        if horizontal is not None:
            align["horizontal"] = horizontal
        if style.baseline is not None:
            align["vertical"] = _VALIGN[style.baseline]
        if style.indent:
            align["indent"] = round(style.indent)
        if align:
            target.alignment = Alignment(**align)
        if style.edges is not None:
            sides = {}
            for side in ("top", "bottom", "left", "right"):
                border = getattr(style.edges, side)
                if border is not None:
                    sides[side] = Side(_line(border.width), color=_argb(border.color))
            target.border = Border(**sides)


def _is_value(value: Any) -> bool:
    return isinstance(value, (int, float, datetime.datetime)) and value == value


def _rich(cell: ir.Cell) -> Any:
    """Return the text of a cell, as rich text if it has styled parts or notes."""
    from openpyxl.cell.rich_text import CellRichText, TextBlock
    from openpyxl.cell.text import InlineFont

    if not cell.content and not cell.notes:
        return cell.text or None
    runs: list[Any] = []
    for run in cell.content or (ir.Inline(cell.text),):
        font = {}
        if run.strong:
            font["b"] = True
        if run.emph:
            font["i"] = True
        if run.script is not None:
            font["vertAlign"] = run.script
        runs.append(TextBlock(InlineFont(**font), run.text) if font else run.text)
    runs += [TextBlock(InlineFont(vertAlign="superscript"), m) for m in cell.notes]
    return CellRichText(*runs)


def _plain(content: tuple[ir.Inline, ...]) -> str:
    return "".join(run.text for run in content)


def _argb(color: str) -> str | None:
    """Return "#rrggbbaa" as Excel's "FFRRGGBB", or None if it is not opaque."""
    if not re.fullmatch(r"#[0-9a-fA-F]{8}", color):
        msg = f"colour {color!r}: give it as '#rrggbbaa'"
        raise ValueError(msg)
    if color[7:].lower() != "ff":
        return None
    return "FF" + color[1:7].upper()


def _line(width: float) -> str:
    """Return the Excel border style nearest to a line width in points."""
    if width < 1:
        return "thin"
    if width < 2:
        return "medium"
    return "thick"


def _number_spec(spec: str) -> str | None:
    match = re.fullmatch(r"(,)?(?:\.(\d+))?([fd%])?", spec)
    if match is None:
        return None
    comma, digits, kind = match.groups()
    if kind == "d" and digits:
        return None
    if kind is None and digits is None:
        return None
    places = int(digits) if digits is not None else (0 if kind == "d" else 6)
    found = ("#,##0" if comma else "0") + ("." + "0" * places if places else "")
    return found + ("%" if kind == "%" else "")


def _date_format(spec: str) -> str | None:
    parts = re.split(r"(%.)", spec)
    found = []
    for part in parts:
        if part.startswith("%") and len(part) == 2:
            if part not in _DATE_CODES:
                return None
            found.append(_DATE_CODES[part])
        elif part:
            found.append(_quoted(part))
    return "".join(found)


def _quoted(text: str) -> str:
    return f'"{text}"' if text else ""
