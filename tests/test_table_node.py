"""The table node of chartir and its JSON form."""

import datetime
import json
from pathlib import Path

from chartbridge import ir

GOLDEN = Path(__file__).parent / "golden"


def emissions_table() -> ir.Table:
    """The table of the golden fixture, built by hand.

    A label column and two quarters under one year; a title row, a parent row,
    a child row and a spacer row in one group; a footnote; rich text.
    """
    rule = ir.Edges(bottom=ir.Border(0.5))
    head = (
        ir.Row(
            (
                ir.Cell(),
                ir.Cell(
                    "2024",
                    2024,
                    colspan=2,
                    style=ir.CellStyle(bold=True, align="center", edges=rule),
                ),
            )
        ),
        ir.Row((ir.Cell(), ir.Cell("Q1"), ir.Cell("Q2"))),
    )
    rows = (
        ir.Row(
            (
                ir.Cell(
                    "CO2", content=(ir.Inline("CO"), ir.Inline("2", script="subscript"))
                ),
                ir.Cell("1.2", 1.25, "{x:.1f}"),
                ir.Cell(
                    "2.50",
                    2.5,
                    "{x:.2f}",
                    style=ir.CellStyle(background="#ffeeccff", bold=True),
                    notes=("1",),
                ),
            ),
            key="CO2",
        ),
        ir.Row(
            (
                ir.Cell("Food", style=ir.CellStyle(indent=1.0)),
                ir.Cell("0.5", 0.5, "{x:.1f}"),
                ir.Cell("\u2013"),  # an en dash for a missing value
            ),
            key=("CO2", "Food"),
            level=1,
            height=14.0,
        ),
        ir.Row((ir.Cell(), ir.Cell(), ir.Cell()), spacer=True),
    )
    title = ir.Row(
        (ir.Cell("Emissions", colspan=3, style=ir.CellStyle(italic=True)),),
        key="Emissions",
    )
    quarter = {"kind": "date", "time_unit": "quarter", "align": "right", "width": 0.25}
    table = ir.Table(
        colspecs=(
            ir.ColSpec(align="left", width=0.5),
            ir.ColSpec(
                key=datetime.datetime(2024, 1, 1),
                start=datetime.datetime(2024, 1, 1),
                **quarter,
            ),
            ir.ColSpec(
                key=datetime.datetime(2024, 4, 1),
                start=datetime.datetime(2024, 4, 1),
                **quarter,
            ),
        ),
        head=head,
        bodies=(ir.Body(rows=rows, head=(title,)),),
        row_head_columns=1,
        notes=(ir.Note("1", (ir.Inline("Provisional."),)),),
        key="emissions",
        bbox=(0.1, 0.1, 0.8, 0.5),
        unread=("CellEllipse",),
    )
    return table


def emissions_figure() -> ir.Figure:
    return ir.Figure(
        charts=(), size=(4.0, 3.0), meta={"lang": "en"}, tables=(emissions_table(),)
    )


def test_golden_table_reads_as_built_by_hand():
    text = (GOLDEN / "table-0.3.chartir.json").read_text()
    assert ir.from_json(text) == emissions_figure()


def test_table_node_gives_the_golden_fixture():
    expected = json.loads((GOLDEN / "table-0.3.chartir.json").read_text())
    assert ir.to_dict(emissions_figure()) == expected


def test_json_keeps_keys_values_and_missing_values():
    figure = ir.from_json(ir.to_json(emissions_figure()))
    (table,) = figure.tables
    food = table.bodies[0].rows[1]
    assert food.key == ("CO2", "Food")  # a key of two levels stays a tuple
    assert food.cells[2].value is None  # a missing value is None, not NaN
    assert table.colspecs[1].key == datetime.datetime(2024, 1, 1)


def test_figure_without_tables_reads():
    data = json.loads((GOLDEN / "line-0.3.chartir.json").read_text())
    del data["tables"]
    assert ir.from_dict(data).tables == ()


def test_a_date_column_keeps_its_key_as_given_and_its_period_start():
    spec = ir.ColSpec(
        key=("2025", "Q1"),
        start=datetime.datetime(2025, 1, 1),
        kind="date",
        time_unit="quarter",
    )
    read = ir.from_dict(ir.to_dict(spec))
    assert read.key == ("2025", "Q1")
    assert read.start == datetime.datetime(2025, 1, 1)
