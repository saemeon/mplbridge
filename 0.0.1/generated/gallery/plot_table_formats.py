"""
One table, every format
=======================

Draw a styled table with matplotlib, read it into chartir, and write it to
HTML, CSV, Pandoc JSON, Markdown, LaTeX, Typst, Excel and great_tables. Each
writer reports what its format cannot show.

mplbridge reads a table through the `__crawl__` protocol: the code that draws
the table also returns it as an `ir.Table`. Here a small container does that
for a matplotlib table; it reads the texts, fills and fonts from the drawn
cells. A reader of plain matplotlib tables is on the roadmap.
"""

import json

import matplotlib.pyplot as plt
from matplotlib.colors import to_hex
from matplotlib.container import Container

from mplbridge import ir
from mplbridge.clients.csv_table import to_csv
from mplbridge.clients.html_table import to_html
from mplbridge.clients.latex_table import LatexWriter
from mplbridge.clients.markdown_table import MarkdownWriter
from mplbridge.clients.pandoc_table import to_pandoc
from mplbridge.clients.typst_table import TypstWriter
from mplbridge.read import read_figure

# %%
# Draw the table
# --------------
# A matplotlib table with a grey, bold head row and one highlighted cell. The
# container keeps the values next to the drawn texts.


class StyledTable(Container):
    """A matplotlib table and the values it was drawn from."""

    def __init__(self, artists, labels, columns, values, fmt):
        super().__init__(artists)
        self.drawn, self.labels, self.columns = artists[0], labels, columns
        self.values, self.fmt = values, fmt

    def __crawl__(self, x, y):
        cells = self.drawn.get_celld()

        def cell(r, c, value=None, fmt=None):
            drawn = cells[r, c]
            text = drawn.get_text()
            fill = to_hex(drawn.get_facecolor(), keep_alpha=True)
            style = ir.CellStyle(
                background=None if fill == "#ffffffff" else fill,
                bold=text.get_fontweight() == "bold",
                align={"left": "left", "center": "center", "right": "right"}[
                    text.get_horizontalalignment()
                ],
            )
            return ir.Cell(text.get_text(), value, fmt, style=style)

        head = ir.Row((ir.Cell(), *(cell(0, c) for c in range(len(self.columns)))))
        rows = tuple(
            ir.Row(
                (
                    cell(r + 1, -1),
                    *(
                        cell(r + 1, c, v, self.fmt)
                        for c, v in enumerate(self.values[r])
                    ),
                ),
                key=label,
            )
            for r, label in enumerate(self.labels)
        )
        table = ir.Table(
            colspecs=(
                ir.ColSpec(align="left"),
                *(ir.ColSpec(key=k, align="right") for k in self.columns),
            ),
            head=(head,),
            bodies=(ir.Body(rows=rows),),
            row_head_columns=1,
            caption=(ir.Inline("Emissions in 2024, Mt"),),
            key="emissions",
        )
        return table


labels = ["CO2", "CH4", "N2O"]
columns = ["Q1", "Q2", "Q3"]
values = [[1.25, 2.5, 2.1], [0.5, 0.75, 0.6], [0.1, 0.12, 0.15]]
fmt = "{x:.2f}"

fig, ax = plt.subplots(figsize=(4, 1.6))
ax.set_axis_off()
drawn = ax.table(
    cellText=[[fmt.format(x=v) for v in line] for line in values],
    rowLabels=labels,
    colLabels=columns,
    cellLoc="right",
    rowLoc="left",
    loc="center",
)
for c in range(len(columns)):
    drawn[0, c].set_facecolor("#dddddd")
    drawn[0, c].get_text().set_fontweight("bold")
drawn[1, 1].set_facecolor("#ffeecc")  # the highest value
ax.add_container(StyledTable([drawn], labels, columns, values, fmt))
plt.show()

# %%
# Read it
# -------
# The figure holds one table and no chart.

figure = read_figure(fig)
table = figure.tables[0]
print(len(figure.charts), "charts,", len(figure.tables), "table")

# %%
# HTML, CSV and Pandoc JSON
# -------------------------
# These writers show everything of this table.

print(to_html(table))
print(to_csv(table))
print(json.dumps(to_pandoc(table)[0]["c"][3], indent=None)[:200], "...")

# %%
# Markdown
# --------
# A pipe table has no colours: the writer reports them.

writer = MarkdownWriter.from_table(table)
print(writer.to_markdown())
print(*writer.problems, sep="\n")

# %%
# LaTeX booktabs
# --------------

writer = LatexWriter.from_table(table)
print(writer.to_latex())
print(writer.problems)

# %%
# Typst
# -----

writer = TypstWriter.from_table(table)
print(writer.to_typst())
print(writer.problems)

# %%
# Excel and great_tables
# ----------------------
# Both need an optional extra: ``pip install mplbridge[excel]`` and
# ``pip install mplbridge[gt]``. Excel keeps the values with a number format.

try:
    from mplbridge.clients.excel_table import ExcelWriter

    writer = ExcelWriter.from_table(table)
    sheet = writer.to_excel().active
    for row in sheet.iter_rows():
        print([(c.value, c.number_format) for c in row if c.value is not None])
    print(writer.problems)
except ImportError as error:
    print(f"Excel skipped: {error}")

try:
    from mplbridge.clients.gt_table import GtWriter

    writer = GtWriter.from_table(table)
    gt = writer.to_gt()
    print(type(gt).__name__, writer.problems)
except ImportError as error:
    print(f"great_tables skipped: {error}")
