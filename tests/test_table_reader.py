"""Tables reach chartir through a library's `__crawl__`."""

from conftest import small_figure
from tablelib import add_caption, crawled_table, table

from chartbridge.read import read_axes, read_figure


def test_a_container_gives_a_table_and_its_axes_no_chart():
    fig, ax = small_figure()
    table(ax, ["a", "b"], ["2024", "2025"], [[1.0, 2.0], [3.0, 4.5]], shaded=(1, 1))
    figure = read_figure(fig)
    assert figure.charts == ()  # the Axes holds a table only
    assert figure.unread == ()
    (read,) = figure.tables
    assert read.row_head_columns == 1
    (body,) = read.bodies
    assert [row.key for row in body.rows] == ["a", "b"]
    last = body.rows[1].cells[2]
    assert (last.text, last.value) == ("4.5", 4.5)
    assert last.style.background == "#ffff00ff"


def test_layers_of_a_container_are_not_read_as_marks():
    fig, ax = small_figure()
    ax.plot([0, 1], [0, 1])
    table(ax, ["a"], ["x"], [[1.0]])
    figure = read_figure(fig)
    (chart,) = figure.charts  # the Axes has a line too: a chart and a table
    assert [type(m).__name__ for m in chart.marks] == ["Line"]  # no Rect for the shade
    assert "table" not in " ".join(chart.unread)
    assert len(figure.tables) == 1


def test_a_table_artist_with_crawl_keeps_its_gid_as_key():
    fig, ax = small_figure()
    ax.plot([0, 1], [0, 1])
    drawn = crawled_table(ax, [["1", "2"], ["3", "4"]])
    drawn.set_gid("prices")
    figure = read_figure(fig)
    (read,) = figure.tables
    assert read.key == "prices"
    assert [c.text for c in read.bodies[0].rows[1].cells] == ["3", "4"]
    assert figure.charts[0].unread == ()


def test_table_filters_get_the_tables_and_chart_filters_do_not():
    fig, ax = small_figure()
    table(ax, ["a"], ["x"], [[1.0]])
    ax.tablelib_caption = "Prices"
    seen = []

    def chart_filter(axes, chart):
        seen.append(type(chart).__name__)
        return chart

    figure = read_figure(fig, filters=[chart_filter], table_filters=[add_caption])
    assert seen == ["Chart"]
    assert figure.tables[0].caption[0].text == "Prices"


def test_read_axes_notes_a_table_it_does_not_return():
    _fig, ax = small_figure()
    table(ax, ["a"], ["x"], [[1.0]])
    chart = read_axes(ax)
    assert chart.unread == ("table (no key): read by read_figure",)


def test_a_plain_matplotlib_table_stays_unread():
    fig, ax = small_figure()
    ax.table(cellText=[["1"]], loc="center")
    figure = read_figure(fig)
    assert figure.tables == ()
    assert "table" in " ".join(figure.charts[0].unread)


def test_a_container_that_iterates_live_holds_layers_added_later():
    # the reader takes a container's artists when it reads, not when it is added
    from matplotlib.patches import Rectangle
    from tablelib import TableContainer

    class Live(TableContainer):
        def __iter__(self):
            return iter(self.live)

    fig, ax = small_figure()
    table(ax, ["a"], ["x"], [[1.0]])
    (old,) = ax.containers
    container = Live(list(old), old.labels, old.columns, old.values, old.shaded)
    container.live = list(old)
    ax.containers[0] = container
    later = ax.add_patch(Rectangle((0.1, 0.1), 0.1, 0.1))
    container.live.append(later)
    figure = read_figure(fig)
    assert figure.charts == ()
    assert len(figure.tables) == 1


def test_table_values_from_numpy_and_pandas_become_json_values():
    import datetime
    import json

    import numpy as np
    import pandas as pd
    from matplotlib.container import Container
    from matplotlib.patches import Rectangle

    from chartbridge import ir

    class Crawled(Container):
        def __crawl__(self, x, y):
            return table

    cells = (
        ir.Cell("3", np.int64(3)),
        ir.Cell("", float("nan")),
        ir.Cell("", pd.NA),
        ir.Cell("", pd.NaT),
        ir.Cell("", pd.Timestamp("2025-01-01")),
        ir.Cell("", np.datetime64("2025-02-01")),
        ir.Cell("", np.float32(0.5)),
    )
    table = ir.Table(
        colspecs=(
            ir.ColSpec(key=pd.Period("2025Q1", "Q")),
            *(ir.ColSpec(key=np.int64(i)) for i in range(6)),
        ),
        bodies=(ir.Body(rows=(ir.Row(cells, key=(np.int64(1), "a")),)),),
    )
    fig, ax = small_figure()
    ax.set_axis_off()
    ax.add_container(Crawled([ax.add_patch(Rectangle((0, 0), 1, 1))]))
    (read,) = read_figure(fig).tables
    values = [cell.value for cell in read.bodies[0].rows[0].cells]
    assert values == [
        3,
        None,
        None,
        None,
        datetime.datetime(2025, 1, 1),
        datetime.datetime(2025, 2, 1),
        0.5,
    ]
    assert [type(v) for v in values[:1]] == [int]
    assert read.colspecs[0].key == "2025Q1"
    assert read.colspecs[0].start == datetime.datetime(2025, 1, 1)
    assert read.bodies[0].rows[0].key == (1, "a")
    assert ir.from_dict(ir.to_dict(read)) == read  # JSON round trip, equal node
    json.dumps(ir.to_dict(read))  # numpy scalars would raise a TypeError
