"""The drawn grid, cell blocks, style scopes and table clients."""

import ast
import dataclasses
import random

import pytest
from test_table_node import emissions_table

from mplbridge import ir
from mplbridge.client import TableClient, TableTarget, Target, Unsupported
from mplbridge.table import Track, grid, layers, ranges, rects, scopes, uniform
from mplbridge.write import write_figure, write_table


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
    assert (scope.kind, scope.index, scope.labels) == ("rows", (0,), True)
    assert scope.blocks == ((1, 2, 0, 2), (1, 2, 3, 4))  # not the spacer cell


def test_a_column_split_by_a_title_row_is_a_column():
    (scope,) = scopes(two_groups(), [(1, 3, 3, 4), (4, 5, 3, 4)])
    assert (scope.kind, scope.index, scope.header) == ("columns", (1,), False)


def test_a_column_with_its_head_cell_and_a_part_of_the_title_in_between():
    column, partial = scopes(two_groups(), [(0, 5, 1, 2)])
    assert (column.kind, column.index, column.header) == ("columns", (0,), True)
    assert column.blocks == ((0, 3, 1, 2), (4, 5, 1, 2))
    # the title spans the whole row: one position of it is part of a merged cell
    assert (partial.kind, partial.blocks) == ("partial", ((3, 4, 1, 2),))


def test_selected_title_cells_of_a_column_are_not_lost():
    # the review's case: the whole title cell (3, 0..4) and data column A
    column, cells = scopes(two_groups(), [(3, 4, 0, 4), (1, 3, 1, 2), (4, 5, 1, 2)])
    assert (column.kind, column.index, column.header) == ("columns", (0,), False)
    assert (cells.kind, cells.blocks) == ("cells", ((3, 4, 0, 2), (3, 4, 3, 4)))


def test_a_head_cell_that_spans_past_the_selection_is_partial():
    # "2024" spans columns 1 and 2 of the emissions table; the selection has column 1
    column, cells, partial = scopes(emissions_table(), [(0, 6, 1, 2)])
    assert (column.kind, column.index, column.header) == ("columns", (0,), False)
    assert column.blocks == ((3, 5, 1, 2),)  # row 5 is a spacer row
    assert (cells.kind, cells.blocks) == ("cells", ((1, 2, 1, 2),))  # "Q1"
    # "2024" and the title span past column 1
    assert (partial.kind, partial.blocks) == ("partial", ((0, 1, 1, 2), (2, 3, 1, 2)))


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


def test_every_selected_cell_reaches_one_scope_and_no_scope_widens():
    # a property test over random selections, against a count by hand of positions
    rng = random.Random(0)
    for table in (two_groups(), emissions_table()):
        drawn = grid(table)
        n_rows, n_cols = drawn.shape
        spacer_rows = drawn.where("rows", "empty")
        spacer_cols = drawn.where("cols", "empty")
        for _ in range(500):
            chosen = {
                (r, c)
                for r in range(n_rows)
                for c in range(n_cols)
                if rng.random() < 0.7
            }
            found = scopes(table, rects(chosen))
            covered = [pos for scope in found for pos in positions(scope.blocks)]
            assert len(covered) == len(set(covered))  # each in exactly one scope
            expected = {
                (r, c)
                for r, c in chosen
                if r not in spacer_rows and c not in spacer_cols
            }
            assert set(covered) == expected
            for scope in found:
                if scope.kind == "partial":
                    continue
                for pos in positions(scope.blocks):
                    r0, c0 = drawn.origin(*pos)
                    cell = drawn.cell(*pos)
                    whole = {
                        (r, c)
                        for r in range(r0, r0 + cell.rowspan)
                        for c in range(c0, c0 + cell.colspan)
                        if r not in spacer_rows and c not in spacer_cols
                    }
                    assert whole <= chosen  # a styled merged cell lies wholly inside


def positions(blocks):
    return [
        (r, c)
        for r0, r1, c0, c1 in blocks
        for r in range(r0, r1)
        for c in range(c0, c1)
    ]


def test_every_selected_cell_reaches_a_method_or_a_problem():
    rng = random.Random(1)
    table = emissions_table()
    drawn = grid(table)
    n_rows, n_cols = drawn.shape
    for refuse in ((), ("style_rows", "style_columns", "style_levels")):
        for _ in range(200):
            chosen = {
                (r, c)
                for r in range(n_rows)
                for c in range(n_cols)
                if rng.random() < 0.6 and r != 5  # row 5 is a spacer row
            }
            client = Recorder(refuse=refuse)
            client.node = table
            client.style(rects(chosen), bold=True)
            reached = []
            for call in client.calls:
                name, *args, _props = call
                if name == "style_cells":
                    reached += positions(args[0])
                else:
                    (scope,) = [
                        s
                        for s in scopes(table, rects(chosen))
                        if s.kind == name[6:] and s.index == args[0]
                    ]
                    reached += positions(scope.blocks)
            for problem in client.problems:
                reached += positions(
                    ast.literal_eval(problem.split(" on ")[1].split(":")[0])
                )
            assert sorted(reached) == sorted(chosen)


def test_write_table_keeps_the_problems_on_the_client():
    client = Recorder(refuse={"merge"})
    problems = write_table(emissions_table(), client)
    assert client.problems == problems
    assert "table emissions: not read: CellEllipse" in client.problems


# painter's order ---------------------------------------------------------------------


def crossed() -> ir.Table:
    """Three data rows and columns; column B red, crossed by row r1 in blue.

    Drawn rows: 0 head, 1-3 rows r0-r2. Drawn columns: 0 label, 1-3 A-C.
    """
    red, blue = (
        ir.CellStyle(background="#ff0000ff"),
        ir.CellStyle(background="#0000ffff"),
    )
    rows = []
    for r in range(3):
        cells = [ir.Cell(f"r{r}")]
        for c in range(3):
            style = blue if r == 1 else red if c == 1 else ir.CellStyle()
            cells.append(ir.Cell(str(r * 3 + c), style=style))
        rows.append(ir.Row(tuple(cells), key=f"r{r}"))
    table = ir.Table(
        colspecs=(ir.ColSpec(), *(ir.ColSpec(key=k) for k in "ABC")),
        head=(ir.Row(plain("", "A", "B", "C")),),
        bodies=(ir.Body(rows=tuple(rows)),),
        row_head_columns=1,
    )
    return table


class Layered(Recorder):
    layered = True


def test_a_crossed_column_comes_in_pieces_by_default():
    client = Recorder()
    client.write(crossed())
    assert client.calls[1:] == [
        ("style_cells", ((1, 2, 2, 3), (3, 4, 2, 3)), {"background": "#ff0000ff"}),
        ("style_rows", (1,), False, {"background": "#0000ffff"}),
    ]


def test_a_layered_client_gets_the_whole_column_then_the_row():
    client = Layered()
    client.write(crossed())
    assert client.calls[1:] == [
        ("style_columns", (1,), False, {"background": "#ff0000ff"}),
        ("style_rows", (1,), False, {"background": "#0000ffff"}),
    ]


def test_a_refused_layered_column_falls_back_to_its_own_cells_only():
    client = Layered(refuse={"style_columns"})
    client.write(crossed())
    assert client.calls[1:] == [
        ("style_rows", (1,), False, {"background": "#0000ffff"}),
        ("style_cells", ((1, 2, 2, 3), (3, 4, 2, 3)), {"background": "#ff0000ff"}),
    ]


class Painter(TableClient):
    """A client that paints backgrounds on the grid; a later call overwrites."""

    def set_data(self, table):
        self.drawn, self.painted = grid(table), {}
        return self

    def merge(self, block):
        return self

    def _paint_at(self, positions, props):
        ((name, value),) = props.items()
        if name != "background":
            return self
        for pos in positions:
            self.painted[pos] = value
        return self

    def _tracks(self, axis, region, index):
        tracks = self.drawn.rows if axis == "rows" else self.drawn.cols
        return [
            i for i, t in enumerate(tracks) if t.region == region and t.pos in index
        ]

    def style_rows(self, rows, labels, **props):
        cols = self.drawn.where("cols", "body", *(("label",) if labels else ()))
        found = [(r, c) for r in self._tracks("rows", "body", rows) for c in cols]
        return self._paint_at(found, props)

    def style_columns(self, columns, header, **props):
        rows = self.drawn.where("rows", "body", *(("header",) if header else ()))
        found = [(r, c) for c in self._tracks("cols", "body", columns) for r in rows]
        return self._paint_at(found, props)

    def style_levels(self, levels, **props):
        cols = self.drawn.where("cols", "body")
        found = [(r, c) for r in self._tracks("rows", "header", levels) for c in cols]
        return self._paint_at(found, props)

    def style_cells(self, blocks, **props):
        return self._paint_at(positions(blocks), props)


class LayeredPainter(Painter):
    layered = True


def restyled(table, rng):
    """Return a table whose cells have random backgrounds, off the spacers."""
    colours = (None, "#ff0000ff", "#0000ffff")

    def row(line):
        if line.spacer:
            return line
        cells = tuple(
            dataclasses.replace(
                cell, style=ir.CellStyle(background=rng.choice(colours))
            )
            for cell in line.cells
        )
        return dataclasses.replace(line, cells=cells)

    bodies = tuple(
        dataclasses.replace(
            body,
            rows=tuple(row(line) for line in body.rows),
            head=tuple(row(line) for line in body.head),
        )
        for body in table.bodies
    )
    found = dataclasses.replace(
        table, head=tuple(row(line) for line in table.head), bodies=bodies
    )
    return found


@pytest.mark.parametrize("client", [Painter, LayeredPainter])
def test_every_styled_cell_ends_with_its_own_value(client):
    # a property test over random styles: paint the calls in order, then compare
    rng = random.Random(2)
    for base in (two_groups(), emissions_table(), crossed()):
        for _ in range(300):
            table = restyled(base, rng)
            drawn = grid(table)
            painter = client()
            assert painter.write(table) == []
            spacer_rows = drawn.where("rows", "empty")
            spacer_cols = drawn.where("cols", "empty")
            n_rows, n_cols = drawn.shape
            expected = {
                (r, c): drawn.cell(r, c).style.background
                for r in range(n_rows)
                for c in range(n_cols)
                if drawn.cell(r, c).style.background is not None
                and r not in spacer_rows
                and c not in spacer_cols
            }
            assert painter.painted == expected


def test_layers_paint_columns_before_rows_and_cells():
    table = crossed()
    found = layers(table, ranges(table, "background"))
    assert [(value, scope.kind, scope.index) for value, scope in found] == [
        ("#ff0000ff", "columns", (1,)),
        ("#0000ffff", "rows", (1,)),
    ]
    # the column holds the crossed cell, painted over by the row
    assert found[0][1].blocks == ((1, 4, 2, 3),)
