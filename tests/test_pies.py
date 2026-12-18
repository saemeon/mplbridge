"""Pies and rings."""

import pytest
from conftest import small_figure

from chartbridge import ir
from chartbridge.read import read_axes


def ring():
    fig, ax = small_figure()
    ax.pie([3, 2, 1], labels=["a", "b", "c"], startangle=90, wedgeprops={"width": 0.4})
    ax.legend()
    return fig


def clockwise():
    fig, ax = small_figure()
    ax.pie(
        [1, 1, 2], colors=["red", "green", "blue"], counterclock=False, autopct="%.0f%%"
    )
    return fig


def test_read_ring():
    chart = read_axes(ring().axes[0])
    pie = chart.marks[0]
    assert pie.kind == "pie"
    first, second, _third = pie.marks
    assert isinstance(first, ir.Arc)
    assert (first.theta, first.theta2) == (90.0, 270.0)  # 3 of 6 parts: half
    assert (second.theta, second.theta2) == (270.0, pytest.approx(390.0))
    assert first.inner_radius == pytest.approx(0.6)
    assert [m.label for m in pie.marks] == ["a", "b", "c"]
    assert [m.text for m in chart.marks[1:]] == ["a", "b", "c"]  # the labels


def test_ring_round_trip(round_trip):
    assert round_trip(ring()) == []


def test_clockwise_round_trip(round_trip):
    assert round_trip(clockwise()) == []


def test_ring_plotly(to_plotly):
    (pie,) = to_plotly(ring())["data"]
    assert pie["values"] == pytest.approx([0.5, 1 / 3, 1 / 6])
    assert pie["hole"] == pytest.approx(0.6)
    assert (pie["direction"], pie["rotation"]) == ("counterclockwise", 0.0)


def test_clockwise_plotly(to_plotly):
    (pie,) = to_plotly(clockwise())["data"]
    assert pie["direction"] == "clockwise"
    assert pie["rotation"] == 90.0  # matplotlib starts at 3 o'clock
    assert pie["marker"]["colors"][0] == "rgba(255, 0, 0, 1)"
