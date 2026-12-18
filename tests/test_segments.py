"""Lines and boxes drawn as collections, and lines without ends."""

import datetime

from conftest import small_figure
from matplotlib.figure import Figure

from chartbridge import ir
from chartbridge.read import read_axes


def lines():
    fig, ax = small_figure()
    ax.vlines([1, 2, 3], 0, [2, 3, 1], colors=["red", "blue", "red"], label="v")
    ax.hlines(1.5, 0.5, 3.5, linestyles="dashed", linewidth=2)
    return fig


def test_read_vlines_and_hlines():
    chart = read_axes(lines().axes[0])
    assert all(isinstance(m, ir.Rule) for m in chart.marks)
    first, second, _third, across = chart.marks
    assert (first.x, first.x2, first.y, first.y2) == (1.0, 1.0, 0.0, 2.0)
    assert (first.label, second.label) == ("v", None)  # once in the legend
    assert second.color == "#0000ffff"
    assert (across.x, across.x2, across.y, across.dash) == (0.5, 3.5, 1.5, "dashed")
    assert chart.unread == ()


def test_vlines_and_hlines_round_trip(stable_replay):
    _chart, problems = stable_replay(lines())
    assert problems == []


def test_vlines_on_dates():
    _fig, ax = small_figure()
    days = [datetime.datetime(2024, 1, d) for d in (1, 2)]
    ax.vlines(days, 0, 1)
    first, _second = read_axes(ax).marks
    assert first.x == first.x2 == days[0]


def bars():
    fig, ax = small_figure()
    ax.broken_barh([(1, 2), (4, 1)], (0, 1), facecolors="tab:green", label="busy")
    return fig


def test_read_broken_barh():
    chart = read_axes(bars().axes[0])
    first, second = chart.marks
    assert isinstance(first, ir.Rect)
    assert (first.x, first.x2, first.y, first.y2) == (1.0, 3.0, 0.0, 1.0)
    assert (second.x, second.x2) == (4.0, 5.0)
    assert (first.label, second.label) == ("busy", None)


def test_broken_barh_round_trip(stable_replay):
    _chart, problems = stable_replay(bars())
    assert problems == []


def test_read_axline():
    ax = Figure().add_subplot()
    ax.set_xlim(0, 4)
    ax.set_ylim(0, 10)
    ax.axline((1, 1), slope=2, color="red")
    ax.axline((2, 0), (2, 1))  # vertical
    ax.axline((0, 3), slope=0)  # horizontal
    sloped, vertical, flat = read_axes(ax).marks
    # y = 2x - 1 leaves the view at the bottom: it starts at y = 0, x = 0.5
    assert (sloped.x, sloped.x2, sloped.y, sloped.y2) == (0.5, 4.0, 0.0, 7.0)
    # straight across the plot, as axvline and axhline
    assert (vertical.x, vertical.y, vertical.y2, vertical.yref) == (2.0, 0, 1, "axes")
    assert (flat.x, flat.x2, flat.xref, flat.y, flat.y2) == (0, 1, "axes", 3.0, 3.0)


def test_sloped_axline_is_clipped_to_the_view_in_x_and_y():
    ax = Figure().add_subplot()
    ax.set_xlim(0, 4)
    ax.set_ylim(0, 4)
    ax.axline((0, 0), slope=2)  # leaves through the top at x = 2
    ax.axline((0, -10), slope=-1)  # misses the view: nothing drawn there
    ax.set_ylim(4, 0)  # inverted: the same segment
    (rule,) = read_axes(ax).marks
    assert (rule.x, rule.y, rule.x2, rule.y2) == (0.0, 0.0, 2.0, 4.0)


def test_axline_in_axes_fractions_is_unread():
    ax = Figure().add_subplot()
    ax.axline((0, 0), (1, 1), transform=ax.transAxes)
    assert read_axes(ax).unread == ("AxLine: an axline not in data coordinates",)


def test_guard_axline_transform_is_private_api():
    """The reader relies on `AxLine._transform` (private): fail loudly if it changes."""
    ax = Figure().add_subplot()
    assert ax.axline((0, 0), slope=1)._transform is ax.transData
    assert ax.axline((0, 0), (1, 1), transform=ax.transAxes)._transform is ax.transAxes


def test_vlines_plotly(to_plotly):
    shapes = to_plotly(lines())["layout"]["shapes"]
    assert len(shapes) == 4
    assert {k: shapes[0][k] for k in ("x0", "x1", "y0", "y1")} == {
        "x0": 1.0,
        "x1": 1.0,
        "y0": 0.0,
        "y1": 2.0,
    }
