"""Scatter and bubbles."""

from conftest import small_figure

from chartbridge import ir
from chartbridge.read import read_axes


def scatter():
    fig, ax = small_figure()
    ax.scatter([0.5, 1.0, 2.0], [1.0, 3.0, 2.0], marker="s", label="firms")
    ax.scatter(
        [1.5, 2.5], [2.0, 1.0], color="#d62728", alpha=0.5, marker="^", label="banks"
    )
    ax.legend()
    return fig


def bubbles():
    fig, ax = small_figure()
    ax.scatter(
        [1, 2, 3], [1.0, 2.0, 1.5], s=[20.0, 80.0, 200.0], c=["red", "blue", "red"]
    )
    return fig


def by_value():
    fig, ax = small_figure()
    ax.scatter(
        [1, 2, 3, 4], [1.0, 2.0, 1.5, 3.0], c=[0.1, 0.5, 0.9, 0.3], cmap="viridis"
    )
    return fig


def test_read_scatter():
    firms, banks = read_axes(scatter().axes[0]).marks
    assert isinstance(firms, ir.Point)
    assert firms.x == (0.5, 1.0, 2.0)
    assert (firms.marker, firms.size, firms.sizes, firms.label) == (
        "s",
        36.0,
        (),
        "firms",
    )
    assert firms.edgecolor == "face"
    assert (banks.marker, banks.color, banks.alpha) == ("^", "#d62728", 0.5)


def test_scatter_round_trip(round_trip):
    assert round_trip(scatter()) == []


def test_scatter_plotly(to_plotly):
    firms, banks = to_plotly(scatter())["data"]
    assert firms["mode"] == "markers"
    assert firms["marker"] == {
        "symbol": "square",
        "size": 8.0,
        "color": "rgba(31, 119, 180, 1)",
    }
    assert banks["marker"]["color"] == "rgba(214, 39, 40, 0.5)"


def test_read_bubbles():
    (point,) = read_axes(bubbles().axes[0]).marks
    assert point.sizes == (20.0, 80.0, 200.0)
    assert point.colors == ("#ff0000ff", "#0000ffff", "#ff0000ff")


def test_bubbles_round_trip(round_trip):
    assert round_trip(bubbles()) == []


def test_bubbles_plotly(to_plotly):
    (trace,) = to_plotly(bubbles())["data"]
    assert trace["marker"]["size"] == [5.963, 11.926, 18.856]
    assert trace["marker"]["color"][1] == "rgba(0, 0, 255, 1)"


def test_colours_by_value_are_resolved(round_trip):
    (point,) = read_axes(by_value().axes[0]).marks
    assert len(set(point.colors)) == 4
    assert round_trip(by_value()) == []


def test_custom_marker_is_named_custom():
    _fig, ax = small_figure()
    ax.scatter([0, 1], [0, 1], marker=[(0, 0), (1, 0), (0.5, 1)])
    (point,) = read_axes(ax).marks
    assert point.marker == "custom"
