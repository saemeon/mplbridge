"""Style read from the artists: marker fills, patterns, per-bar colours, keys."""

from conftest import small_figure
from matplotlib.figure import Figure
from matplotlib.patches import Patch
from matplotlib.ticker import FormatStrFormatter, PercentFormatter

from mplbridge.read import read_axes

#: Before 3.11, matplotlib draws the hatch of a see-through area opaque.
AREA_HATCH_FADES = hasattr(Patch, "get_hatchcolor")


def markers(face):
    fig, ax = small_figure()
    ax.plot([0, 1, 2], [1, 3, 2], color="tab:blue", marker="o", markerfacecolor=face)
    return fig


def test_hollow_markers():
    (line,) = read_axes(markers("none").axes[0]).marks
    assert (line.filled, line.markerfill) == (False, None)


def test_marker_fill_of_another_colour():
    (line,) = read_axes(markers("white").axes[0]).marks
    assert (line.filled, line.markerfill) == (True, "#ffffffff")


def test_marker_fill_of_the_line_colour_is_not_repeated():
    (line,) = read_axes(markers(None).axes[0]).marks
    assert (line.filled, line.markerfill) == (True, None)


def test_marker_fills_round_trip(round_trip):
    for face in ("none", "white", None):
        assert round_trip(markers(face)) == []


def test_hollow_markers_plotly(to_plotly):
    (trace,) = to_plotly(markers("none"))["data"]
    assert trace["marker"]["symbol"] == "circle-open"


def patterned():
    fig, ax = small_figure()
    ax.bar(["a", "b", "c"], [1, 2, 3], color=["red", "green", "red"], hatch="//")
    ax.fill_between([0, 1, 2], [0, 1, 0], hatch="x", alpha=0.3)
    ax.axvspan(0.5, 1.0, hatch="\\", fill=False)
    return fig


def test_patterns_and_bar_colours():
    chart = read_axes(patterned().axes[0])
    bar, area, rect = chart.marks
    assert (bar.pattern, bar.patterncolor) == ("//", "#000000ff")
    assert bar.colors == ("#ff0000ff", "#008000ff", "#ff0000ff")
    # the area's alpha fades its pattern too
    color = "#0000004d" if AREA_HATCH_FADES else "#000000ff"
    assert (area.pattern, area.patterncolor) == ("x", color)
    assert rect.pattern == "\\"


def test_one_colour_gives_no_bar_colours():
    _fig, ax = small_figure()
    ax.bar([0, 1], [1, 2], color="red")
    (bar,) = read_axes(ax).marks
    assert (bar.color, bar.colors, bar.pattern) == ("#ff0000ff", (), None)


def test_patterns_round_trip(round_trip):
    assert round_trip(patterned()) == []


def test_patterns_plotly():
    from mplbridge.clients.plotly_chart import PlotlyChart
    from mplbridge.write import write

    client = PlotlyChart()
    problems = write(read_axes(patterned().axes[0]), client)
    data = client.to_config()["data"]
    bar, area = data[0], data[-1]
    assert bar["marker"]["pattern"] == {"shape": "/", "fgcolor": "rgba(0, 0, 0, 1)"}
    assert bar["marker"]["color"][1] == "rgba(0, 128, 0, 1)"
    color = "rgba(0, 0, 0, 0.3)" if AREA_HATCH_FADES else "rgba(0, 0, 0, 1)"
    assert area["fillpattern"] == {"shape": "x", "fgcolor": color}
    assert problems == ["PlotlyChart cannot fill a rectangle with a pattern"]


def test_gid_is_the_key():
    _fig, ax = small_figure()
    ax.plot([0, 1], [0, 1], gid="gdp")
    ax.bar([0, 1], [1, 2], gid="debt")
    ax.plot([0, 1], [1, 0])
    bars, line, plain = read_axes(ax).marks  # bars draw below lines
    assert (bars.key, line.key, plain.key) == ("debt", "gdp", None)


def test_integer_format():
    ax = Figure().add_subplot()
    ax.yaxis.set_major_formatter(FormatStrFormatter("%d"))
    assert read_axes(ax).y.format == "{x:d}"


def test_percent_format_with_automatic_decimals():
    ax = Figure().add_subplot()
    ax.plot([0, 1], [0.0, 0.04])
    ax.yaxis.set_major_formatter(PercentFormatter(xmax=1))
    y = read_axes(ax).y
    formatter = ax.yaxis.get_major_formatter()
    for tick in (0.0, 0.01, 0.025, 0.04):
        assert y.format.format(x=tick) == formatter(tick, 0)


def test_integer_format_cuts_off_in_the_replay():
    from mplbridge.clients.matplotlib_target import MatplotlibTarget

    target = MatplotlibTarget().set_yformat("{x:,d} t")
    formatter = target.ax.yaxis.get_major_formatter()
    assert formatter(2.7, 0) == "2 t"
    assert formatter(-1200.5, 0) == "-1,200 t"
