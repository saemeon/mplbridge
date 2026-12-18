"""Axis details: scale, inverted axes, number formats, tick names."""

import pytest
from conftest import small_figure
from matplotlib.figure import Figure
from matplotlib.ticker import FormatStrFormatter, FuncFormatter, PercentFormatter

from mplbridge import ir
from mplbridge.read import read_axes, read_figure


def log_inverted():
    fig, ax = small_figure()
    ax.plot([1, 10, 100], [3.0, 2.0, 1.0])
    ax.set_xscale("log")
    ax.set_xlim(1, 1000)
    ax.set_ylim(4, 0)  # inverted
    return fig


def formats():
    fig, ax = small_figure()
    ax.plot([0, 1, 2], [0.1, 0.25, 0.4])
    ax.xaxis.set_major_formatter(FormatStrFormatter("%.1f"))
    ax.yaxis.set_major_formatter(PercentFormatter(xmax=1, decimals=0))
    return fig


def named_ticks():
    fig, ax = small_figure()
    ax.barh([0, 1, 2], [3.0, 1.0, 2.0])
    ax.set_yticks([0, 1, 2], ["low", "middle", "high"])
    return fig


def test_read_log_and_inverted():
    chart = read_axes(log_inverted().axes[0])
    assert chart.x.scale == "log"
    assert chart.x.limits == (1.0, 1000.0)
    assert chart.y.limits == (4.0, 0.0)  # the higher value at the bottom


def test_log_and_inverted_round_trip(round_trip):
    assert round_trip(log_inverted()) == []


def test_log_and_inverted_plotly(to_plotly):
    layout = to_plotly(log_inverted())["layout"]
    assert layout["xaxis"]["type"] == "log"
    assert layout["xaxis"]["range"] == [0.0, 3.0]  # exponents of 1 and 1000
    assert layout["yaxis"]["range"] == [4.0, 0.0]


@pytest.mark.parametrize(
    ("formatter", "expected"),
    [
        (FormatStrFormatter("%.1f"), "{x:.1f}"),
        (FormatStrFormatter("%d"), "{x:d}"),
        ("{x:,.2f}", "{x:,.2f}"),
        (PercentFormatter(xmax=1, decimals=0), "{x:.0%}"),
        (PercentFormatter(xmax=100, decimals=1), "{x:.1f}%"),
    ],
)
def test_read_number_formats(formatter, expected):
    _fig, ax = small_figure()
    ax.plot([0, 1], [0, 1])
    ax.yaxis.set_major_formatter(formatter)
    assert read_axes(ax).y.format == expected


def test_formats_round_trip(round_trip):
    assert round_trip(formats()) == []


def test_formats_plotly(to_plotly):
    layout = to_plotly(formats())["layout"]
    assert layout["xaxis"]["tickformat"] == ".1f"
    assert layout["yaxis"]["tickformat"] == ".0%"


def test_percent_suffix_plotly():
    from mplbridge.clients.plotly_chart import _tickformat

    expected = {"tickformat": ".1f", "ticksuffix": "%"}
    assert _tickformat("{x:.1f}%") == expected


def test_other_formatters_are_unread():
    _fig, ax = small_figure()
    ax.plot([0, 1], [0, 1])
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"<{v}>"))
    chart = read_axes(ax)
    assert chart.y.format is None
    assert chart.unread == ("tick labels of the y axis by FuncFormatter",)


def named_ticks_between_marks():
    # bars on 0 and 2 only: the name at 1 stands between them
    fig, ax = small_figure()
    ax.barh([0, 2], [3.0, 2.0])
    ax.set_yticks([0, 1, 2], ["low", "middle", "high"])
    return fig


def test_read_named_ticks():
    chart = read_axes(named_ticks_between_marks().axes[0])
    assert chart.y.unit == "number"
    assert chart.y.ticks == (0.0, 1.0, 2.0)
    assert chart.y.tick_labels == ("low", "middle", "high")
    assert chart.x.ticks == ()


def test_names_at_the_bar_positions_are_a_category_axis():
    chart = read_axes(named_ticks().axes[0])
    assert chart.y.unit == "category"
    assert chart.y.categories == ("low", "middle", "high")
    assert (chart.y.ticks, chart.y.tick_labels, chart.y.format) == ((), (), None)
    (bar,) = chart.marks
    assert bar.x == ("low", "middle", "high")
    assert bar.height == (3.0, 1.0, 2.0)
    assert chart.x.unit == "number"


def test_names_from_one_count_from_the_first_tick(round_trip):
    fig, ax = small_figure()
    ax.bar([1, 2, 3], [3.0, 1.0, 2.0])
    ax.set_xticks([1, 2, 3], ["a", "b", "c"])
    low, high = ax.get_xlim()
    chart = read_axes(ax)
    assert chart.x.unit == "category"
    assert chart.x.limits == pytest.approx((low - 1, high - 1))
    assert chart.marks[0].x == ("a", "b", "c")
    assert round_trip(fig) == []


def test_a_line_out_of_order_keeps_the_tick_order(round_trip):
    # matplotlib places names in the order it first sees them: the target
    # must give the category order before it draws the line
    fig, ax = small_figure()
    ax.plot([2, 0, 1], [1.0, 3.0, 2.0], marker="o")
    ax.set_xticks([0, 1, 2], ["a", "b", "c"])
    chart = read_axes(ax)
    assert chart.x.categories == ("a", "b", "c")
    assert chart.marks[0].x == ("c", "a", "b")
    assert round_trip(fig) == []


@pytest.mark.parametrize(
    ("ticks", "labels", "positions"),
    [
        ([0, 1, 2], ["a", "b", "c"], [0, 2]),  # a named tick between the marks
        ([0, 0.5, 1], ["a", "b", "c"], [0, 0.5, 1]),  # not one apart
        ([0, 2, 4], ["a", "b", "c"], [0, 2, 4]),  # two apart
        ([0, 1, 2], ["2020", "2021", "2022"], [0, 1, 2]),  # names that are numbers
        ([0, 1], ["a", "b"], [0, 1, 2]),  # a mark off the ticks
    ],
)
def test_names_that_do_not_sit_on_the_marks_stay_a_number_axis(
    ticks, labels, positions
):
    _fig, ax = small_figure()
    ax.bar(positions, [1.0] * len(positions), width=0.3)
    ax.set_xticks(ticks, labels)
    chart = read_axes(ax)
    assert chart.x.unit == "number"
    assert chart.x.tick_labels == tuple(labels)
    assert chart.marks[0].x == tuple(float(p) for p in positions)


def test_a_text_on_the_axis_keeps_it_a_number_axis():
    _fig, ax = small_figure()
    ax.bar([0, 1], [1.0, 2.0])
    ax.text(0.5, 1.5, "note")
    ax.set_xticks([0, 1], ["a", "b"])
    assert read_axes(ax).x.unit == "number"


def test_ticks_that_show_their_values_are_not_names():
    _fig, ax = small_figure()
    ax.plot([0, 2], [0, 2])
    ax.set_yticks([0, 1, 2])
    assert read_axes(ax).y.ticks == ()


def test_named_ticks_round_trip(round_trip):
    assert round_trip(named_ticks()) == []
    assert round_trip(named_ticks_between_marks()) == []


def test_named_ticks_plotly(to_plotly):
    axis = to_plotly(named_ticks_between_marks())["layout"]["yaxis"]
    assert axis["tickvals"] == [0.0, 1.0, 2.0]
    assert axis["ticktext"] == ["low", "middle", "high"]


@pytest.mark.parametrize(
    ("formatter", "expected"),
    [
        # fractions shown as numbers: 0.012 shows "1.2", next to a "%" label
        (PercentFormatter(xmax=1, decimals=1, symbol=""), ("{x:.1f}", 100.0, False)),
        # per mille as numbers: 25 shows "2.5"
        (PercentFormatter(xmax=1000, decimals=0, symbol=""), ("{x:.0f}", 0.1, False)),
        (PercentFormatter(xmax=1, decimals=None), ("{x:.0%}", 1.0, True)),
        (
            PercentFormatter(xmax=100, decimals=2, symbol=" pc"),
            ("{x:.2f} pc", 1.0, False),
        ),
        (FormatStrFormatter("CHF %.2f"), ("CHF {x:.2f}", 1.0, False)),
        (FormatStrFormatter("%d%%"), ("{x:d}%", 1.0, False)),
    ],
)
def test_read_scaled_and_automatic_formats(formatter, expected):
    _fig, ax = small_figure()
    ax.plot([0, 1], [0, 1])
    ax.yaxis.set_major_formatter(formatter)
    y = read_axes(ax).y
    assert (y.format, y.format_factor, y.format_auto) == expected


@pytest.mark.parametrize(
    "formatter",
    [
        PercentFormatter(xmax=1, decimals=1, symbol=""),
        PercentFormatter(xmax=1000, decimals=0, symbol=""),
        PercentFormatter(xmax=1, decimals=None),
    ],
)
def test_scaled_and_automatic_formats_round_trip(round_trip, formatter):
    fig, ax = small_figure()
    ax.plot([0, 1], [0.01, 0.03])
    ax.yaxis.set_major_formatter(formatter)
    assert round_trip(fig) == []


def test_automatic_decimals_follow_the_view_in_the_replay():
    from mplbridge.clients.matplotlib_target import MatplotlibTarget
    from mplbridge.write import write

    _fig, ax = small_figure()
    ax.plot([0, 1], [0.01, 0.03])
    ax.yaxis.set_major_formatter(PercentFormatter(xmax=1))
    target = MatplotlibTarget()
    write(read_axes(ax), target)
    formatter = target.ax.yaxis.get_major_formatter()
    assert isinstance(formatter, PercentFormatter)
    assert formatter.decimals is None


def test_plotly_refuses_a_format_factor():
    from mplbridge.clients.plotly_chart import PlotlyChart
    from mplbridge.write import write

    _fig, ax = small_figure()
    ax.plot([0, 1], [0.01, 0.03])
    ax.yaxis.set_major_formatter(PercentFormatter(xmax=1, decimals=1, symbol=""))
    problems = write(read_axes(ax), PlotlyChart())
    assert problems == ["PlotlyChart cannot scale tick labels by 100"]


def test_charts_know_their_cells_of_the_subplot_grid():
    fig = Figure(figsize=(6, 4))
    grid = fig.add_gridspec(2, 3)
    fig.add_subplot(grid[0, :2])
    fig.add_subplot(grid[:, 2])
    fig.add_axes((0.1, 0.1, 0.2, 0.2))  # off the grid
    fig.add_subplot(grid[1, 0].subgridspec(1, 2)[0, 1])  # on a nested grid
    charts = read_figure(fig).charts
    assert [(c.grid_position, c.grid_shape) for c in charts] == [
        ((0, 1, 0, 2), (2, 3)),
        ((0, 2, 2, 3), (2, 3)),
        (None, None),
        (None, None),
    ]
    assert ir.from_json(ir.to_json(charts[0])) == charts[0]
