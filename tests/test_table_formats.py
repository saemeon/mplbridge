"""Table writers that report what their format cannot show: expected outputs."""

from test_table_node import emissions_table

from mplbridge import ir
from mplbridge.clients.markdown_table import MarkdownWriter, to_markdown

EMISSIONS_MARKDOWN = """\
|  | **2024** Q1 | **2024** Q2 |
| :--- | ---: | ---: |
| *Emissions* |  |  |
| CO<sub>2</sub> | 1.2 | **2.50**[^1] |
| Food | 0.5 | \u2013 |
|  |  |  |

[^1]: Provisional.
"""


def test_markdown_of_the_emissions_table():
    assert to_markdown(emissions_table()) == EMISSIONS_MARKDOWN


def test_markdown_lists_what_a_pipe_table_cannot_show():
    problems = MarkdownWriter.from_table(emissions_table()).problems
    assert problems == [
        "table emissions: Markdown has one head row: 2 head rows are joined per column",
        "table emissions: cannot merge (0, 1, 1, 3): Markdown has no merged cells",
        "table emissions: cannot merge (2, 3, 0, 3): Markdown has no merged cells",
        "table emissions: cannot set background='#ffeeccff' on [(3, 4, 2, 3)]: "
        "Markdown cannot show background",
        "table emissions: cannot set align='center' on [(0, 1, 1, 3)]: "
        "Markdown aligns whole columns only",
        "table emissions: cannot set indent=1.0 on [(4, 5, 0, 1)]: "
        "Markdown cannot show indent",
        "table emissions: cannot set edges=Edges(top=None, "
        "bottom=Border(width=0.5, color='#000000ff'), left=None, right=None) "
        "on [(0, 1, 1, 3)]: Markdown cannot show edges",
        "table emissions: not read: CellEllipse",
    ]


def test_markdown_escapes_pipes_and_emphasis_marks():
    table = ir.Table(
        colspecs=(ir.ColSpec(),),
        head=(ir.Row((ir.Cell("a|b"),)),),
        bodies=(ir.Body(rows=(ir.Row((ir.Cell("*x*_y_\nz"),)),)),),
    )
    assert to_markdown(table) == "| a\\|b |\n| --- |\n| \\*x\\*\\_y\\_<br>z |\n"
