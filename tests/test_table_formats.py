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


# LaTeX -------------------------------------------------------------------------------

EMISSIONS_LATEX = (
    r"""% \usepackage{booktabs} \usepackage[table]{xcolor}
\begin{tabular}{lrr}
\toprule
 & \multicolumn{2}{c}{\textbf{2024}} \\
\cmidrule[0.5pt](lr){2-3}
 & Q1 & Q2 \\
\midrule
\multicolumn{3}{l}{\textit{Emissions}} \\
CO\textsubscript{2} & 1.2 & \cellcolor[HTML]{FFEECC}\textbf{2.50}\textsuperscript{1} \\
\hspace*{1em}Food & 0.5 & """
    + "\u2013"
    + r""" \\
\addlinespace
\bottomrule
\end{tabular}
{\footnotesize\textsuperscript{1}~Provisional.}\par
"""
)


def test_latex_of_the_emissions_table():
    from mplbridge.clients.latex_table import LatexWriter, to_latex

    assert to_latex(emissions_table()) == EMISSIONS_LATEX
    problems = LatexWriter.from_table(emissions_table()).problems
    assert problems == ["table emissions: not read: CellEllipse"]


def test_latex_rowspans_caption_escapes_and_problems():
    from mplbridge.clients.latex_table import LatexWriter

    red = ir.CellStyle(color="#ff0000ff", fontsize=8.0)
    rows = (
        ir.Row((ir.Cell("A", rowspan=2), ir.Cell("50%", style=red))),
        ir.Row((ir.Cell("a_b\nc"),)),
    )
    table = ir.Table(
        colspecs=(ir.ColSpec(), ir.ColSpec(align="right")),
        bodies=(ir.Body(rows=rows),),
        caption=(ir.Inline("Shares"),),
    )
    writer = LatexWriter.from_table(table)
    assert writer.to_latex() == (
        "% \\usepackage{booktabs,multirow} \\usepackage[table]{xcolor}\n"
        "\\begin{table}\n\\centering\n\\caption{Shares}\n"
        "\\begin{tabular}{lr}\n\\toprule\n"
        "\\multirow{2}{*}{A} & \\textcolor[HTML]{FF0000}{50\\%} \\\\\n"
        " & \\begin{tabular}[c]{@{}l@{}}a\\_b \\\\ c\\end{tabular} \\\\\n"
        "\\bottomrule\n\\end{tabular}\n\\end{table}\n"
    )
    assert writer.problems == [
        "cannot set fontsize=8.0 on [(0, 1, 1, 2)]: LaTeX cannot show fontsize"
    ]


# Typst -------------------------------------------------------------------------------

EMISSIONS_TYPST = """\
#table(
  columns: (50%, 25%, 25%,),
  align: (left, right, right,),
  rows: (auto, auto, auto, auto, 14pt, auto,),
  table.header(
    [], table.cell(colspan: 2, align: center, stroke: (bottom: 0.5pt + rgb("#000000")))[#strong[2024]],
    [], [Q1], [Q2],
  ),
  table.cell(colspan: 3)[#emph[Emissions]],
  [CO#sub[2]], [1.2], table.cell(fill: rgb("#ffeecc"))[#strong[2.50]#super[1]],
  [#pad(left: 1em)[Food]], [0.5], [\u2013],
  [], [], [],
)

#super[1] Provisional.
"""  # noqa: E501


def test_typst_of_the_emissions_table():
    from mplbridge.clients.typst_table import TypstWriter, to_typst

    assert to_typst(emissions_table()) == EMISSIONS_TYPST
    problems = TypstWriter.from_table(emissions_table()).problems
    assert problems == ["table emissions: not read: CellEllipse"]


def test_typst_rowspans_fonts_caption_and_escapes():
    from mplbridge.clients.typst_table import to_typst

    style = ir.CellStyle(
        color="#ff000080", fontsize=8.0, fontfamily="Fira Sans", baseline="middle"
    )
    rows = (
        ir.Row((ir.Cell("A", rowspan=2), ir.Cell("#1 *x*", style=style))),
        ir.Row((ir.Cell(".5\n(b)"),)),
    )
    table = ir.Table(
        colspecs=(ir.ColSpec(), ir.ColSpec(align="right")),
        bodies=(ir.Body(rows=rows),),
        foot=(ir.Row((ir.Cell("Sum"), ir.Cell("2"))),),
        caption=(ir.Inline("Shares"),),
    )
    assert to_typst(table) == (
        "#figure(\n"
        "  table(\n"
        "    columns: 2,\n"
        "    align: (auto, right,),\n"
        '    table.cell(rowspan: 2)[A], table.cell(align: right + horizon)[#text(fill: rgb("#ff000080"), size: 8pt, font: "Fira Sans")[\\#1 \\*x\\*]],\n'  # noqa: E501
        "    [\\.5#linebreak()\\(b)],\n"
        "    table.footer(\n"
        "      [Sum], [2],\n"
        "    ),\n"
        "  ),\n"
        "  caption: [Shares],\n"
        ")\n"
    )


# great_tables ------------------------------------------------------------------------


def gt_html(table):
    pytest.importorskip(
        "great_tables", reason="great_tables is missing: install mplbridge[gt]"
    )
    from mplbridge.clients.gt_table import GtWriter

    writer = GtWriter.from_table(table)
    found = writer.to_gt().as_raw_html()
    return found[found.index("<table") :], writer.problems


def test_great_tables_of_the_emissions_table():
    text, problems = gt_html(emissions_table())
    assert problems == [
        "table emissions: great_tables has no spacer rows: 1 left out",
        "table emissions: cannot set indent=1.0 on [(4, 5, 0, 1)]: "
        "great_tables cannot show indent",
        "table emissions: not read: CellEllipse",
    ]
    expected = [
        # the year is a spanner over both quarters, bold with a rule below
        '<th class="gt_center gt_columns_top_border gt_column_spanner_outer" '
        'rowspan="1" colspan="2" style="text-align: center;font-weight: bold; '
        "border-bottom: 0.5pt solid #000000;",
        '<span class="gt_column_spanner">2024</span>',
        'scope="col" id="c1">Q1</th>',
        # the title row is an italic row group
        'id="Emissions" style="font-style: italic;">Emissions</th>',
        # the stub keeps its rich text
        'class="gt_row gt_left gt_stub">CO<sub>2</sub></th>',
        '<td style="color: var(--_gt-text-dark); background-color: #ffeecc; '
        'font-weight: bold;" headers="Emissions stub-1 2024 c2" '
        'class="gt_row gt_right">2.50<sup>1</sup></td>',
        '<col style="width:50%;"/>',
        '<span class="gt_from_md"><sup>1</sup> Provisional.</span>',
    ]
    for part in expected:
        assert part in text
    assert text.count("<tr>") == 2  # the spacer row is left out


def test_great_tables_foot_rows_are_a_problem():
    table = ir.Table(
        colspecs=(ir.ColSpec(),),
        head=(ir.Row((ir.Cell("A"),)),),
        bodies=(ir.Body(rows=(ir.Row((ir.Cell("1"),)),)),),
        foot=(ir.Row((ir.Cell("9", style=ir.CellStyle(bold=True)),)),),
    )
    text, problems = gt_html(table)
    assert problems == [
        "great_tables has no foot rows: 1 left out",
        "cannot set bold=True on [(2, 3, 0, 1)]: "
        "great_tables has no place for this cell",
    ]
    assert ">9<" not in text


def test_typst_leaves_out_a_cell_alignment_equal_to_its_column():
    from mplbridge.clients.typst_table import to_typst

    cells = (
        ir.Cell("a", style=ir.CellStyle(align="right")),
        ir.Cell("b", style=ir.CellStyle(align="left")),
    )
    table = ir.Table(
        colspecs=(ir.ColSpec(align="right"), ir.ColSpec(align="right")),
        bodies=(ir.Body(rows=(ir.Row(cells),)),),
    )
    assert "  [a], table.cell(align: left)[b],\n" in to_typst(table)
