r"""Tables as LaTeX booktabs tables, without dependencies.

The output needs these packages in the preamble, and its first line names those
it uses::

    \usepackage{booktabs}         % \toprule, \midrule, \cmidrule, \bottomrule
    \usepackage{multirow}         % \multirow, for cells that span rows
    \usepackage[table]{xcolor}    % \cellcolor and \textcolor (loads colortbl)

Head rows end with ``\midrule``, a bottom border becomes ``\cmidrule`` below its
cells, a spacer row ``\addlinespace``. A caption wraps the tabular in a
``table`` float; notes follow the tabular in small type.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

from mplbridge import ir
from mplbridge.clients._cells import CellWriter

if TYPE_CHECKING:
    from mplbridge.table import Block

__all__ = ["LatexWriter", "to_latex"]

_ALIGN = {None: "l", "left": "l", "center": "c", "right": "r"}
_SPECIAL = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}


def to_latex(table: ir.Table, *, strict: bool = False) -> str:
    """Return a table as a LaTeX booktabs tabular, with its caption and notes.

    What booktabs cannot show is left out; `LatexWriter.from_table` keeps it as
    problems.

    Parameters
    ----------
    table : mplbridge.ir.Table
        The table.
    strict : bool
        If True, raise `ValueError` on the first thing left out.
    """
    return LatexWriter.from_table(table, strict=strict).to_latex()


class LatexWriter(CellWriter):
    r"""A table client that writes a LaTeX booktabs table.

    It shows spans (``\multicolumn``, ``\multirow``), bold, italic, text and
    cell colours, alignment, indents (``\hspace*``) and black bottom borders
    (``\cmidrule``). Font sizes and families, vertical alignment, other borders
    and transparent colours are problems.
    """

    FORMAT = "LaTeX"
    FIELDS = frozenset(
        {"background", "color", "bold", "italic", "align", "indent", "edges", "format"}
    )

    def refuse(self, name: str, value: Any, block: Block) -> str | None:
        """Refuse transparent colours, and borders other than black bottom ones.

        Parameters
        ----------
        name : str
            The property.
        value : object
            Its value.
        block : tuple of int
            The block.
        """
        if name in ("background", "color") and _rgb(value) is None:
            return "LaTeX has no transparent colours here"
        if name == "edges":
            if value.top or value.left or value.right:
                return "booktabs draws rules below cells only"
            if value.bottom and value.bottom.color.lower() != "#000000ff":
                return "booktabs rules are black"
        return None

    def to_latex(self) -> str:
        """Return the table last written as LaTeX."""
        drawn = self._grid()
        table = self.node
        assert table is not None
        n_rows = drawn.shape[0]
        lines = []
        cols = "".join(_ALIGN[spec.align] for spec in table.colspecs)
        lines.append(f"\\begin{{tabular}}{{{cols}}}")
        lines.append(r"\toprule")
        last_head = max(drawn.where("rows", "header"), default=None)
        first_foot = min(drawn.where("rows", "foot"), default=None)
        for r in range(n_rows):
            if r == first_foot:
                lines.append(r"\midrule")
            if drawn.rows[r].region == "empty":
                lines.append(r"\addlinespace")
                continue
            lines.append(self._row(r) + r" \\")
            lines += self._rules(r)
            if r == last_head:
                lines.append(r"\midrule")
        lines.append(r"\bottomrule")
        lines.append(r"\end{tabular}")
        lines += [
            f"{{\\footnotesize\\textsuperscript{{{_escape(note.mark)}}}~"
            f"{_inlines(note.content)}}}\\par"
            for note in table.notes
        ]
        if table.caption:
            caption = f"\\caption{{{_inlines(table.caption)}}}"
            lines = [r"\begin{table}", r"\centering", caption, *lines, r"\end{table}"]
        packages = ["booktabs"]
        if any(rs > 1 for rs, _ in self.spans.values()):
            packages.append("multirow")
        lines.insert(0, f"% \\usepackage{{{','.join(packages)}}}")
        colours = any(
            "background" in props or "color" in props for props in self.styles.values()
        )
        if colours:
            lines[0] += r" \usepackage[table]{xcolor}"
        text = "\n".join(lines) + "\n"
        return text

    def _row(self, r: int) -> str:
        """Return the cells of one drawn row, joined by "&"."""
        drawn = self._grid()
        table = self.node
        assert table is not None
        cells = []
        c = 0
        n_cols = drawn.shape[1]
        while c < n_cols:
            span = self.span_at(r, c)
            if span is None:
                # covered by a cell above that spans rows: hold its columns empty
                r0, c0 = drawn.origin(r, c)
                width = self.spans.get((r0, c0), (1, 1))[1]
                cells.append(f"\\multicolumn{{{width}}}{{c}}{{}}" if width > 1 else "")
                c += width
                continue
            rowspan, colspan = span
            style = self.style_at(r, c)
            text = self._text(r, c, style)
            if rowspan > 1:
                text = f"\\multirow{{{rowspan}}}{{*}}{{{text}}}"
            if style.background is not None:
                text = f"\\cellcolor[HTML]{{{_rgb(style.background)}}}" + text
            own = style.align or table.colspecs[c].align
            if colspan > 1 or own != table.colspecs[c].align:
                text = f"\\multicolumn{{{colspan}}}{{{_ALIGN[own]}}}{{{text}}}"
            cells.append(text)
            c += colspan
        return " & ".join(cells)

    def _text(self, r: int, c: int, style: ir.CellStyle) -> str:
        cell = self._grid().cell(r, c)
        text = _inlines(cell.content) if cell.content else _escape(cell.text)
        if "\n" in cell.text and not cell.content:
            text = _lines(cell.text)
        if text and style.italic:
            text = f"\\textit{{{text}}}"
        if text and style.bold:
            text = f"\\textbf{{{text}}}"
        if text and style.color is not None:
            text = f"\\textcolor[HTML]{{{_rgb(style.color)}}}{{{text}}}"
        if text and style.indent:
            text = f"\\hspace*{{{style.indent:g}em}}" + text
        text += "".join(f"\\textsuperscript{{{_escape(mark)}}}" for mark in cell.notes)
        return text

    def _rules(self, r: int) -> list[str]:
        r"""Return the ``\cmidrule`` lines for the bottom borders of a drawn row."""
        n_cols = self._grid().shape[1]
        widths = []
        for c in range(n_cols):
            edges = self.style_at(r, c).edges
            widths.append(edges.bottom.width if edges and edges.bottom else None)
        found = []
        c = 0
        while c < n_cols:
            if widths[c] is None:
                c += 1
                continue
            start = c
            while c + 1 < n_cols and widths[c + 1] == widths[start]:
                c += 1
            found.append(f"\\cmidrule[{widths[start]:g}pt](lr){{{start + 1}-{c + 1}}}")
            c += 1
        return found


def _rgb(color: str) -> str | None:
    """Return "#rrggbbaa" as xcolor's HTML model "RRGGBB", or None if not opaque."""
    if not re.fullmatch(r"#[0-9a-fA-F]{8}", color):
        msg = f"colour {color!r}: give it as '#rrggbbaa'"
        raise ValueError(msg)
    if color[7:].lower() != "ff":
        return None
    return color[1:7].upper()


def _escape(text: str) -> str:
    """Return plain text with LaTeX's special characters escaped."""
    return "".join(_SPECIAL.get(char, char) for char in text)


def _lines(text: str) -> str:
    """Return text with line breaks as a nested tabular, which any column takes."""
    return _inlines(tuple(ir.Inline(part) for part in re.split("(\n)", text) if part))


def _inlines(content: tuple[ir.Inline, ...]) -> str:
    """Return rich text as LaTeX; line breaks as a nested tabular."""
    lines: list[list[str]] = [[]]
    for run in content:
        if run.text == "\n":
            lines.append([])
            continue
        text = _escape(run.text)
        if run.emph:
            text = f"\\textit{{{text}}}"
        if run.strong:
            text = f"\\textbf{{{text}}}"
        if run.script == "superscript":
            text = f"\\textsuperscript{{{text}}}"
        elif run.script == "subscript":
            text = f"\\textsubscript{{{text}}}"
        lines[-1].append(text)
    if len(lines) == 1:
        return "".join(lines[0])
    rows = r" \\ ".join("".join(line) for line in lines)
    return f"\\begin{{tabular}}[c]{{@{{}}l@{{}}}}{rows}\\end{{tabular}}"
