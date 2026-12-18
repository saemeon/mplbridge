"""Arrows alone: annotations without text, arrow patches and quiver."""

import numpy as np
import pytest
from conftest import small_figure
from matplotlib.figure import Figure
from matplotlib.patches import FancyArrowPatch

from chartbridge import ir
from chartbridge.read import read_axes


def pixel_axes():
    # 72 dpi and limits of 288 on 288 pixels: one point is one data unit
    fig = Figure(figsize=(4, 4), dpi=72)
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_xlim(0, 288)
    ax.set_ylim(0, 288)
    return fig, ax


def arrows(chart):
    return [m for m in chart.marks if isinstance(m, ir.Text) and m.text == ""]


def test_annotation_without_text_is_an_arrow(round_trip):
    fig, ax = small_figure()
    ax.plot([0, 4], [0, 1])
    style = {"arrowstyle": "-|>", "color": "grey", "linewidth": 0.8}
    ax.annotate(
        "",
        xy=(3, 0.5),
        xytext=(1, 0.5),
        arrowprops=style | {"shrinkA": 0, "shrinkB": 0},
    )
    (arrow,) = arrows(read_axes(ax))
    assert (arrow.x, arrow.y, arrow.arrow_x, arrow.arrow_y) == (1, 0.5, 3, 0.5)
    assert (arrow.arrowtail, arrow.arrowhead, arrow.arrowwidth) == (
        "none",
        "filled",
        0.8,
    )
    assert arrow.arrowcolor == "#808080ff"
    assert round_trip(fig) == []


def test_an_arrow_alone_ends_where_it_is_drawn():
    _fig, ax = pixel_axes()
    ax.annotate("", xy=(100, 100), xytext=(0, 100), arrowprops={"arrowstyle": "->"})
    (arrow,) = arrows(read_axes(ax))
    # matplotlib's default shrink of an annotation arrow is 2 points at each end
    assert (arrow.x, arrow.arrow_x) == pytest.approx((2.0, 98.0))


def test_arrow_patch_ends_where_it_is_drawn():
    _fig, ax = pixel_axes()
    ax.add_patch(FancyArrowPatch((0, 100), (100, 100), shrinkA=10, shrinkB=20))
    chart = read_axes(ax)
    (arrow,) = arrows(chart)
    assert (arrow.x, arrow.y) == pytest.approx((10.0, 100.0))
    assert (arrow.arrow_x, arrow.arrow_y) == pytest.approx((80.0, 100.0))
    assert arrow.arrowhead == "filled"  # matplotlib's default style "simple"
    assert chart.unread == ()


def test_a_bent_arrow_patch_is_unread():
    _fig, ax = pixel_axes()
    ax.add_patch(FancyArrowPatch((0, 0), (100, 100), connectionstyle="arc3,rad=0.3"))
    chart = read_axes(ax)
    assert arrows(chart) == []
    assert chart.unread == ("FancyArrowPatch: an arrow that bends (Arc3)",)


def test_quiver_in_data_units():
    _fig, ax = small_figure()
    ax.quiver(
        [0, 1],
        [0, 1],
        [2, 4],
        [2, 0],
        angles="xy",
        scale_units="xy",
        scale=2,
        color="blue",
    )
    ax.quiver([3], [3], [2], [0], angles="xy", scale_units="xy", scale=1, pivot="tip")
    found = [(m.x, m.y, m.arrow_x, m.arrow_y) for m in arrows(read_axes(ax))]
    assert found == [(0, 0, 1, 1), (1, 1, 3, 1), (1, 3, 3, 3)]  # the tip at the point
    assert arrows(read_axes(ax))[0].arrowcolor == "#0000ffff"


def test_quiver_in_other_units_is_unread():
    _fig, ax = small_figure()
    ax.quiver([0, 1], [0, 1], [1, 1], [1, 0])
    (note,) = read_axes(ax).unread
    assert note.startswith("quiver (only in data units")


def test_plotly_arrow_alone():
    from chartbridge.clients.plotly_chart import PlotlyChart

    chart = ir.Chart(
        axes=(ir.Axis("x"), ir.Axis("y", "left")),
        marks=(
            ir.Text(
                1, 0.5, "", arrow_x=3, arrow_y=0.5, arrowhead="filled", arrowwidth=0.75
            ),
        ),
    )
    client = PlotlyChart.from_chart(chart, strict=True)
    client.to_figure()
    (note,) = client.to_config()["layout"]["annotations"]
    assert (note["text"], note["ax"], note["x"], note["arrowwidth"]) == ("", 1, 3, 1.0)


def test_matplotlib_keeps_the_two_points_of_an_arrow_patch():
    # guard: the reader reads the private FancyArrowPatch._posA_posB
    assert FancyArrowPatch((1, 2), (3, 4))._posA_posB == [(1, 2), (3, 4)]
    path = FancyArrowPatch((0, 0), (1, 1)).get_path()
    assert FancyArrowPatch(path=path)._posA_posB is None


def test_annotation_in_axes_fraction_is_a_text_in_axes():
    _fig, ax = small_figure()
    ax.plot([0, 1], [0, 1])
    ax.annotate("corner", xy=(0.95, 0.9), xycoords="axes fraction", ha="right")
    chart = read_axes(ax)
    (text,) = [m for m in chart.marks if isinstance(m, ir.Text)]
    assert (text.x, text.y, text.xref, text.yref) == (0.95, 0.9, "axes", "axes")
    assert chart.unread == ()


def test_annotation_in_axes_fraction_round_trip(round_trip):
    fig, ax = small_figure()
    ax.plot([0, 1], [0, 1])
    ax.annotate("corner", xy=(0.95, 0.9), xycoords="axes fraction", ha="right")
    assert round_trip(fig) == []


def test_annotation_offset_in_points(round_trip):
    fig, ax = small_figure()
    ax.annotate("off", xy=(0.5, 0.5), xytext=(5, -3), textcoords="offset points")
    (note,) = read_axes(ax).marks
    assert (note.x, note.y, note.xref, note.offset) == (0.5, 0.5, "data", (5.0, -3.0))
    assert round_trip(fig) == []


def test_annotation_offset_in_pixels_with_an_arrow(round_trip):
    fig, ax = small_figure()  # 100 dpi: 50 pixels are 36 points
    ax.annotate(
        "off",
        xy=(0.5, 0.5),
        xytext=(50, 0),
        textcoords="offset pixels",
        arrowprops={"arrowstyle": "->"},
    )
    (note,) = read_axes(ax).marks
    assert note.offset == (36.0, 0.0)
    assert (note.arrow_x, note.arrow_y) == (0.5, 0.5)
    assert round_trip(fig) == []


def test_an_arrow_alone_from_an_offset_starts_where_it_is_drawn():
    fig, ax = small_figure()
    ax.set(xlim=(0, 4), ylim=(0, 3))
    props = {"arrowstyle": "->", "shrinkA": 0, "shrinkB": 0}
    ax.annotate(
        "", xy=(1, 1), xytext=(72, 0), textcoords="offset points", arrowprops=props
    )
    (arrow,) = read_axes(ax).marks
    one = ax.transData.inverted().transform(
        ax.transData.transform((1, 1)) + np.array([fig.dpi, 0])  # 72 points: 1 inch
    )
    assert arrow.offset == (0.0, 0.0)
    assert np.allclose((arrow.x, arrow.y), one)


def test_annotation_in_figure_points_is_unread():
    _fig, ax = small_figure()
    ax.annotate("off", xy=(0.5, 0.5), xytext=(5, 5), textcoords="figure points")
    (note,) = read_axes(ax).unread
    assert note.startswith("text 'off': an annotation at 'figure points'")
