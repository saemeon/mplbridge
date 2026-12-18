"""What an axis draws: grid lines, tick labels, a tick step and date formats."""

import datetime

import matplotlib.dates as mdates
import pytest
from conftest import small_figure
from matplotlib.ticker import MultipleLocator, NullFormatter

from chartbridge import ir
from chartbridge.clients.plotly_chart import PlotlyChart
from chartbridge.read import read_axes
from chartbridge.write import write

DAYS = [datetime.datetime(2024, 1, 1), datetime.datetime(2024, 6, 1)]


def y_grid():
    fig, ax = small_figure()
    ax.plot([0, 1], [0, 1])
    ax.yaxis.grid(True)
    return fig


def no_x_labels():
    fig, ax = small_figure()
    ax.plot([0, 1], [0, 1])
    ax.tick_params(axis="x", labelbottom=False)
    return fig


def twin_without_labels():
    fig, ax = small_figure()
    ax.plot([0, 1], [0, 1])
    twin = ax.twinx()
    twin.plot([0, 1], [5, 3], color="red")
    twin.tick_params(axis="y", labelright=False)
    return fig


def y_step():
    fig, ax = small_figure()
    ax.plot([0, 1], [0, 1])
    ax.yaxis.set_major_locator(MultipleLocator(0.25))
    return fig


def month_labels():
    fig, ax = small_figure()
    ax.plot(DAYS, [1, 2])
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    return fig


# grid ------------------------------------------------------------------------


def test_read_grid():
    chart = read_axes(y_grid().axes[0])
    assert (chart.x.grid, chart.y.grid) == (False, True)


def test_read_grid_of_axes_grid_on_x():
    _fig, ax = small_figure()
    ax.plot([0, 1], [0, 1])
    ax.grid(axis="x")
    chart = read_axes(ax)
    assert (chart.x.grid, chart.y.grid) == (True, False)


def test_grid_round_trip(round_trip):
    assert round_trip(y_grid()) == []


def test_grid_plotly(to_plotly):
    layout = to_plotly(y_grid())["layout"]
    assert layout["yaxis"]["showgrid"] is True
    # Plotly draws grid lines by default; an axis without them turns them off
    assert layout["xaxis"]["showgrid"] is False


# tick labels -------------------------------------------------------------------


def test_read_hidden_tick_labels():
    chart = read_axes(no_x_labels().axes[0])
    assert (chart.x.labels, chart.y.labels) == (False, True)


@pytest.mark.parametrize(
    "hide",
    [
        lambda ax: ax.yaxis.set_ticklabels([]),
        lambda ax: ax.yaxis.set_major_formatter(NullFormatter()),
        lambda ax: ax.yaxis.set_visible(False),
    ],
    ids=["empty labels", "NullFormatter", "hidden axis"],
)
def test_other_ways_to_hide_tick_labels(hide):
    _fig, ax = small_figure()
    ax.plot([0, 1], [0, 1])
    hide(ax)
    chart = read_axes(ax)
    assert (chart.x.labels, chart.y.labels) == (True, False)
    assert chart.unread == ()  # the formatter of no labels is no format


def test_axes_off_draws_no_labels_and_no_grid():
    _fig, ax = small_figure()
    ax.plot([0, 1], [0, 1])
    ax.grid(True)
    ax.axis("off")
    chart = read_axes(ax)
    assert [(a.grid, a.labels) for a in chart.axes] == [(False, False)] * 2


def test_read_hidden_tick_labels_of_a_twin():
    chart = read_axes(twin_without_labels().axes[0])
    assert [(a.id, a.labels) for a in chart.axes] == [
        ("x", True),
        ("y", True),
        ("y2", False),
    ]


def test_hidden_tick_labels_round_trip(round_trip):
    assert round_trip(no_x_labels()) == []


def test_hidden_tick_labels_of_a_twin_round_trip(round_trip):
    assert round_trip(twin_without_labels()) == []


def test_hidden_tick_labels_plotly(to_plotly):
    layout = to_plotly(no_x_labels())["layout"]
    assert layout["xaxis"]["showticklabels"] is False
    assert "showticklabels" not in layout.get("yaxis", {})


# tick step -----------------------------------------------------------------------


def test_read_tick_step():
    chart = read_axes(y_step().axes[0])
    assert (chart.x.tick_step, chart.y.tick_step) == (None, 0.25)
    assert chart.unread == ()


def test_offset_of_a_tick_step_is_unread():
    _fig, ax = small_figure()
    ax.plot([0, 1], [0, 1])
    ax.yaxis.set_major_locator(MultipleLocator(0.5, offset=0.25))
    chart = read_axes(ax)
    assert chart.y.tick_step == 0.5
    assert chart.unread == (
        "ticks of the y axis are offset by 0.25: read as multiples of the step",
    )


def test_tick_step_round_trip(round_trip):
    assert round_trip(y_step()) == []


def test_tick_step_plotly(to_plotly):
    axis = to_plotly(y_step())["layout"]["yaxis"]
    assert (axis["tick0"], axis["dtick"]) == (0, 0.25)


def test_plotly_refuses_a_tick_step_on_a_log_axis():
    chart = ir.Chart(
        axes=(ir.Axis("x", scale="log", tick_step=1.0), ir.Axis("y", "left")),
        marks=(ir.Line((1.0, 10.0), (0.0, 1.0)),),
    )
    problems = write(chart, PlotlyChart())
    assert problems == ["PlotlyChart cannot set a tick step on a log axis"]


# date formats --------------------------------------------------------------------


def test_read_date_format():
    chart = read_axes(month_labels().axes[0])
    assert chart.x.unit == "date"
    assert chart.x.format == "%Y-%m"


@pytest.mark.parametrize(
    "formatter",
    [None, mdates.ConciseDateFormatter(mdates.AutoDateLocator())],
    ids=["automatic", "concise"],
)
def test_automatic_date_formats_are_none(formatter):
    _fig, ax = small_figure()
    ax.plot(DAYS, [1, 2])
    if formatter is not None:
        ax.xaxis.set_major_formatter(formatter)
    assert read_axes(ax).x.format is None


def test_date_format_round_trip(round_trip):
    assert round_trip(month_labels()) == []


def test_date_format_plotly(to_plotly):
    axis = to_plotly(month_labels())["layout"]["xaxis"]
    assert axis["tickformat"] == "%Y-%m"
    assert "tickprefix" not in axis


def test_plotly_refuses_a_locale_date_format():
    _fig, ax = small_figure()
    ax.plot(DAYS, [1, 2])
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%x"))
    problems = write(read_axes(ax), PlotlyChart())
    assert problems == ["PlotlyChart cannot show dates like '%x' (%x)"]


def test_shown_tick_labels_of_a_twin_are_on_the_far_side():
    from chartbridge.clients.matplotlib_target import MatplotlibTarget

    target = MatplotlibTarget()
    target.line(ir.Line((0.0, 1.0), (5.0, 3.0), yaxis="y2"))
    target.set_yticklabels_visible(False, yaxis="y2")
    target.set_yticklabels_visible(True, yaxis="y2")
    (tick,) = target.twins["y2"].yaxis.get_major_ticks(1)
    assert (tick.label1.get_visible(), tick.label2.get_visible()) == (False, True)
