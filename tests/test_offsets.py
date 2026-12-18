"""Artists drawn at a data position, then shifted by points (ScaledTranslation)."""

from conftest import small_figure
from matplotlib.transforms import Affine2D, ScaledTranslation, offset_copy

from chartbridge import ir
from chartbridge.read import read_axes


def _up(fig, points):
    return ScaledTranslation(0, points / 72, fig.dpi_scale_trans)


def test_a_vertical_line_over_the_ticks(round_trip):
    """A line across the plot, drawn 6 points further down and up, and its label."""
    fig, ax = small_figure()
    ax.plot([1, 2, 3, 4], [1, 3, 2, 4])
    across = ax.get_xaxis_transform(which="grid")
    for points in (-6, 6):
        shifted = across + _up(fig, points)
        ax.plot([2.5, 2.5], [0, 1], color="red", transform=shifted, clip_on=False)
    ax.text(2.5, 1, "Event", transform=across + _up(fig, 6), va="bottom")
    chart = read_axes(ax)
    _line, low, high, label = chart.marks
    assert isinstance(low, ir.Rule)
    assert (low.x, low.x2, low.y, low.y2) == (2.5, 2.5, 0.0, 1.0)
    assert (low.xref, low.yref) == ("data", "axes")
    assert low.offset == (0.0, -6.0)
    assert high.offset == (0.0, 6.0)
    assert (label.x, label.y, label.xref, label.yref) == (2.5, 1.0, "data", "axes")
    assert label.offset == (0.0, 6.0)
    assert chart.unread == ()
    assert round_trip(fig) == []


def test_offset_copy_in_pixels_is_read_in_points():
    fig, ax = small_figure()  # 100 dpi
    ax.text(
        0.5, 0.5, "a", transform=offset_copy(ax.transAxes, fig, 25, 0, units="dots")
    )
    (text,) = read_axes(ax).marks
    assert text.offset == (18.0, 0.0)  # 25 pixels at 100 dpi


def test_a_shifted_data_line_is_unread():
    fig, ax = small_figure()
    ax.plot([0, 1], [0, 1], label="up", transform=ax.transData + _up(fig, 3))
    chart = read_axes(ax)
    assert chart.marks == ()
    assert chart.unread == (
        "Line2D 'up': shifted by (0, 3) points from its data position (only "
        "lines across the plot keep a shift)",
    )


def test_a_scaled_shift_is_unread():
    _fig, ax = small_figure()
    ax.text(0.5, 0.5, "a", transform=ax.transAxes + Affine2D().scale(2))
    assert read_axes(ax).unread == ("text 'a': not in data or axes coordinates",)


def test_plotly_shifts_texts_and_refuses_shifted_rules():
    from chartbridge.clients.plotly_chart import PlotlyChart
    from chartbridge.write import write

    axes = (ir.Axis("x"), ir.Axis("y", "left"))
    text = ir.Text(x=1, y=2, text="a", offset=(3.0, 6.0))
    chart = ir.Chart(axes=axes, marks=(text,))
    plotly = PlotlyChart()
    assert write(chart, plotly) == []
    plotly.to_figure()  # Plotly accepts it
    (note,) = plotly.to_config()["layout"]["annotations"]
    assert (note["xshift"], note["yshift"]) == (4.0, 8.0)  # pixels at 96 dpi
    rule = ir.Rule(x=1, x2=1, y=0, y2=1, yref="axes", offset=(0.0, 6.0))
    chart = ir.Chart(axes=axes, marks=(rule,))
    assert write(chart, PlotlyChart()) == ["PlotlyChart cannot shift a rule by points"]


def test_composite_transforms_keep_their_parts():
    """The reader relies on the private `_a` and `_b` of a composite transform."""
    fig, ax = small_figure()
    shift = _up(fig, 6)
    composite = ax.transAxes + shift
    assert composite._a is ax.transAxes
    assert composite._b is shift
