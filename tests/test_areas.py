"""Areas: fill_between and stackplot."""

import datetime

import numpy as np
from conftest import small_figure

from chartbridge import ir
from chartbridge.read import read_axes


def band():
    fig, ax = small_figure()
    ax.fill_between(
        [0, 1, 2, 3],
        [1.0, 0.5, 1.0, 0.0],
        [2.0, 3.0, 2.5, 1.0],
        alpha=0.4,
        label="range",
    )
    ax.plot([0, 1, 2, 3], [1.5, 1.8, 1.7, 0.5], color="black", label="middle")
    ax.legend()
    return fig


def stacked():
    fig, ax = small_figure()
    x = np.array(["2024-01-01", "2024-02-01", "2024-03-01"], dtype="datetime64[D]")
    ax.stackplot(x, [1.0, 2.0, 1.5], [0.5, 0.5, 1.0], labels=["coal", "gas"])
    ax.legend(loc="upper left")
    return fig


def test_read_band():
    chart = read_axes(band().axes[0])
    area, line = chart.marks
    assert isinstance(area, ir.Area)
    assert area.x == (0.0, 1.0, 2.0, 3.0)
    assert area.bottom == (1.0, 0.5, 1.0, 0.0)
    assert area.height == (1.0, 2.5, 1.5, 1.0)
    assert area.color == "#1f77b466"  # alpha 0.4 = 102/255
    assert area.label == "range"
    assert isinstance(line, ir.Line)


def test_band_round_trip(round_trip):
    assert round_trip(band()) == []


def test_band_plotly(to_plotly):
    edge, area, _line = to_plotly(band())["data"]
    assert edge["y"] == [1.0, 0.5, 1.0, 0.0]
    assert edge["showlegend"] is False
    assert area["fill"] == "tonexty"
    assert area["y"] == [2.0, 3.0, 2.5, 1.0]
    assert area["fillcolor"] == "rgba(31, 119, 180, 0.4)"


def test_read_stackplot_on_dates():
    chart = read_axes(stacked().axes[0])
    (group,) = chart.marks
    assert group.kind == "stack"
    coal, gas = group.marks
    assert coal.x[0] == datetime.datetime(2024, 1, 1)
    assert gas.bottom == (1.0, 2.0, 1.5)
    assert gas.height == (0.5, 0.5, 1.0)


def test_stackplot_round_trip(round_trip):
    assert round_trip(stacked()) == []


def test_stackplot_plotly(to_plotly):
    coal, gas = to_plotly(stacked())["data"]
    assert coal["stackgroup"] == gas["stackgroup"]
    assert gas["y"] == [0.5, 0.5, 1.0]
    assert coal["x"][0] == "2024-01-01T00:00:00"


def test_step_post_area(round_trip):
    fig, ax = small_figure()
    ax.fill_between([0, 1, 2], [0, 0, 0], [1.0, 3.0, 2.0], step="post")
    (area,) = read_axes(ax).marks
    assert area.interpolate == "step-after"
    assert area.x == (0.0, 1.0, 2.0)
    assert area.height == (1.0, 3.0, 2.0)
    assert round_trip(fig) == []


def test_area_edge_lines_are_dropped():
    """pandas' plot.area draws an unlabelled line along each top edge."""
    _fig, ax = small_figure()
    ax.fill_between([0, 1, 2], [0, 0, 0], [1.0, 2.0, 1.0], color="#ff7f0e", label="a")
    ax.plot([0, 1, 2], [1.0, 2.0, 1.0], color="#ff7f0e", label="_nolegend_")
    chart = read_axes(ax)
    assert [type(m) for m in chart.marks] == [ir.Area]


def test_unrelated_areas_are_no_stack():
    _fig, ax = small_figure()
    ax.fill_between([0, 1], [0, 0], [1.0, 2.0])
    ax.fill_between([0, 1], [0.5, 0.5], [2.0, 3.0])
    assert [type(m) for m in read_axes(ax).marks] == [ir.Area, ir.Area]


def test_guard_fill_between_step_is_private_api():
    """The reader relies on `FillBetweenPolyCollection._step` (private)."""
    _fig, ax = small_figure()
    assert ax.fill_between([0, 1], [0, 0], [1, 1], step="post")._step == "post"
    assert ax.fill_between([0, 1], [0, 0], [1, 1])._step is None


def test_fill_betweenx_is_a_horizontal_area(round_trip):
    fig, ax = small_figure()
    ax.fill_betweenx([0, 1, 2], [1, 2, 1], [3, 3, 4], color="green", alpha=0.5)
    chart = read_axes(ax)
    (area,) = chart.marks
    assert area.orient == "horizontal"
    assert area.x == (0.0, 1.0, 2.0)  # positions on the y axis
    assert area.bottom == (1.0, 2.0, 1.0)
    assert area.height == (2.0, 1.0, 3.0)
    assert chart.unread == ()
    assert round_trip(fig) == []


def test_plotly_refuses_a_horizontal_area():
    from chartbridge.clients.plotly_chart import PlotlyChart
    from chartbridge.write import write

    chart = ir.Chart(
        axes=(ir.Axis("x"), ir.Axis("y", "left")),
        marks=(ir.Area(x=(0, 1), height=(1, 1), bottom=(0, 0), orient="horizontal"),),
    )
    assert write(chart, PlotlyChart()) == ["PlotlyChart shows vertical areas only"]
