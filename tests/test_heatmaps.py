"""Heatmaps: pcolormesh, pcolor and imshow, with their colour scales."""

import datetime

import numpy as np
from conftest import small_figure
from matplotlib.colors import BoundaryNorm, ListedColormap

from mplbridge import ir
from mplbridge.read import read_axes, read_figure

VALUES = np.array([[1.0, 2.0, 3.0], [4.0, np.nan, 6.0]])


def continuous(colorbar=False):
    fig, ax = small_figure()
    mesh = ax.pcolormesh([0, 1, 2, 4], [0, 1, 3], VALUES, cmap="viridis")
    if colorbar:  # it takes room from the Axes, which a replay of one chart lacks
        fig.colorbar(mesh, ax=ax)
    return fig


def classes():
    fig, ax = small_figure()
    cmap = ListedColormap(["#ffffcc", "#41b6c4", "#253494"])
    ax.pcolormesh(VALUES, cmap=cmap, norm=BoundaryNorm([0, 2, 5, 8], 3))
    return fig


def on_dates():
    fig, ax = small_figure()
    edges = [datetime.datetime(2024, month, 1) for month in (1, 2, 3, 4)]
    ax.pcolormesh(edges, [0, 1, 2], VALUES, cmap="Blues", vmin=0, vmax=8)
    return fig


def image():
    fig, ax = small_figure()
    ax.imshow(VALUES, cmap="viridis")  # row 0 at the top
    return fig


def test_read_continuous():
    fig = continuous(colorbar=True)
    (chart,) = read_figure(fig).charts  # the colour bar is not a chart
    (heatmap,) = chart.marks
    assert isinstance(heatmap, ir.Heatmap)
    assert heatmap.x == (0.5, 1.5, 3.0)
    assert heatmap.y == (0.5, 2.0)
    assert heatmap.values == ((1.0, 2.0, 3.0), (4.0, None, 6.0))
    assert heatmap.colors[1][1] is None
    assert heatmap.colors[0][0] == "#440154ff"  # viridis at the lowest value
    assert heatmap.scale.type == "linear"
    assert heatmap.scale.domain == (1.0, 6.0)
    assert len(heatmap.scale.range) == 256


def test_continuous_round_trip(round_trip):
    assert round_trip(continuous()) == []


def test_read_classes():
    (heatmap,) = read_axes(classes().axes[0]).marks
    scale = heatmap.scale
    assert scale.type == "threshold"
    assert scale.domain == (0.0, 2.0, 5.0, 8.0)
    assert scale.range == ("#ffffccff", "#41b6c4ff", "#253494ff")
    assert scale.names == ("0 to 2", "2 to 5", "5 to 8")
    assert heatmap.colors[0] == ("#ffffccff", "#41b6c4ff", "#41b6c4ff")  # 1, 2, 3


def test_classes_round_trip(round_trip):
    assert round_trip(classes()) == []


def test_classes_plotly(to_plotly):
    (trace,) = to_plotly(classes())["data"]
    assert trace["type"] == "heatmap"
    assert trace["z"] == [[1.0, 2.0, 3.0], [4.0, None, 6.0]]
    assert (trace["zmin"], trace["zmax"]) == (0.0, 8.0)
    assert trace["colorscale"][:4] == [
        [0.0, "rgba(255, 255, 204, 1)"],
        [0.25, "rgba(255, 255, 204, 1)"],
        [0.25, "rgba(65, 182, 196, 1)"],
        [0.625, "rgba(65, 182, 196, 1)"],
    ]


def test_read_on_dates():
    (heatmap,) = read_axes(on_dates().axes[0]).marks
    assert heatmap.xedges[0] == datetime.datetime(2024, 1, 1)
    assert heatmap.x[0] == datetime.datetime(2024, 1, 16, 12)


def test_on_dates_round_trip(round_trip):
    assert round_trip(on_dates()) == []


def test_read_image():
    (heatmap,) = read_axes(image().axes[0]).marks
    # row 0 has the lowest y; imshow inverts the y axis to show it at the top
    assert heatmap.values == ((1.0, 2.0, 3.0), (4.0, None, 6.0))
    assert heatmap.yedges == (-0.5, 0.5, 1.5)


def test_image_replay(stable_replay):
    _, problems = stable_replay(image())
    assert problems == []


def test_image_of_colours_is_unread():
    _fig, ax = small_figure()
    ax.imshow(np.zeros((2, 2, 3)))
    chart = read_axes(ax)
    assert chart.marks == ()
    assert len(chart.unread) == 1


def named_mesh():
    fig, ax = small_figure()
    ax.pcolormesh(VALUES, cmap="viridis")  # cells 0-1, 1-2, 2-3: centres at .5
    ax.set_xticks([0.5, 1.5, 2.5], ["a", "b", "c"])
    ax.set_yticks([0.5, 1.5], ["low", "high"])
    return fig


def test_names_at_cell_centres_are_category_axes(round_trip):
    chart = read_axes(named_mesh().axes[0])
    assert (chart.x.unit, chart.x.categories) == ("category", ("a", "b", "c"))
    assert (chart.y.unit, chart.y.categories) == ("category", ("low", "high"))
    assert chart.x.limits == (-0.5, 2.5)  # 0 to 3, counted from the first tick
    (heatmap,) = chart.marks
    assert heatmap.x == ("a", "b", "c")
    assert heatmap.y == ("low", "high")
    assert heatmap.xedges == (-0.5, 0.5, 1.5, 2.5)
    assert heatmap.yedges == (-0.5, 0.5, 1.5)
    assert round_trip(named_mesh()) == []


def test_names_on_an_image_are_category_axes():
    fig = image()
    fig.axes[0].set_xticks([0, 1, 2], ["a", "b", "c"])
    chart = read_axes(fig.axes[0])
    assert chart.x.categories == ("a", "b", "c")
    assert chart.marks[0].xedges == (-0.5, 0.5, 1.5, 2.5)
    assert chart.y.unit == "number"  # its ticks are matplotlib's own


def test_names_on_cells_of_other_widths_stay_numbers():
    # centres at .5, 1.5 and 2.5 under the names, but cells 0.6, 1.4 and 0.6 wide
    _fig, ax = small_figure()
    ax.pcolormesh([0.2, 0.8, 2.2, 2.8], [0, 1, 2], VALUES)
    ax.set_xticks([0.5, 1.5, 2.5], ["a", "b", "c"])
    ax.set_yticks([0, 1], ["low", "high"])  # at the edges, not the centres
    chart = read_axes(ax)
    assert (chart.x.unit, chart.y.unit) == ("number", "number")
    assert chart.x.tick_labels == ("a", "b", "c")
