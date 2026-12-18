"""Seaborn's legends: names and classes live in its legend handles."""

import pandas as pd
import pytest
from conftest import small_figure

from chartbridge.read import read_axes

sns = pytest.importorskip("seaborn", reason="seaborn is a test dependency")

DATA = pd.DataFrame(
    {
        "x": [1, 2, 3, 1, 2, 3],
        "y": [1.0, 2.0, 3.0, 2.0, 3.0, 1.0],
        "kind": ["a", "a", "a", "b", "b", "b"],
        "size": ["s", "t", "s", "t", "s", "t"],
    }
)


def test_scatter_hue_and_style():
    _fig, ax = small_figure()
    sns.scatterplot(DATA, x="x", y="y", hue="kind", style="size", ax=ax)
    chart = read_axes(ax)
    (legend,) = chart.legends
    groups = [(e.group, e.label) for e in legend.entries]
    assert groups == [("kind", "a"), ("kind", "b"), ("size", "s"), ("size", "t")]
    (points,) = chart.marks
    assert points.classes == ("a", "a", "a", "b", "b", "b")


def test_lines_with_hue_are_named():
    _fig, ax = small_figure()
    sns.lineplot(DATA, x="x", y="y", hue="kind", ax=ax)
    chart = read_axes(ax)
    lines = [m.label for m in chart.marks if type(m).__name__ == "Line"]
    assert lines == ["a", "b"]
    assert chart.unread == ()


def test_bars_with_hue_are_named():
    _fig, ax = small_figure()
    sns.barplot(DATA, x="x", y="y", hue="kind", errorbar=None, ax=ax)
    chart = read_axes(ax)
    bars = [m for m in chart.marks if type(m).__name__ == "Bar"]
    if not bars:  # a dodge group of bars
        bars = list(chart.marks[0].marks)
    assert [b.label for b in bars] == ["a", "b"]
    assert [e.symbol for e in chart.legends[0].entries] == ["bar", "bar"]
