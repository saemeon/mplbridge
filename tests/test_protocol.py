"""The protocol: `__crawl__` on containers and artists, and filters."""

import datetime

import matplotlib.dates as mdates
import numpy as np
from boxlib import add_unit, boxplot
from conftest import small_figure
from matplotlib.container import Container
from matplotlib.lines import Line2D

from chartbridge import ir
from chartbridge.client import Target, Unsupported
from chartbridge.clients.plotly_chart import PlotlyChart
from chartbridge.read import read_axes, read_figure
from chartbridge.write import write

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
        return chart.replace_axis(
            ir.Axis(**{**chart.y.__dict__, "label": chart.y.label.upper()})
        )

    chart = read_axes(fig.axes[0], filters=[add_unit, shout])
    assert chart.y.label == "CHF"
    (chart,) = read_figure(fig, filters=[add_unit]).charts
    assert chart.y.label == "CHF"
    assert np.isclose(chart.marks[0].median[0], 3.5)


class Recorder(Target):
    """A target that records the calls it gets."""

    def __init__(self):
        self.calls = []

    def line(self, mark):
        self.calls.append(("line", mark))
        return self

    def group(self, group):
        self.calls.append(("group", group.kind))
        return self


class AxesFirst(Recorder):
    """A recorder that also records what each axis is."""

    def set_xunit(self, unit, categories=(), *, orient="bottom", xaxis="x"):
        self.calls.append(("xunit", unit, tuple(categories), orient, xaxis))
        return self

    def set_yunit(self, unit, categories=(), *, orient="left", yaxis="y"):
        self.calls.append(("yunit", unit, tuple(categories), orient, yaxis))
        return self


def test_axes_are_announced_before_the_marks():
    line = ir.Line(x=(0.0, 1.0), y=(1.0, 2.0))
    chart = ir.Chart(
        axes=(
            ir.Axis("x", unit="category", categories=("a", "b")),
            ir.Axis("y", "left"),
            ir.Axis("y2", "right", unit="date"),
        ),
        marks=(line,),
    )
    target = AxesFirst()
    assert write(chart, target) == []
    assert target.calls == [
        ("xunit", "category", ("a", "b"), "bottom", "x"),
        ("yunit", "number", (), "left", "y"),
        ("yunit", "date", (), "right", "y2"),
        ("line", line),
    ]


def test_a_target_without_unit_setters_gets_no_problem():
    class Bare:
        def line(self, mark):
            return self

    chart = ir.Chart(
        axes=(ir.Axis("x"), ir.Axis("y", "left")), marks=(ir.Line(x=(0.0,), y=(1.0,)),)
    )
    assert write(chart, Bare()) == []


def test_library_group_kinds_reach_the_group_method():
    line = ir.Line(x=(0.0, 1.0), y=(1.0, 2.0))
    chart = ir.Chart(
        axes=(ir.Axis("x"), ir.Axis("y", "left")),
        marks=(ir.Group("mylib.waterfall", (line,)), ir.Group("stack", (line,))),
    )
    target = Recorder()
    assert write(chart, target) == []
    # no `stack` method: the parts of the stack are written one by one
    assert target.calls == [("group", "mylib.waterfall"), ("line", line)]


def test_writing_twice_does_not_double_the_problems():
    chart = ir.Chart(
        axes=(ir.Axis("x"), ir.Axis("y", "left")),
        marks=(ir.Bar(x=(0.0,), height=(1.0,), bottom=(0.0,)),),
        title="t",
    )
    client = PlotlyChart.from_chart(chart)
    assert client.problems == []
    target = Recorder()
    first, second = write(chart, target), write(chart, target)
    assert (
        first == second == ["Recorder cannot show bars", "Recorder cannot show a title"]
    )
    assert not hasattr(target, "problems")


class Histogram(Container):
    """A library's histogram: it reads the bars `Axes.bar` drew for it."""

    def __init__(self, bars):
        super().__init__(list(bars.patches))

    def __crawl__(self, x, y):
        return ir.Bar(x=(0.0, 1.0), height=(2.0, 3.0), bottom=(0.0, 0.0), label="hist")


def test_containers_held_by_a_crawl_container_are_not_read_again():
    _fig, ax = small_figure()
    bars = ax.bar([0, 1], [2, 3])  # matplotlib adds this container too
    ax.add_container(Histogram(bars))
    chart = read_axes(ax)
    (bar,) = chart.marks
    assert bar.label == "hist"


class MonthStarts(mdates.AutoDateLocator):
    def __crawl_values__(self, axis, numbers):
        dates = [mdates.num2date(n).replace(tzinfo=None) for n in numbers]
        return [d.replace(day=1, hour=0, minute=0) for d in dates], "month"


class MonthlyBars(Container):
    def __init__(self, bars):
        super().__init__(list(bars.patches))

    def __crawl__(self, x, y):
        months = tuple(datetime.datetime(2024, m, 1) for m in (1, 2))
        return ir.Bar(x=months, height=(1.0, 2.0), bottom=(0.0, 0.0), width=20)


def test_crawled_marks_vote_for_the_time_unit():
    _fig, ax = small_figure()
    months = [datetime.datetime(2024, m, 1) for m in (1, 2)]
    ax.add_container(MonthlyBars(ax.bar(months, [1, 2], width=20)))
    ax.xaxis.set_major_locator(MonthStarts())
    assert read_axes(ax).x.time_unit == "month"


class NoDodge(Target):
    def __init__(self):
        self.drawn = []

    def bar(self, mark):
        self.drawn.append(mark)
        return self


class RefusesDodge(NoDodge):
    def dodge(self, group):
        raise Unsupported("RefusesDodge cannot dodge names")


def dodge():
    part = ir.Bar(x=("a", "b"), height=(1.0, 2.0), bottom=(0.0, 0.0), width=0.4)
    group = ir.Group(kind="dodge", marks=(part, part))
    return ir.Chart(axes=(ir.Axis("x", "bottom", "category"),), marks=(group,))


def test_a_dodge_drawn_as_parts_is_a_problem():
    target = NoDodge()
    problems = write(dodge(), target)
    assert len(target.drawn) == 2
    assert problems == [
        "NoDodge drew the bars of a dodge group on top of each other: "
        "NoDodge cannot dodge bars"
    ]


def test_a_refused_dodge_names_the_reason():
    problems = write(dodge(), RefusesDodge())
    assert problems == [
        "RefusesDodge drew the bars of a dodge group on top of each other: "
        "RefusesDodge cannot dodge names"
    ]


def test_other_groups_drawn_as_parts_are_no_problem():
    part = ir.Bar(x=(0.0,), height=(1.0,), bottom=(0.0,))
    group = ir.Group(kind="stack", marks=(part, part))
    chart = ir.Chart(axes=(ir.Axis("x", "bottom", "number"),), marks=(group,))
    assert write(chart, NoDodge()) == []
