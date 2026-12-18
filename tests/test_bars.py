"""Bars: horizontal, side by side, stacks with negative parts."""

import datetime

import matplotlib.dates as mdates
from conftest import small_figure

from chartbridge import ir
from chartbridge.read import read_axes


def horizontal():
    fig, ax = small_figure()
    ax.barh(["north", "south", "east"], [3.0, 1.5, 2.0], color="#2ca02c", label="sales")
    ax.legend()
    return fig


def dodged():
    fig, ax = small_figure()
    ax.bar([-0.2, 0.8, 1.8], [1.0, 2.0, 3.0], width=0.4, label="2023")
    ax.bar([0.2, 1.2, 2.2], [2.0, 1.0, 2.5], width=0.4, label="2024")
    ax.legend()
    return fig


def up_and_down():
    fig, ax = small_figure()
    ax.bar(["a", "b"], [2.0, -1.0], label="one")
    ax.bar(["a", "b"], [-1.5, 3.0], label="two")  # matplotlib's bars start at 0
    ax.bar(["a", "b"], [1.0, -2.0], bottom=[2.0, -1.0], label="three")
    return fig


def test_read_horizontal_bars():
    chart = read_axes(horizontal().axes[0])
    (bar,) = chart.marks
    assert bar.orient == "horizontal"
    assert chart.y.unit == "category"
    assert bar.x == ("north", "south", "east")
    assert bar.height == (3.0, 1.5, 2.0)
    assert bar.bottom == (0.0, 0.0, 0.0)
    assert bar.width == 0.8


def test_horizontal_round_trip(round_trip):
    assert round_trip(horizontal()) == []


def test_horizontal_plotly(to_plotly):
    (trace,) = to_plotly(horizontal())["data"]
    assert trace["orientation"] == "h"
    assert trace["y"] == ["north", "south", "east"]
    assert trace["x"] == [3.0, 1.5, 2.0]


def test_read_dodged_bars():
    chart = read_axes(dodged().axes[0])
    (group,) = chart.marks
    assert group.kind == "dodge"
    # both parts stand at the shared positions; the client sets them apart
    assert group.marks[0].x == group.marks[1].x == (0.0, 1.0, 2.0)


def test_dodged_round_trip(round_trip):
    assert round_trip(dodged()) == []


def test_dodged_plotly(to_plotly):
    config = to_plotly(dodged())
    assert config["layout"]["barmode"] == "group"
    first, second = config["data"]
    assert first["x"] == second["x"] == [0.0, 1.0, 2.0]  # the middles
    assert second["y"] == [2.0, 1.0, 2.5]


def test_bars_of_unequal_width_are_not_dodged():
    _fig, ax = small_figure()
    ax.bar([-0.2, 0.8], [1.0, 2.0], width=0.4)
    ax.bar([0.2, 1.2], [2.0, 1.0], width=0.3)
    assert all(isinstance(m, ir.Bar) for m in read_axes(ax).marks)


def test_read_stack_with_negative_parts():
    chart = read_axes(up_and_down().axes[0])
    (group,) = chart.marks
    assert group.kind == "stack"
    assert [m.label for m in group.marks] == ["one", "two", "three"]


def test_stack_with_negative_parts_round_trip(round_trip):
    assert round_trip(up_and_down()) == []


def test_overlapping_bars_are_no_stack():
    _fig, ax = small_figure()
    ax.bar(["a", "b"], [2.0, 1.0])
    ax.bar(["a", "b"], [1.0, 3.0], bottom=[0.5, 0.5])
    assert all(isinstance(m, ir.Bar) for m in read_axes(ax).marks)


def test_bars_between_categories_are_unread():
    _fig, ax = small_figure()
    ax.bar(["a", "b"], [1.0, 2.0])
    ax.bar([0.4, 1.4], [1.0, 2.0], width=0.4)
    chart = read_axes(ax)
    assert len(chart.marks) == 1
    assert chart.unread == ("bars between category positions (_container1)",)


def one_up_one_down():
    fig, ax = small_figure()
    ax.bar(["a", "b", "c"], [2.0, -1.0, 1.0], label="exports")
    ax.bar(["a", "b", "c"], [-1.5, 3.0, -0.5], label="imports")
    return fig


def test_read_stack_of_one_up_and_one_down():
    (group,) = read_axes(one_up_one_down().axes[0]).marks
    assert group.kind == "stack"
    assert [m.label for m in group.marks] == ["exports", "imports"]


def test_stack_of_one_up_and_one_down_round_trip(round_trip):
    assert round_trip(one_up_one_down()) == []


def by_name():
    fig, ax = small_figure()
    ax.xaxis.update_units(["north", "south", "east"])  # a category axis
    for move, label in ((-0.2, "2023"), (0.2, "2024")):
        ax.bar([i + move for i in range(3)], [1.0, 2.0, 3.0], width=0.4, label=label)
    return fig


def test_read_dodge_on_names():
    chart = read_axes(by_name().axes[0])
    assert chart.x.unit == "category"
    (group,) = chart.marks
    assert group.kind == "dodge"
    assert group.marks[0].x == group.marks[1].x == ("north", "south", "east")
    assert chart.unread == ()


def test_dodge_on_names_round_trip(round_trip):
    assert round_trip(by_name()) == []


def test_dodge_on_names_plotly(to_plotly):
    first, second = to_plotly(by_name())["data"]
    assert first["x"] == second["x"] == ["north", "south", "east"]


def test_dodge_parts_are_in_place_order():
    _fig, ax = small_figure()
    ax.bar([0.2, 1.2], [2.0, 1.0], width=0.4, label="right")  # drawn first
    ax.bar([-0.2, 0.8], [1.0, 2.0], width=0.4, label="left")
    (group,) = read_axes(ax).marks
    assert [m.label for m in group.marks] == ["left", "right"]


class MonthStarts(mdates.AutoDateLocator):
    """A locator whose inverse snaps every number to the start of its month."""

    def __crawl_values__(self, axis, numbers):
        dates = [mdates.num2date(n).replace(tzinfo=None) for n in numbers]
        return [d.replace(day=1, hour=0, minute=0) for d in dates], "month"


def by_month():
    fig, ax = small_figure()
    months = [datetime.datetime(2024, m, 1) for m in (1, 2, 3)]
    numbers = mdates.date2num(months)
    ax.xaxis.update_units(months)
    for move, label in ((-5, "a"), (5, "b")):
        ax.bar(numbers + move, [1.0, 2.0, 3.0], width=10, label=label)
    ax.xaxis.set_major_locator(MonthStarts())
    return fig


def test_read_dodge_on_months():
    chart = read_axes(by_month().axes[0])
    (group,) = chart.marks
    assert group.kind == "dodge"
    months = tuple(datetime.datetime(2024, m, 1) for m in (1, 2, 3))
    assert group.marks[0].x == group.marks[1].x == months
    assert chart.x.time_unit == "month"


def test_dodge_on_months_round_trip(round_trip):
    assert round_trip(by_month()) == []
