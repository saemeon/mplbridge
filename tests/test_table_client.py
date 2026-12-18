"""The drawn grid, cell blocks, style scopes and table clients."""

import pytest
from test_table_node import emissions_table

from chartbridge import ir
from chartbridge.client import TableClient, TableTarget, Target, Unsupported
from chartbridge.table import Track, grid, ranges, rects, scopes, uniform
from chartbridge.write import write_figure, write_table


def plain(*texts, **style):
    return tuple(ir.Cell(t, style=ir.CellStyle(**style)) for t in texts)


def two_groups() -> ir.Table:
    """A label column, data columns A and B with a spacer between, two groups.

    Drawn rows: 0 head, 1 row "r0", 2 row "r1", 3 title "T", 4 row "r2".
    Drawn columns: 0 label, 1 A, 2 spacer, 3 B.
    """
    head = ir.Row(plain("", "A", "", "B"))
    first = ir.Body(
        rows=(
            ir.Row(plain("r0", "1", "", "2"), key="r0"),
            ir.Row(plain("r1", "3", "", "4"), key="r1"),
        )
    )
    title = ir.Row((ir.Cell("T", colspan=4),), key="T")
    second = ir.Body(rows=(ir.Row(plain("r2", "5", "", "6"), key="r2"),), head=(title,))
    table = ir.Table(
        colspecs=(
            ir.ColSpec(),
            ir.ColSpec(key="A"),
            ir.ColSpec(spacer=True),
            ir.ColSpec(key="B"),
        ),
        head=(head,),
        bodies=(first, second),
        row_head_columns=1,
    )
    return table


# grid --------------------------------------------------------------------------------


def test_grid_tracks_of_the_emissions_table():
    drawn = grid(emissions_table())
    assert drawn.shape == (6, 3)
    assert drawn.rows == (
        Track("header", 0),
        Track("header", 1),
        Track("title", 0),  # stands before data row 0
        Track("body", 0),
        Track("body", 1),
        Track("empty", 2),  # the empty last row, after the last data row
    )
    assert drawn.cols == (Track("label", 0), Track("body", 0), Track("body", 1))
    assert drawn.cell(0, 2).text == "2024"  # spans the two quarters
    assert drawn.origin(0, 2) == (0, 1)


def test_grid_of_two_groups_with_a_spacer_column():
    drawn = grid(two_groups())
    assert [t.region for t in drawn.rows] == ["header", "body", "body", "title", "body"]
    assert drawn.rows[3] == Track("title", 2)
    assert drawn.cols == (
        Track("label", 0),
        Track("body", 0),
        Track("empty", 1),
        Track("body", 1),
    )


def test_a_row_that_does_not_fill_the_grid_is_refused():
    table = ir.Table(colspecs=(ir.ColSpec(),) * 2, head=(ir.Row(plain("a")),))
    with pytest.raises(ValueError, match="fills 1 of 2 columns"):
        grid(table)


def test_a_span_into_the_next_part_is_refused():
    table = ir.Table(
        colspecs=(ir.ColSpec(),),
        head=(ir.Row((ir.Cell("a", rowspan=2),)),),
        bodies=(ir.Body(rows=(ir.Row(plain("b")),)),),
    )
    with pytest.raises(ValueError, match="leaves its part"):
        grid(table)


# blocks ------------------------------------------------------------------------------


def test_rects_are_exact_disjoint_and_row_major():
    positions = {(0, 0), (0, 1), (1, 0), (1, 1), (2, 5), (3, 0), (3, 1)}
    assert rects(positions) == ((0, 2, 0, 2), (2, 3, 5, 6), (3, 4, 0, 2))


def test_rects_close_a_block_at_a_gap_of_rows():
    assert rects({(0, 0), (2, 0)}) == ((0, 1, 0, 1), (2, 3, 0, 1))


def test_ranges_of_the_emissions_table():
    table = emissions_table()
    assert ranges(table, "background") == {"#ffeeccff": ((3, 4, 2, 3),)}
    # the bold year spans grid columns 1 and 2 of head row 0
    assert ranges(table, "bold") == {True: ((0, 1, 1, 3), (3, 4, 2, 3))}
    assert ranges(table, "format") == {
        "{x:.1f}": ((3, 5, 1, 2),),
        "{x:.2f}": ((3, 4, 2, 3),),
    }


def test_uniform_by_row_column_and_level():
    table = emissions_table()
    # data column 0: "{x:.1f}" twice; column 1: "{x:.2f}" and None (the dash)
    assert uniform(table, "format", by="column") == {0: "{x:.1f}"}
    assert uniform(table, "bold", by="row") == {1: False}  # row 0 has one bold cell
    assert uniform(table, "bold", by="level") == {0: True, 1: False}


# scopes ------------------------------------------------------------------------------


def test_a_full_row_block_is_a_row_with_its_label():
    (scope,) = scopes(two_groups(), [(1, 2, 0, 4)])
    assert (scope.kind, scope.index, scope.flag) == ("rows", (0,), True)
    assert scope.blocks == ((1, 2, 0, 2), (1, 2, 3, 4))  # not the spacer cell


def test_a_column_split_by_a_title_row_is_a_column():
    (scope,) = scopes(two_groups(), [(1, 3, 3, 4), (4, 5, 3, 4)])
    assert (scope.kind, scope.index, scope.flag) == ("columns", (1,), False)


def test_a_column_with_its_head_cell_and_the_title_cell_in_between():
    (scope,) = scopes(two_groups(), [(0, 5, 1, 2)])
    assert (scope.kind, scope.index, scope.flag) == ("columns", (0,), True)
    assert scope.blocks == ((0, 3, 1, 2), (4, 5, 1, 2))  # not the title cell


def test_a_head_row_is_a_level_and_its_corner_a_cell():
    levels, cells = scopes(two_groups(), [(0, 1, 0, 4)])
    assert (levels.kind, levels.index) == ("levels", (0,))
    assert (cells.kind, cells.blocks) == ("cells", ((0, 1, 0, 1),))


def test_a_partial_block_is_cells():
    (scope,) = scopes(two_groups(), [(1, 3, 1, 2)])
    assert (scope.kind, scope.blocks) == ("cells", ((1, 3, 1, 2),))


def test_a_block_outside_the_grid_is_refused():
    with pytest.raises(ValueError, match="outside the grid"):
        scopes(two_groups(), [(0, 9, 0, 1)])


# clients -----------------------------------------------------------------------------


class Recorder(TableClient):
    """A client that records its calls; `refuse` names the scopes it lacks."""

    def __init__(self, refuse=()):
        super().__init__()
        self.calls, self.refuse = [], set(refuse)

    def _call(self, name, *args, **props):
        if name in self.refuse:
            raise Unsupported(f"no {name}")
        self.calls.append((name, *args, props))
        return self

    def set_data(self, table):
        return self._call("set_data")

    def merge(self, block):
        return self._call("merge", block)

    def style_rows(self, rows, labels, **props):
        return self._call("style_rows", rows, labels, **props)

    def style_columns(self, columns, header, **props):
        return self._call("style_columns", columns, header, **props)

    def style_levels(self, levels, **props):
        return self._call("style_levels", levels, **props)

    def style_cells(self, blocks, **props):
        return self._call("style_cells", blocks, **props)


def test_a_full_row_block_reaches_style_rows():
    client = Recorder()
    client.node = two_groups()
    client.style([(1, 2, 0, 4)], background="#ff0000ff")
    assert client.calls == [("style_rows", (0,), True, {"background": "#ff0000ff"})]


def test_a_split_full_column_block_reaches_style_columns():
    client = Recorder()
    client.node = two_groups()
    client.style([(1, 3, 3, 4), (4, 5, 3, 4)], bold=True)
    assert client.calls == [("style_columns", (1,), False, {"bold": True})]


def test_a_partial_block_without_style_cells_is_a_problem():
    client = Recorder(refuse={"style_cells"})
    client.node = two_groups()
    client.style([(1, 3, 1, 2)], italic=True)
    assert client.calls == []
    (problem,) = client.problems
    assert "italic=True" in problem
    assert "(1, 3, 1, 2)" in problem


def test_a_refused_row_falls_back_to_the_same_cells():
    client = Recorder(refuse={"style_rows"})
    client.node = two_groups()
    client.style([(1, 2, 0, 4)], color="#0000ffff")
    # the row's cells without the spacer cell, never more than the selection
    assert client.calls == [
        ("style_cells", ((1, 2, 0, 2), (1, 2, 3, 4)), {"color": "#0000ffff"})
    ]
    assert client.problems == []


def test_strict_raises_on_the_first_problem():
    client = Recorder(refuse={"style_cells"})
    client.node = two_groups()
    with pytest.raises(ValueError, match="cannot set"):
        client.style([(1, 2, 1, 2)], strict=True, bold=True)


def test_writing_a_table_sends_data_spans_and_styles():
    client = Recorder.from_table(emissions_table())
    assert client.calls[0] == ("set_data", {})
    merges = [call[1] for call in client.calls if call[0] == "merge"]
    assert merges == [(0, 1, 1, 3), (2, 3, 0, 3)]  # the year, the title
    background = [c for c in client.calls if "background" in c[-1]]
    assert background == [("style_cells", ((3, 4, 2, 3),), {"background": "#ffeeccff"})]
    assert client.problems == ["table emissions: not read: CellEllipse"]


def test_writing_to_a_client_that_lacks_everything_lists_problems():
    problems = write_table(emissions_table(), TableClient())
    assert problems[0].startswith("table emissions: TableClient cannot set the data")
    assert any("cannot merge (0, 1, 1, 3)" in p for p in problems)


def test_write_figure_writes_tables_and_reports_a_target_without_them():
    figure = ir.Figure(charts=(), tables=(emissions_table(),))
    problems = write_figure(figure, Target())
    assert problems[0] == "table emissions: Target cannot show tables"

    class Shown(TableTarget):
        def table(self, table):
            self.shown = table
            return self

    target = Shown()
    assert write_figure(figure, target) == ["table emissions: not read: CellEllipse"]
    assert target.shown is figure.tables[0]


def test_a_plain_table_sends_no_styles():
    # every style field at its default: no style call, no problem
    client = Recorder(refuse={"style_cells"}).table(two_groups())
    assert [call[0] for call in client.calls] == ["set_data", "merge"]
    assert client.problems == []


def test_a_format_on_whole_rows_reaches_style_rows():
    table = two_groups()
    r0 = table.bodies[0].rows[0]
    cells = (r0.cells[0], *(ir.Cell(c.text, format="{x:.1f}") for c in r0.cells[1:]))
    cells = (*cells[:2], r0.cells[2], cells[3])  # the spacer cell keeps no format
    first = ir.Body(rows=(ir.Row(cells, key="r0"), table.bodies[0].rows[1]))
    table = ir.Table(
        colspecs=table.colspecs,
        head=table.head,
        bodies=(first, table.bodies[1]),
        row_head_columns=1,
    )
    client = Recorder().table(table)
    styles = [call for call in client.calls if call[0].startswith("style")]
    assert styles == [("style_rows", (0,), False, {"format": "{x:.1f}"})]


class Counting(Recorder):
    """A client that counts the cells it leaves out instead of listing problems."""

    def problem(self, blocks, name, value, error):
        self.left_out = getattr(self, "left_out", 0) + sum(
            (r1 - r0) * (c1 - c0) for r0, r1, c0, c1 in blocks
        )


def test_a_client_words_its_own_problems():
    client = Counting(refuse={"style_cells"})
    client.node = two_groups()
    client.style([(1, 3, 1, 2), (4, 5, 3, 4)], italic=True)
    assert client.problems == []
    assert client.left_out == 3


class LabelsOnly(Recorder):
    """A client that styles label cells but no data cells."""

    def style_cells(self, blocks, **props):
        taken = tuple(b for b in blocks if b[3] <= 1)
        self.calls.append(("style_cells", taken, props))
        raise Unsupported("labels only", blocks=[b for b in blocks if b[3] > 1])


def test_style_cells_can_leave_out_some_blocks():
    client = LabelsOnly(refuse={"style_rows", "style_columns"})
    client.node = two_groups()
    client.style([(1, 2, 0, 1), (2, 3, 1, 2)], bold=True)  # a label, a value
    assert client.calls == [("style_cells", ((1, 2, 0, 1),), {"bold": True})]
    (problem,) = client.problems
    assert problem.startswith("cannot set bold=True on [(2, 3, 1, 2)]")


def test_style_cells_that_take_all_blocks_report_nothing():
    class All(Recorder):
        def style_cells(self, blocks, **props):
            raise Unsupported("took all", blocks=())

    client = All()
    client.node = two_groups()
    client.style([(1, 2, 1, 2)], bold=True)
    assert client.problems == []
