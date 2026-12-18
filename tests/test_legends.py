"""Legends: entries, groups, places, names by colour, classes and colour bars."""

import numpy as np
import pytest
from conftest import small_figure
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Rectangle

from chartbridge import ir
from chartbridge.clients.matplotlib_target import MatplotlibTarget
from chartbridge.clients.plotly_chart import PlotlyChart
from chartbridge.read import read_axes, read_figure
from chartbridge.write import write


def test_seaborn_hue_and_style_legend():
    # seaborn's way: unlabelled points, handles without data, subtitles as
    # handles that draw nothing
    _fig, ax = small_figure()
    ax.scatter([1, 2, 3], [1, 2, 3], c=["red", "blue", "red"], marker="o")
    handles = [
        Line2D([], [], linestyle="", marker=""),
        Line2D([], [], color="red", linestyle="", marker="o"),
        Line2D([], [], color="blue", linestyle="", marker="o"),
        Line2D([], [], linestyle="", marker=""),
        Line2D([], [], color="gray", linestyle="", marker="s"),
    ]
    ax.legend(handles, ["kind", "low", "high", "size", "big"])
    chart = read_axes(ax)
    (legend,) = chart.legends
    assert [(e.label, e.symbol, e.group) for e in legend.entries] == [
        ("low", "point", "kind"),
        ("high", "point", "kind"),
        ("big", "point", "size"),
    ]
    assert legend.entries[0].color == "#ff0000ff"
    assert legend.entries[2].shape == "square"
    (points,) = chart.marks
    assert points.classes == ("low", "high", "low")
    assert points.label is None


def test_unlabelled_lines_are_named_by_colour():
    _fig, ax = small_figure()
    ax.plot([0, 1], [0, 1], color="red")
    ax.plot([0, 1], [1, 0], color="blue")
    ax.fill_between([0, 1], [0, 0], [1, 1], color="red", alpha=1)  # not a line
    ax.legend([Line2D([], [], color="blue"), Line2D([], [], color="red")], ["B", "A"])
    chart = read_axes(ax)
    labels = [(type(m).__name__, m.label) for m in chart.marks]
    assert labels == [("Area", None), ("Line", "A"), ("Line", "B")]  # zorder
    assert chart.unread == ()


def test_a_rect_handle_names_bars():
    _fig, ax = small_figure()
    ax.bar([0, 1], [1, 2], color="green")
    ax.legend([Patch(color="green")], ["total"])
    chart = read_axes(ax)
    assert chart.marks[0].label == "total"
    assert chart.legends[0].entries[0].symbol == "bar"  # from the mark it names


def test_several_marks_of_one_colour_are_noted():
    _fig, ax = small_figure()
    ax.plot([0, 1], [0, 1], color="red")
    ax.plot([0, 1], [1, 0], color="red")
    ax.legend([Line2D([], [], color="red")], ["both"])
    chart = read_axes(ax)
    assert [m.label for m in chart.marks] == ["both", "both"]
    assert chart.unread == ("legend entry 'both' names 2 marks by colour",)


@pytest.mark.parametrize(
    ("place", "orient"),
    [
        ({"loc": "upper left"}, "top-left"),
        ({"loc": "lower right"}, "bottom-right"),
        ({"loc": "center"}, "none"),
        ({"loc": "upper left", "bbox_to_anchor": (1.02, 1)}, "right"),
    ],
)
def test_legend_place(place, orient):
    _fig, ax = small_figure()
    ax.plot([0, 1], [0, 1], label="a")
    ax.legend(**place)
    assert read_axes(ax).legends[0].orient == orient


@pytest.mark.parametrize(
    "options",
    [
        {"loc": "center", "title": "Kind", "ncols": 2},
        {"loc": "lower left", "frameon": False},
        {"loc": "upper left", "bbox_to_anchor": (0.3, 0.8)},
    ],
)
def test_legend_round_trip(round_trip, options):
    fig, ax = small_figure()
    ax.plot([0, 1], [0, 1], label="a", color="red")
    ax.bar([0.5], [0.5], width=0.2, label="b", color="blue", hatch="//")
    ax.legend(**options)  # the drawn handles carry what entries lack, e.g. hatch
    assert round_trip(fig) == []


def test_handle_without_a_mark_round_trip(round_trip):
    fig, ax = small_figure()
    ax.plot([0, 1], [0, 1], color="red", label="drawn")
    ax.legend(
        [*ax.get_legend_handles_labels()[0], Line2D([], [], color="k", ls="--")],
        ["drawn", "target"],
        loc="upper left",
    )
    assert round_trip(fig) == []


def test_two_legends_round_trip(round_trip):
    fig, ax = small_figure()
    (a,) = ax.plot([0, 1], [0, 1], color="red", label="a")
    (b,) = ax.plot([0, 1], [1, 0], color="blue", label="b")
    ax.add_artist(ax.legend([a], ["a"], loc="upper left"))
    ax.legend([b], ["b"], loc="lower right")
    chart = read_axes(ax)
    assert [lg.orient for lg in chart.legends] == ["top-left", "bottom-right"]
    assert round_trip(fig) == []


def test_figure_legend():
    fig, ax = small_figure()
    ax.plot([0, 1], [0, 1], label="a")
    fig.legend(loc="upper right")
    (legend,) = read_figure(fig).legends
    assert [e.label for e in legend.entries] == ["a"]
    assert legend.orient == "top-right"  # in the figure's box


def test_colour_bar_of_classes():
    fig, ax = small_figure()
    cmap = ListedColormap(["#ff0000", "#00ff00", "#0000ff"])
    norm = BoundaryNorm([0, 1, 5, 10], cmap.N)
    points = ax.scatter([0, 1, 2], [0, 1, 2], c=[0.5, 3.0, 7.0], cmap=cmap, norm=norm)
    fig.colorbar(points, ax=ax, label="rate")
    chart = read_axes(ax)
    (point,) = chart.marks
    assert point.values == (0.5, 3.0, 7.0)
    assert point.colors == ("#ff0000ff", "#00ff00ff", "#0000ffff")
    (legend,) = chart.legends
    assert legend.title == "rate"
    assert legend.scale == ir.Scale(
        "threshold",
        (0.0, 1.0, 5.0, 10.0),
        ("#ff0000ff", "#00ff00ff", "#0000ffff"),
        ("0 to 1", "1 to 5", "5 to 10"),
    )
    target = MatplotlibTarget()
    assert write(chart, target) == []
    figure = target.ax.figure
    assert len(figure.axes) == 2  # the plot and its colour bar
    assert np.allclose(figure.axes[0].collections[0].get_array(), [0.5, 3.0, 7.0])
    assert read_axes(figure.axes[0]).legends == chart.legends


def test_plotly_groups_and_entries_without_marks():
    chart = ir.Chart(
        axes=(ir.Axis("x"), ir.Axis("y", "left")),
        marks=(
            ir.Line(x=(0, 1), y=(0, 1), color="#ff0000ff", label="a"),
            ir.Line(x=(0, 1), y=(1, 0), color="#0000ffff", label="b"),
        ),
        legends=(
            ir.Legend(
                entries=(
                    ir.LegendEntry("b", group="kind"),
                    ir.LegendEntry("a", group="kind"),
                    ir.LegendEntry("x", "point", "#00ff00ff", group="other"),
                ),
            ),
        ),
    )
    client = PlotlyChart()
    assert write(chart, client, strict=True) == []
    client.to_figure()  # Plotly accepts it
    traces = client.to_config()["data"]
    assert [(t["name"], t["legendrank"]) for t in traces] == [
        ("a", 2),
        ("b", 1),
        ("x", 3),
    ]
    assert [t["legendgroup"] for t in traces] == ["kind", "kind", "other"]
    titled = [t["name"] for t in traces if "legendgrouptitle" in t]
    assert titled == ["b", "x"]  # the first entry of each group in legend order
    assert traces[2]["mode"] == "markers"


def test_legend_on_a_twin(round_trip):
    fig, ax = small_figure()
    ax.plot([0, 1], [0, 1], color="red", label="rate")
    twin = ax.twinx()
    twin.bar([0.5], [3], width=0.2, color="blue", label="volume")
    twin.legend(loc="upper left")
    chart = read_axes(ax)
    (legend,) = chart.legends
    assert [e.label for e in legend.entries] == ["volume"]
    assert round_trip(fig) == []


def test_handles_name_series_without_a_drawn_legend():
    _fig, ax = small_figure()
    ax.plot([0, 1, 2], [0, 1, 2], color="blue")
    ax.plot([], [], color="blue", label="a")  # only a legend entry
    ax.add_patch(Rectangle((0, 0), 0, 0, color="red", label="b"))  # no series has it
    chart = read_axes(ax)
    (line,) = chart.marks
    assert line.label == "a"
    assert chart.legends == ()  # no legend is drawn
