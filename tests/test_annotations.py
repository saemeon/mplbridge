"""Annotations: rules, spans, rectangles, texts and arrows."""

import datetime

import numpy as np
from conftest import small_figure
from matplotlib.patches import Circle, Rectangle

from chartbridge import ir
from chartbridge.read import read_axes

DATES = np.array(["2024-01-01", "2024-06-01"], dtype="datetime64[D]")


def annotated():
    fig, ax = small_figure()
    ax.plot(DATES, [1.0, 3.0])
    ax.axhline(2.0, xmin=0.1, xmax=0.9, color="red", linestyle="--", label="target")
    ax.axvline(datetime.datetime(2024, 3, 1), color="gray", linewidth=0.8)
    ax.axvspan(
        datetime.datetime(2024, 2, 1),
        datetime.datetime(2024, 3, 1),
        alpha=0.2,
        color="green",
    )
    ax.axhspan(2.5, 2.8, xmax=0.5, color="orange", alpha=0.3)
    ax.text(0.05, 0.9, "corner", transform=ax.transAxes, fontsize=8)
    ax.text(datetime.datetime(2024, 4, 1), 1.5, "middle", ha="center", rotation=10)
    ax.annotate(
        "peak",
        xy=(datetime.datetime(2024, 6, 1), 3.0),
        xytext=(datetime.datetime(2024, 4, 15), 2.6),
        arrowprops={"arrowstyle": "->", "color": "black"},
    )
    ax.legend()
    return fig


def test_read_annotations():
    chart = read_axes(annotated().axes[0])
    kinds = [type(m).__name__ for m in chart.marks]
    assert kinds.count("Rule") == 2
    assert kinds.count("Rect") == 2
    assert kinds.count("Text") == 3
    assert chart.unread == ()
    rules = [m for m in chart.marks if isinstance(m, ir.Rule)]
    horizontal = next(r for r in rules if r.label == "target")
    assert (horizontal.xref, horizontal.x, horizontal.x2) == ("axes", 0.1, 0.9)
    assert (horizontal.y, horizontal.dash) == (2.0, "dashed")
    vertical = next(r for r in rules if r.label is None)
    assert vertical.x == datetime.datetime(2024, 3, 1)
    span = next(m for m in chart.marks if isinstance(m, ir.Rect) and m.yref == "axes")
    assert span.x == datetime.datetime(2024, 2, 1)
    assert span.color == "#00800033"  # green, alpha 0.2 = 51/255
    peak = next(m for m in chart.marks if isinstance(m, ir.Text) and m.text == "peak")
    assert peak.arrow_x == datetime.datetime(2024, 6, 1)
    assert (peak.arrowtail, peak.arrowhead) == ("none", "open")
    corner = next(
        m for m in chart.marks if isinstance(m, ir.Text) and m.text == "corner"
    )
    assert (corner.xref, corner.x, corner.fontsize) == ("axes", 0.05, 8.0)


def test_annotations_round_trip(round_trip):
    assert round_trip(annotated()) == []


def test_annotations_plotly(to_plotly):
    layout = to_plotly(annotated())["layout"]
    target = next(s for s in layout["shapes"] if s.get("name") == "target")
    assert target["xref"] == "x domain"
    assert target["line"]["dash"] == "dash"
    peak = next(a for a in layout["annotations"] if a["text"] == "peak")
    assert peak["showarrow"] is True
    assert peak["x"] == "2024-06-01T00:00:00"
    assert peak["ax"] == "2024-04-15T00:00:00"


def test_rectangle_patch_in_data(round_trip):
    fig, ax = small_figure()
    ax.plot([0, 4], [0, 4])
    ax.add_patch(Rectangle((1, 1), 2, 0.5, facecolor="none", edgecolor="red"))
    (rect, _) = read_axes(ax).marks  # zorder 1, drawn below the line
    assert (rect.x, rect.x2, rect.y, rect.y2) == (1.0, 3.0, 1.0, 1.5)
    assert rect.color is None
    assert round_trip(fig) == []


def test_other_patches_and_offset_annotations_are_unread():
    _fig, ax = small_figure()
    ax.add_patch(Circle((0.5, 0.5), 0.1))
    ax.annotate("x", xy=(0.5, 0.5), xytext=(5, 5), textcoords="offset points")
    chart = read_axes(ax)
    assert chart.marks == ()
    assert len(chart.unread) == 2


def test_alpha_is_rounded_as_agg_draws_it(round_trip):
    fig, ax = small_figure()
    ax.axhspan(2.5, 2.8, xmax=0.5, color="orange", alpha=0.3)
    (span,) = read_axes(ax).marks
    assert span.color == "#ffa5004d"  # 0.3 * 255 = 76.5, rounded up to 77
    assert round_trip(fig) == []
