"""Twin axes, legend order and drawing order."""

import datetime

from conftest import small_figure

from chartbridge import ir
from chartbridge.read import read_axes, read_figure

DATES = [datetime.datetime(2024, month, 1) for month in (1, 2, 3)]


def twin():
    fig, ax = small_figure()
    ax.bar(DATES, [3.0, 4.0, 2.0], width=20, color="silver", label="volume")
    other = ax.twinx()
    other.plot(DATES, [0.5, 0.7, 0.6], color="red", label="rate")
    other.axhline(0.6, color="gray", linestyle=":")
    other.set_ylim(0, 1)
    other.set_ylabel("rate")
    lines = [*ax.get_legend_handles_labels()[0], *other.get_legend_handles_labels()[0]]
    ax.legend(lines[::-1], ["rate", "volume"])
    return fig


def drawn_out_of_order():
    fig, ax = small_figure()
    ax.plot([0, 1, 2], [1, 2, 1], color="black", label="line", zorder=0.5)
    ax.bar([0, 1, 2], [2, 1, 2], label="bars")
    ax.fill_between([0, 1, 2], [0.5, 0.5, 0.5], color="orange", label="area", zorder=3)
    ax.legend()
    return fig


def test_read_twin():
    fig = twin()
    (chart,) = read_figure(fig).charts
    y2 = chart.axis("y2")
    assert y2 is not None
    assert (y2.orient, y2.limits, y2.label) == ("right", (0.0, 1.0), "rate")
    bar, line, rule = chart.marks
    assert isinstance(bar, ir.Bar)
    assert bar.yaxis == "y"
    assert (line.yaxis, rule.yaxis) == ("y2", "y2")
    assert [e.label for e in chart.legends[0].entries] == ["rate", "volume"]


def test_twin_round_trip(round_trip):
    assert round_trip(twin()) == []


def test_twin_plotly(to_plotly):
    config = to_plotly(twin())
    bar, line = config["data"]
    assert "yaxis" not in bar
    assert line["yaxis"] == "y2"
    assert config["layout"]["yaxis2"]["overlaying"] == "y"
    assert config["layout"]["yaxis2"]["range"] == [0.0, 1.0]
    assert config["layout"]["shapes"][0]["yref"] == "y2"
    assert (line["legendrank"], bar["legendrank"]) == (1, 2)


def test_read_drawing_order():
    chart = read_axes(drawn_out_of_order().axes[0])
    kinds = [type(m).__name__ for m in chart.marks]
    assert kinds == ["Line", "Bar", "Area"]  # zorder 0.5, 1, 3
    assert [e.label for e in chart.legends[0].entries] == [
        "line",
        "area",
        "bars",
    ]  # containers come last


def test_drawing_order_round_trip(round_trip):
    assert round_trip(drawn_out_of_order()) == []


def test_drawing_order_plotly(to_plotly):
    traces = [t for t in to_plotly(drawn_out_of_order())["data"] if "name" in t]
    assert [t["name"] for t in traces] == ["line", "bars", "area"]
    assert [t["legendrank"] for t in traces] == [1, 3, 2]


def twin_x():
    fig, ax = small_figure()
    ax.plot([0, 1, 2], [1.0, 2.0, 1.5], label="level")
    other = ax.twiny()
    other.plot([10, 20, 30], [1.2, 1.8, 1.0], color="red", label="share")
    other.set_xlim(5, 35)
    other.set_xlabel("share")
    return fig


def test_read_twiny():
    (chart,) = read_figure(twin_x()).charts
    x2 = chart.axis("x2")
    assert x2 is not None
    assert (x2.orient, x2.limits, x2.label) == ("top", (5.0, 35.0), "share")
    level, share = chart.marks
    assert (level.xaxis, level.yaxis) == ("x", "y")
    assert (share.xaxis, share.yaxis) == ("x2", "y")
    assert share.x == (10.0, 20.0, 30.0)


def test_twiny_round_trip(round_trip):
    assert round_trip(twin_x()) == []


def test_twiny_plotly(to_plotly):
    config = to_plotly(twin_x())
    assert config["data"][1]["xaxis"] == "x2"
    axis = config["layout"]["xaxis2"]
    assert (axis["overlaying"], axis["side"], axis["range"]) == (
        "x",
        "top",
        [5.0, 35.0],
    )
