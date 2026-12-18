"""Table writers that report what their format cannot show: expected outputs."""

import pytest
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


# Excel -------------------------------------------------------------------------------


def excel():
    return pytest.importorskip(
        "openpyxl", reason="openpyxl is missing: install mplbridge[excel]"
    )


def test_excel_of_the_emissions_table(tmp_path):
    openpyxl = excel()
    from mplbridge.clients.excel_table import ExcelWriter

    writer = ExcelWriter.from_table(emissions_table())
    assert writer.problems == ["table emissions: not read: CellEllipse"]
    path = tmp_path / "emissions.xlsx"
    writer.to_excel().save(path)
    sheet = openpyxl.load_workbook(path).active
    assert sheet.title == "emissions"
    assert {str(r) for r in sheet.merged_cells.ranges} == {"B1:C1", "A3:C3"}
    cells = {c.coordinate: c.value for row in sheet.iter_rows() for c in row if c.value}
    assert cells == {
        "B1": "2024",
        "B2": "Q1",
        "C2": "Q2",
        "A3": "Emissions",
        "A4": "CO2",
        "B4": 1.25,
        "C4": 2.5,
        "A5": "Food",
        "B5": 0.5,
        "C5": "\u2013",
        "A7": "1 Provisional.",
    }
    assert sheet["B4"].number_format == "0.0"
    assert sheet["C4"].number_format == "0.00"
    assert sheet["C4"].fill.fgColor.rgb == "FFFFEECC"
    assert sheet["C4"].font.b
    assert sheet["C4"].comment.text == "1 Provisional."
    assert sheet["B1"].font.b
    assert sheet["B1"].alignment.horizontal == "center"
    assert sheet["B1"].border.bottom.style == "thin"
    assert sheet["C1"].border.bottom.style == "thin"
    assert sheet["A3"].font.i
    assert sheet["A5"].alignment.indent == 1
    assert sheet["B5"].alignment.horizontal == "right"  # the column's
    assert sheet.row_dimensions[5].height == 14


def test_excel_font_colour_and_what_it_refuses():
    excel()
    from mplbridge.clients.excel_table import ExcelWriter

    cells = (
        ir.Cell("a", style=ir.CellStyle(color="#ff0000ff")),
        ir.Cell("b", style=ir.CellStyle(background="#00ff0080")),
        ir.Cell("1.0", 1.0, "{x:e}"),
    )
    table = ir.Table(
        colspecs=(ir.ColSpec(), ir.ColSpec(), ir.ColSpec()),
        bodies=(ir.Body(rows=(ir.Row(cells),)),),
    )
    writer = ExcelWriter.from_table(table)
    sheet = writer.to_excel().active
    assert sheet["A1"].font.color.rgb == "FFFF0000"
    assert sheet["B1"].fill.fill_type is None
    assert sheet["C1"].number_format == "General"
    assert writer.problems == [
        "cannot set background='#00ff0080' on [(0, 1, 1, 2)]: "
        "Excel has no transparent colours",
        "cannot set format='{x:e}' on [(0, 1, 2, 3)]: no Excel number format for it",
    ]


@pytest.mark.parametrize(
    ("template", "expected"),
    [
        ("{x:,.1f}", "#,##0.0"),
        ("{x:.0%}", "0%"),
        ("{x:%}", "0.000000%"),
        ("{x:d}", "0"),
        ("{x:.2f} kg", '0.00" kg"'),
        ("{x:%Y-%m}", 'yyyy"-"mm'),
        ("{x:e}", None),
        ("{x:%j}", None),
        ("x", None),
    ],
)
def test_excel_number_formats(template, expected):
    from mplbridge.clients.excel_table import number_format

    assert number_format(template) == expected
