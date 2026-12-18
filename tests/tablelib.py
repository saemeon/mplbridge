"""A small table library of its own that extends the reader through the protocol.

It draws a matplotlib table with a shaded cell, keeps the values it drew, and
gives the reader an `ir.Table` through a `Container` with `__crawl__`.
"""

import dataclasses

from matplotlib.container import Container
from matplotlib.patches import Rectangle
from matplotlib.table import Table

from chartbridge import ir


class TableContainer(Container):
    """The table artist and its layers, with the values they were drawn from."""

    def __init__(self, artists, labels, columns, values, shaded):
        super().__init__(artists)
        self.labels, self.columns, self.values = labels, columns, values
        self.shaded = shaded  # (row, column) of the shaded body cell

    def __crawl__(self, x, y):
        head = ir.Row((ir.Cell(), *(ir.Cell(str(c)) for c in self.columns)))
        rows = []
        for r, (label, line) in enumerate(zip(self.labels, self.values, strict=True)):
            cells = [ir.Cell(label)]
            for c, value in enumerate(line):
                shade = ir.CellStyle(background="#ffff00ff")
                style = shade if (r, c) == self.shaded else ir.CellStyle()
                cells.append(ir.Cell(f"{value:.1f}", value, "{x:.1f}", style=style))
            rows.append(ir.Row(tuple(cells), key=label))
        colspecs = (ir.ColSpec(), *(ir.ColSpec(key=c) for c in self.columns))
        table = ir.Table(
            colspecs=colspecs,
            head=(head,),
            bodies=(ir.Body(rows=tuple(rows)),),
            row_head_columns=1,
        )
        return table


def table(ax, labels, columns, values, shaded=(0, 0)):
    """Draw a table with one shaded body cell and keep its values for the reader."""
    ax.set_axis_off()
    text = [[f"{v:.1f}" for v in line] for line in values]
    drawn = ax.table(cellText=text, rowLabels=labels, colLabels=columns, loc="center")
    r, c = shaded
    shade = Rectangle((0.4 + 0.1 * c, 0.4 - 0.1 * r), 0.1, 0.1, color="yellow")
    ax.add_patch(shade)
    ax.add_container(TableContainer([drawn, shade], labels, columns, values, shaded))
    return drawn


class CrawledTable(Table):
    """A matplotlib table artist that reads itself: the texts as values."""

    def __crawl__(self, x, y):
        cells = self.get_celld()
        n_rows = max(r for r, _ in cells) + 1
        n_cols = max(c for _, c in cells) + 1
        rows = tuple(
            ir.Row(
                tuple(ir.Cell(cells[r, c].get_text().get_text()) for c in range(n_cols))
            )
            for r in range(n_rows)
        )
        return ir.Table(colspecs=(ir.ColSpec(),) * n_cols, bodies=(ir.Body(rows=rows),))


def crawled_table(ax, text):
    """Draw a table artist with its own `__crawl__`."""
    drawn = CrawledTable(ax, loc="bottom")
    for r, line in enumerate(text):
        for c, value in enumerate(line):
            drawn.add_cell(r, c, width=0.2, height=0.1, text=value)
    ax.add_table(drawn)
    return drawn


def add_caption(ax, table):
    """A table filter: the caption the library noted on the Axes."""
    caption = getattr(ax, "tablelib_caption", None)
    if caption is None:
        return table
    return dataclasses.replace(table, caption=(ir.Inline(caption),))
