"""Box plots drawn by `Axes.boxplot`, which leaves only plain artists."""

from conftest import small_figure

from chartbridge import ir
from chartbridge.read import read_axes

DATA = [[1, 2, 3, 4, 10], [2, 3, 4, 5, 6]]


def plain(**kwargs):
    fig, ax = small_figure()
    ax.boxplot(DATA, **kwargs)
    return fig


def test_read_boxplot():
    chart = read_axes(plain().axes[0])
    (box,) = chart.marks
    assert isinstance(box, ir.Box)
    assert box.x == (1.0, 2.0)
    # quartiles by hand: [1, 2, 3, 4, 10] -> 2, 3, 4; whiskers to 1 and 4 (10 > 4 + 3)
    assert (box.lowerfence, box.q1, box.median, box.q3, box.upperfence) == (
        (1.0, 2.0),
        (2.0, 3.0),
        (3.0, 4.0),
        (4.0, 5.0),
        (4.0, 6.0),
    )
    assert box.outliers == ((10.0,), ())
    assert (box.mean, box.color, box.orient) == ((), None, "vertical")
    assert chart.unread == ()


def test_read_filled_horizontal_boxplot_with_means():
    fig = plain(orientation="horizontal", patch_artist=True, showmeans=True)
    (box,) = read_axes(fig.axes[0]).marks
    assert box.orient == "horizontal"
    assert box.color == "#1f77b4ff"
    assert box.mean == (4.0, 4.0)


def test_boxplot_round_trip(round_trip):
    assert round_trip(plain()) == []


def test_filled_boxplot_round_trip(round_trip):
    assert round_trip(plain(patch_artist=True, showmeans=True)) == []


def test_lines_like_a_box_alone_stay_lines():
    _fig, ax = small_figure()
    ax.plot([0, 1, 1, 0, 0], [0, 0, 1, 1, 0])  # a closed square
    ax.plot([0.5, 0.5], [0, -1])  # and whiskers, but no median
    ax.plot([0.5, 0.5], [1, 2])
    marks = read_axes(ax).marks
    assert [type(m) for m in marks] == [ir.Line] * 3


def test_boxplot_plotly(to_plotly):
    trace = to_plotly(plain())["data"][0]
    assert trace["type"] == "box"
    assert trace["median"] == [3.0, 4.0]
