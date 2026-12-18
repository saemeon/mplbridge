"""Tables as great_tables `GT` objects (the optional extra `mplbridge[gt]`).

The label column becomes the stub, title rows become row groups, the last head
row the column labels and the head rows above it column spanners. Cell texts
are written as drawn, as HTML; styles go through `GT.tab_style`.
"""

from __future__ import annotations

import html
from typing import TYPE_CHECKING, Any

from mplbridge import ir
from mplbridge.clients._cells import CellWriter
from mplbridge.clients.html_table import _color, _inlines

if TYPE_CHECKING:
    from great_tables import GT

    from mplbridge.table import Block

__all__ = ["GtWriter", "to_gt"]

_GROUP = "__group__"


def to_gt(table: ir.Table, *, strict: bool = False) -> GT:
    """Return a table as a great_tables `GT` object.

    What great_tables cannot show is left out; `GtWriter.from_table` keeps it
    as problems.

    Parameters
    ----------
    table : mplbridge.ir.Table
        The table.
    strict : bool
        If True, raise `ValueError` on the first thing left out.
    """
    return GtWriter.from_table(table, strict=strict).to_gt()


class GtWriter(CellWriter):
    """A table client that builds a great_tables `GT` object.

    It shows column spanners, row groups, fills, bold, italic, text colour,
    font size and family, alignment, vertical alignment and borders, through
    `tab_style`. Foot rows, spacer rows, indents, text in a head cell above the
    stub and the cells of a title row after its first are problems.
    """

    FORMAT = "great_tables"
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
            "edges",
            "format",
        }
    )

    def refuse(self, name: str, value: Any, block: Block) -> str | None:
        """Refuse styles on cells that the `GT` object has no place for.

        Parameters
        ----------
        name : str
            The property.
        value : object
            Its value.
        block : tuple of int
            The block.
        """
        r0, r1, c0, c1 = block
        for r in range(r0, r1):
            for c in range(c0, c1):
                if self._place(r, c) is None:
                    return "great_tables has no place for this cell"
        return None

    def check_structure(self, table: ir.Table) -> None:
        """Note foot rows, spacer rows and texts that the `GT` object leaves out.

        Parameters
        ----------
        table : mplbridge.ir.Table
            The table.
        """
        drawn = self._grid()
        n_rows, n_cols = drawn.shape
        if table.foot:
            self.note(f"great_tables has no foot rows: {len(table.foot)} left out")
        spacers = drawn.where("rows", "empty")
        if spacers:
            self.note(f"great_tables has no spacer rows: {len(spacers)} left out")
        for r in range(n_rows):
            for c in range(n_cols):
                if drawn.origin(r, c) != (r, c) or not drawn.cell(r, c).text:
                    continue
                if drawn.rows[r].region in ("header", "title") and (
                    self._place(r, c) is None
                ):
                    self.note(
                        f"great_tables has no place for the text "
                        f"{drawn.cell(r, c).text!r} at row {r}, column {c}"
                    )

    def to_gt(self) -> GT:
        """Return the table last written as a great_tables `GT` object."""
        import pandas as pd
        from great_tables import GT
        from great_tables import html as gt_html

        drawn = self._grid()
        table = self.node
        assert table is not None
        n_rows, n_cols = drawn.shape
        stub = self._stub()
        head = drawn.where("rows", "header")
        rows, groups, group = [], [], None
        for r in range(n_rows):
            region = drawn.rows[r].region
            if region == "title":
                group = drawn.cell(r, 0).text
            elif region == "body":
                rows.append(r)
                groups.append(group)
        data: dict[str, list[str]] = {
            _id(c): [self._html(r, c) for r in rows] for c in range(n_cols)
        }
        titled = any(g is not None for g in groups)
        if titled:
            data[_GROUP] = [g or "" for g in groups]
        found = GT(
            pd.DataFrame(data),
            rowname_col=_id(stub) if stub is not None else None,
            groupname_col=_GROUP if titled else None,
        )
        # the texts are HTML already, the stub's too
        found = found.fmt(lambda x: x, columns=[_id(c) for c in range(n_cols)])
        if head:
            last = head[-1]
            labels = {
                _id(c): gt_html(self._html(last, c)) for c in range(n_cols) if c != stub
            }
            found = found.cols_label(**labels)  # ty: ignore[invalid-argument-type]
            if stub is not None and drawn.cell(last, stub).text:
                found = found.tab_stubhead(gt_html(self._html(last, stub)))
            for level, r in enumerate(reversed(head[:-1]), start=1):
                for c in range(n_cols):
                    if self._place(r, c) != ("spanner", f"s{r}_{c}"):
                        continue
                    span = range(c, c + drawn.cell(r, c).colspan)
                    found = found.tab_spanner(
                        gt_html(self._html(r, c)),
                        columns=[_id(k) for k in span],
                        level=level,
                        id=f"s{r}_{c}",
                    )
        for c, spec in enumerate(table.colspecs):
            if spec.align is not None:
                found = found.cols_align(spec.align, columns=_id(c))
        widths: dict[str, str | float] = {
            _id(c): f"{s.width * 100:g}%"
            for c, s in enumerate(table.colspecs)
            if s.width is not None
        }
        if widths:
            found = found.cols_width(cases=widths)
        if table.caption:
            found = found.tab_header(title=gt_html(_inlines(table.caption)))
        for note in table.notes:
            text = f"<sup>{html.escape(note.mark)}</sup> {_inlines(note.content)}"
            found = found.tab_source_note(gt_html(text))
        found = self._styles(found, rows)
        return found

    def _styles(self, found: GT, rows: list[int]) -> GT:
        """Return the `GT` object with the style of each styled cell."""
        from great_tables import loc

        drawn = self._grid()
        stub = self._stub()
        for r, c in sorted(self.styles):
            if drawn.origin(r, c) != (r, c):
                continue
            place = self._place(r, c)
            if place is None:
                continue
            kind, where = place
            if kind == "body":
                i = rows.index(r)
                location = (
                    loc.stub(rows=[i])
                    if c == stub
                    else loc.body(columns=_id(c), rows=[i])
                )
            elif kind == "label":
                location = loc.column_labels(columns=_id(c))
            elif kind == "stubhead":
                location = loc.stubhead()
            elif kind == "spanner":
                location = loc.spanner_labels(ids=[where])
            else:
                location = loc.row_groups(rows=[where])
            styles = _gt_styles(self.style_at(r, c))
            if styles:
                found = found.tab_style(style=styles, locations=location)
        return found

    def _place(self, r: int, c: int) -> tuple[str, str] | None:
        """Return where a grid position goes in the `GT` object, or None."""
        drawn = self._grid()
        region = drawn.rows[r].region
        r0, c0 = drawn.origin(r, c)
        cell = drawn.cell(r, c)
        if region == "body":
            return ("body", "")
        if region == "title":
            return ("group", drawn.cell(r, 0).text) if c0 == 0 else None
        if region != "header":
            return None
        head = drawn.where("rows", "header")
        stub = self._stub()
        if r0 + cell.rowspan - 1 == head[-1]:
            if c == stub:
                return ("stubhead", "")
            return ("label", "") if cell.colspan == 1 else None
        if stub is not None and c0 <= stub < c0 + cell.colspan:
            return None
        return ("spanner", f"s{r0}_{c0}")

    def _stub(self) -> int | None:
        labels = self._grid().where("cols", "label")
        return labels[0] if labels else None

    def _html(self, r: int, c: int) -> str:
        cell = self._grid().cell(r, c)
        text = _inlines(cell.content) if cell.content else html.escape(cell.text)
        text += "".join(f"<sup>{html.escape(mark)}</sup>" for mark in cell.notes)
        return text


def _id(c: int) -> str:
    return f"c{c}"


def _gt_styles(style: ir.CellStyle) -> list[Any]:
    """Return the great_tables styles of a cell style."""
    from great_tables import style as gt_style

    found: list[Any] = []
    if style.background is not None:
        found.append(gt_style.fill(color=_color(style.background)))
    text: dict[str, Any] = {}
    if style.color is not None:
        text["color"] = _color(style.color)
    if style.bold:
        text["weight"] = "bold"
    if style.italic:
        text["style"] = "italic"
    if style.fontsize is not None:
        text["size"] = f"{style.fontsize:g}pt"
    if style.fontfamily is not None:
        text["font"] = style.fontfamily
    if style.align is not None:
        text["align"] = style.align
    if style.baseline is not None:
        text["v_align"] = style.baseline
    if text:
        found.append(gt_style.text(**text))
    if style.edges is not None:
        for side in ("top", "bottom", "left", "right"):
            border = getattr(style.edges, side)
            if border is not None:
                found.append(
                    gt_style.borders(
                        sides=side,
                        color=_color(border.color),
                        weight=f"{border.width:g}pt",
                    )
                )
    return found
