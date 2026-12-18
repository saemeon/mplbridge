"""What the reader cannot read is reported, never raised and never lost."""

import numpy as np
import pytest
from conftest import small_figure
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, Polygon, Rectangle

from chartbridge import ir
from chartbridge.read import read_axes, read_figure


class Broken(Line2D):
    def __crawl__(self, x, y):
        raise RuntimeError("cannot")


def test_one_failing_artist_becomes_a_note():
    _fig, ax = small_figure()
    ax.add_line(Broken([0, 1], [0, 1]))
    ax.plot([0, 1], [1, 0], label="kept")
    chart = read_axes(ax)
    (line,) = chart.marks
    assert line.label == "kept"
    assert chart.unread == ("Broken: RuntimeError: cannot",)


def test_hidden_and_empty_artists_are_left_out():
    _fig, ax = small_figure()
    ax.plot([0, 1], [0, 1], label="shown")
    (hidden,) = ax.plot([0, 1], [1, 0], label="hidden")
    hidden.set_visible(False)
    ax.plot([], [], color="red", label="handle only")  # a legend handle, as seaborn
    ax.scatter([], [], label="no points")
    ax.text(0.5, 0.5, "  ")
    chart = read_axes(ax)
    assert [m.label for m in chart.marks] == ["shown"]
    assert chart.unread == ()


def test_silent_drops_are_reported():
    fig, ax = small_figure()
    ax.plot([0, 1], [0, 1])
    ax.table(cellText=[["1", "2"]], loc="bottom")
    ax.inset_axes([0.6, 0.6, 0.3, 0.3])
    ax.secondary_yaxis("right")
    ax.add_artist(Circle((0.5, 0.5), 0.1))
    fig.legend(["a"])
    figure = read_figure(fig)
    (chart,) = figure.charts
    notes = " | ".join(chart.unread)
    assert "table" in notes
    assert notes.count("inset or secondary axes") == 2
    assert "Circle" in notes
    (legend,) = figure.legends
    assert [e.label for e in legend.entries] == ["a"]
    assert figure.unread == ()


def test_polar_is_reported():
    ax = Figure().add_subplot(projection="polar")
    ax.plot([0, 1], [1, 2])
    assert "polar projection: read as x and y" in read_axes(ax).unread


def test_text_in_figure_fractions_is_not_in_axes_fractions():
    fig = Figure()
    ax = fig.add_axes((0, 0, 1, 1))  # the Axes fills the figure
    ax.text(0.5, 0.5, "figure", transform=fig.transFigure)
    chart = read_axes(ax)
    assert chart.marks == ()
    assert chart.unread == ("text 'figure': not in data or axes coordinates",)


def test_axhline_on_an_empty_axes_is_a_rule():
    ax = Figure().add_subplot()  # limits 0 to 1: its transform equals transData
    ax.axhline(0.5)
    (rule,) = read_axes(ax).marks
    assert isinstance(rule, ir.Rule)
    assert (rule.xref, rule.y) == ("axes", 0.5)


def test_tick_names_leave_out_empty_labels():
    ax = Figure().add_subplot()
    ax.plot([0, 1, 2], [0, 1, 2])
    ax.set_xticks([0, 1, 2], ["low", "", "high"])
    x = read_axes(ax).x
    assert (x.ticks, x.tick_labels) == ((0.0, 2.0), ("low", "high"))


def test_nothing_is_lost_on_a_plain_figure():
    _fig, ax = small_figure()
    ax.plot(np.arange(3), [1, 2, 3])
    assert read_axes(ax).unread == ()


def test_a_failing_box_search_becomes_a_note(monkeypatch):
    import chartbridge.read

    def broken(*args):
        raise RuntimeError("cannot")

    monkeypatch.setattr(chartbridge.read, "_boxplots", broken)
    _fig, ax = small_figure()
    ax.plot([0, 1], [0, 1])
    chart = read_axes(ax)
    assert len(chart.marks) == 1
    assert chart.unread == ("box plots: RuntimeError: cannot",)


def test_zero_size_rectangles_are_left_out():
    from matplotlib.patches import Rectangle

    _fig, ax = small_figure()
    ax.plot([0, 1], [0, 1])
    for label in ("South", "North"):  # legend handles, as seaborn adds them
        ax.add_patch(Rectangle((0, 0), 0, 0, label=label))
    ax.add_patch(Rectangle((0.2, 0.2), 0.1, 0))  # one side only: still drawn
    marks = read_axes(ax).marks
    assert [type(m).__name__ for m in marks] == ["Rect", "Line"]


@pytest.mark.parametrize(
    ("add", "expected"),
    [
        (
            lambda ax: ax.add_patch(Polygon([[0, 0], [1, 0], [0, 1]], label="shape")),
            "Polygon 'shape': only rectangles, wedges, stairs and straight arrows "
            "are read of patches",
        ),
        (
            lambda ax: ax.add_patch(Rectangle((0, 0), 1, 1, angle=30)),
            "Rectangle: rotated by 30 degrees",
        ),
        (
            lambda ax: ax.contour([[0, 1], [1, 2]]),
            "QuadContourSet: only areas, markers, meshes, straight segments, "
            "rectangles and quiver are read of collections",
        ),
        (
            lambda ax: ax.plot([0, 1], [0, 1], transform=ax.figure.transFigure),
            "Line2D: not in data coordinates, nor across the plot",
        ),
    ],
)
def test_notes_name_the_artist_and_what_is_read(add, expected):
    _fig, ax = small_figure()
    add(ax)
    assert read_axes(ax).unread == (expected,)
