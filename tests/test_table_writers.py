"""Table writers: HTML, CSV and Pandoc JSON, against hand-written outputs."""

import pytest
from test_table_node import emissions_table

from chartbridge import ir
from chartbridge.clients.csv_table import CsvWriter, to_csv
from chartbridge.clients.html_table import HtmlWriter, to_html
from chartbridge.clients.pandoc_table import PandocWriter, to_pandoc, to_pandoc_document
from chartbridge.write import write_figure, write_table

EMISSIONS_HTML = """\
<table>
<colgroup><col style="width: 50%"><col style="width: 25%"><col style="width: 25%"></colgroup>
<thead>
<tr><th style="text-align: left"></th><th colspan="2" style="font-weight: bold; text-align: center; border-bottom: 0.5pt solid #000000">2024</th></tr>
<tr><th style="text-align: left"></th><th style="text-align: right">Q1</th><th style="text-align: right">Q2</th></tr>
</thead>
<tbody>
<tr class="title"><th colspan="3" style="font-style: italic; text-align: left">Emissions</th></tr>
<tr><th scope="row" style="text-align: left">CO<sub>2</sub></th><td style="text-align: right">1.2</td><td style="background-color: #ffeecc; font-weight: bold; text-align: right">2.50<sup>1</sup></td></tr>
<tr style="height: 14pt"><th scope="row" style="text-align: left; padding-left: 1em">Food</th><td style="text-align: right">0.5</td><td style="text-align: right">\u2013</td></tr>
<tr class="spacer"><th scope="row" style="text-align: left"></th><td style="text-align: right"></td><td style="text-align: right"></td></tr>
</tbody>
</table>
<p class="table-note"><sup>1</sup> Provisional.</p>
"""  # noqa: E501


def test_html_of_the_emissions_table():
    assert to_html(emissions_table()) == EMISSIONS_HTML


def test_html_escapes_texts():
    table = ir.Table(
        colspecs=(ir.ColSpec(),),
        bodies=(ir.Body(rows=(ir.Row((ir.Cell("a < b & c"),)),)),),
    )
    assert "<td>a &lt; b &amp; c</td>" in to_html(table)
    rich = (ir.Inline("x<y", strong=True), ir.Inline("\n"), ir.Inline("z", emph=True))
    table = ir.Table(
        colspecs=(ir.ColSpec(),),
        bodies=(ir.Body(rows=(ir.Row((ir.Cell("x<y z", content=rich),)),)),),
    )
    assert "<td><strong>x&lt;y</strong><br><em>z</em></td>" in to_html(table)


def test_csv_with_values_and_with_texts():
    # head spans repeat, the title is written once, a missing value is empty
    assert to_csv(emissions_table()) == (
        ",2024,2024\n,Q1,Q2\nEmissions,,\nCO2,1.25,2.5\nFood,0.5,\n,,\n"
    )
    assert to_csv(emissions_table(), values=False) == (
        ",2024,2024\n,Q1,Q2\nEmissions,,\nCO2,1.2,2.50\nFood,0.5,\u2013\n,,\n"
    )


def small_table() -> ir.Table:
    head = ir.Row((ir.Cell(), ir.Cell("Q1")))
    row = ir.Row(
        (
            ir.Cell("a b"),
            ir.Cell("1.5", 1.5, style=ir.CellStyle(bold=True), notes=("1",)),
        )
    )
    table = ir.Table(
        colspecs=(ir.ColSpec(), ir.ColSpec(align="right")),
        head=(head,),
        bodies=(ir.Body(rows=(row,)),),
        row_head_columns=1,
        caption=(ir.Inline("Prices"),),
        notes=(ir.Note("1", (ir.Inline("Provisional"),)),),
    )
    return table


def plain(*inlines):
    return [{"t": "Plain", "c": list(inlines)}]


def string(text):
    return {"t": "Str", "c": text}


NO_ATTR = ["", [], []]
DEFAULT = {"t": "AlignDefault"}


def test_pandoc_json_of_a_small_table():
    corner = [NO_ATTR, DEFAULT, 1, 1, []]
    q1 = [NO_ATTR, DEFAULT, 1, 1, plain(string("Q1"))]
    label = [NO_ATTR, DEFAULT, 1, 1, plain(string("a"), {"t": "Space"}, string("b"))]
    mark = {"t": "Superscript", "c": [string("1")]}
    value = [NO_ATTR, DEFAULT, 1, 1, plain({"t": "Strong", "c": [string("1.5")]}, mark)]
    expected = [
        {
            "t": "Table",
            "c": [
                NO_ATTR,
                [None, plain(string("Prices"))],
                [
                    [DEFAULT, {"t": "ColWidthDefault"}],
                    [{"t": "AlignRight"}, {"t": "ColWidthDefault"}],
                ],
                [NO_ATTR, [[NO_ATTR, [corner, q1]]]],
                [[NO_ATTR, 1, [], [[NO_ATTR, [label, value]]]]],
                [NO_ATTR, []],
            ],
        },
        {"t": "Para", "c": [mark, {"t": "Space"}, string("Provisional")]},
    ]
    assert to_pandoc(small_table()) == expected


def test_pandoc_keeps_spans_title_rows_spacers_and_other_styles():
    (block, _note) = to_pandoc(emissions_table())
    _, _, colspecs, head, bodies, _ = block["c"]
    assert colspecs[1] == [{"t": "AlignRight"}, {"t": "ColWidth", "c": 0.25}]
    year = head[1][0][1][1]
    assert year[1:4] == [{"t": "AlignCenter"}, 1, 2]
    assert year[0] == ["", [], [["style", "border-bottom: 0.5pt solid #000000"]]]
    (body,) = bodies
    _, row_heads, titles, rows = body
    assert row_heads == 1
    assert titles[0][1][0][3] == 3  # the title spans three columns
    assert rows[2][0] == ["", ["spacer"], []]
    co2 = rows[0][1][0][4][0]["c"]
    assert co2 == [string("CO"), {"t": "Subscript", "c": [string("2")]}]


def test_pandoc_document_takes_the_language():
    figure = ir.Figure(charts=(), meta={"lang": "de"}, tables=(small_table(),))
    document = to_pandoc_document(figure)
    assert document["pandoc-api-version"] == [1, 23, 1]
    assert document["meta"] == {"lang": {"t": "MetaString", "c": "de"}}
    assert [b["t"] for b in document["blocks"]] == ["Table", "Para"]


def test_writers_are_table_targets():
    figure = ir.Figure(charts=(), tables=(small_table(), emissions_table()))
    html, csv, pandoc = HtmlWriter(), CsvWriter(), PandocWriter()
    for target in (html, csv, pandoc):
        assert write_figure(figure, target) == [
            "table emissions: not read: CellEllipse"
        ]
    assert html.to_html().endswith(EMISSIONS_HTML)
    assert len(csv.texts) == 2
    assert len(pandoc.to_document()["blocks"]) == 4
    assert write_table(small_table(), HtmlWriter()) == []


def one_cell(cell):
    return ir.Table(
        colspecs=(ir.ColSpec(),), bodies=(ir.Body(rows=(ir.Row((cell,)),)),)
    )


def test_html_quotes_font_names_and_refuses_other_colours():
    style = ir.CellStyle(fontfamily='Arial"; color: red')
    assert "font-family: &#x27;Arial color: red&#x27;" in to_html(
        one_cell(ir.Cell("a", style=style))
    )
    with pytest.raises(ValueError, match="#rrggbbaa"):
        to_html(one_cell(ir.Cell("a", style=ir.CellStyle(color="red; x"))))


def test_csv_quotes_commas_quotes_and_line_breaks():
    cell = ir.Cell('a, "b"\nc')
    assert to_csv(one_cell(cell), values=False) == '"a, ""b""\nc"\n'


def test_pandoc_writes_a_line_break_in_a_text():
    ((table, *_),) = [to_pandoc(one_cell(ir.Cell("a\nb")))]
    cell = table["c"][4][0][3][0][1][0]
    assert cell[4] == plain(string("a"), {"t": "LineBreak"}, string("b"))
