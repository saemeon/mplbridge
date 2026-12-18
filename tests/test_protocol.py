"""The protocol: `__crawl__` on containers and artists, and filters."""

import numpy as np
from boxlib import add_unit, boxplot
from conftest import small_figure
from matplotlib.lines import Line2D

from chartbridge import ir
from chartbridge.read import read_axes, read_figure

DATA = [[1.0, 2.0, 3.0, 4.0, 5.0, 20.0], [2.0, 3.0, 3.5, 4.0, 6.0]]


def boxes():
    fig, ax = small_figure()
    boxplot(ax, DATA, positions=[1, 2])
    return fig


def test_read_boxes_through_a_container():
    chart = read_axes(boxes().axes[0])
    (box,) = chart.marks  # the lines of the boxes are not read again
    assert isinstance(box, ir.Box)
    assert box.median == (3.5, 3.5)
    assert box.q1 == (2.25, 3.0)  # numpy's linear quantiles, by hand
    assert box.upperfence == (5.0, 4.0)  # 6 lies beyond q3 + 1.5 * (q3 - q1) = 5.5
    assert box.outliers == ((20.0,), (6.0,))
    assert chart.unread == ()


def test_boxes_round_trip(round_trip):
    assert round_trip(boxes()) == []


def test_boxes_plotly(to_plotly):
    box, points = to_plotly(boxes())["data"]
    assert box["type"] == "box"
    assert box["median"] == [3.5, 3.5]
    assert (points["x"], points["y"]) == ([1.0, 2.0], [20.0, 6.0])


class Marked(Line2D):
    """A line that says what it is."""

    def __crawl__(self, x, y):
        return ir.Rule(x=0.0, x2=1.0, y=0.5, y2=0.5, xref="axes")


class Wrong(Line2D):
    def __crawl__(self, x, y):
        return "a line"


def test_artist_crawl():
    _fig, ax = small_figure()
    ax.add_line(Marked([0, 1], [0.5, 0.5]))
    ax.plot([0, 1], [0, 1])
    rule, line = read_axes(ax).marks
    assert isinstance(rule, ir.Rule)
    assert isinstance(line, ir.Line)


def test_crawl_that_gives_no_mark_is_unread():
    _fig, ax = small_figure()
    ax.add_line(Wrong([0, 1], [0, 1]))
    chart = read_axes(ax)
    assert chart.marks == ()
    assert chart.unread == ("Wrong.__crawl__ gave str, not a mark",)


def test_filters_run_in_order():
    fig = boxes()
    fig.axes[0].boxlib_unit = "CHF"

    def shout(ax, chart):
        return ir.Chart(
            **{
                **chart.__dict__,
                "y": ir.Axis(**{**chart.y.__dict__, "label": chart.y.label.upper()}),
            }
        )

    chart = read_axes(fig.axes[0], filters=[add_unit, shout])
    assert chart.y.label == "CHF"
    (chart,) = read_figure(fig, filters=[add_unit]).charts
    assert chart.y.label == "CHF"
    assert np.isclose(chart.marks[0].median[0], 3.5)
