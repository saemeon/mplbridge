"""Error bars: alone, on a line, on bars."""

import pytest
from conftest import small_figure

from chartbridge import ir
from chartbridge.read import read_axes


def on_a_line():
    fig, ax = small_figure()
    ax.errorbar(
        [1, 2, 3],
        [2.0, 3.0, 2.5],
        yerr=[[0.5, 0.2, 0.3], [0.4, 0.4, 0.4]],
        fmt="-o",
        capsize=4,
        label="estimate",
    )
    ax.legend()
    return fig


def alone():
    fig, ax = small_figure()
    ax.errorbar([1, 2], [1.0, 2.0], xerr=0.3, yerr=0.5, fmt="none", ecolor="gray")
    return fig


def on_dodged_bars():
    fig, ax = small_figure()
    ax.bar([-0.2, 0.8], [1.0, 2.0], width=0.4, yerr=[0.2, 0.3], capsize=3, label="a")
    ax.bar([0.2, 1.2], [1.5, 1.0], width=0.4, yerr=0.1, capsize=3, label="b")
    ax.legend()
    return fig


def test_read_errors_on_a_line():
    (group,) = read_axes(on_a_line().axes[0]).marks
    assert group.kind == "with_errors"
    line, errors = group.marks
    assert line.label == "estimate"
    assert line.shape == "circle"
    assert errors.x == (1.0, 2.0, 3.0)
    assert errors.y == (2.0, 3.0, 2.5)
    assert errors.ylow == pytest.approx((1.5, 2.8, 2.2))
    assert errors.yhigh == pytest.approx((2.4, 3.4, 2.9))
    assert errors.xlow == ()
    assert errors.capsize == 4.0


def test_errors_on_a_line_round_trip(round_trip):
    assert round_trip(on_a_line()) == []


def test_errors_on_a_line_plotly(to_plotly):
    (trace,) = to_plotly(on_a_line())["data"]
    assert trace["mode"] == "lines+markers"
    error = trace["error_y"]
    assert error["array"] == pytest.approx([0.4, 0.4, 0.4])
    assert error["arrayminus"] == pytest.approx([0.5, 0.2, 0.3])
    assert "error_x" not in trace


def test_read_errors_alone():
    (errors,) = read_axes(alone().axes[0]).marks
    assert isinstance(errors, ir.ErrorBar)
    assert errors.x == (1.0, 2.0)
    assert errors.xlow == pytest.approx((0.7, 1.7))
    assert errors.ylow == (0.5, 1.5)
    assert errors.color == "#808080ff"


def test_errors_alone_round_trip(round_trip):
    assert round_trip(alone()) == []


def test_read_errors_on_dodged_bars():
    (dodge,) = read_axes(on_dodged_bars().axes[0]).marks
    assert dodge.kind == "dodge"
    first, _second = dodge.marks
    assert first.kind == "with_errors"
    bar, errors = first.marks
    assert errors.y == bar.height  # the tops of bars that start at 0
    assert errors.yhigh == pytest.approx((1.2, 2.3))


def test_errors_on_dodged_bars_round_trip(round_trip):
    assert round_trip(on_dodged_bars()) == []


def test_errors_on_dodged_bars_plotly(to_plotly):
    config = to_plotly(on_dodged_bars())
    assert config["layout"]["barmode"] == "group"
    first, second = config["data"]
    assert first["x"] == [0.0, 1.0]
    assert first["error_y"]["array"] == pytest.approx([0.2, 0.3])
    assert second["error_y"]["arrayminus"] == pytest.approx([0.1, 0.1])


def every_second():
    fig, ax = small_figure()
    ax.errorbar([0, 1, 2, 3], [1, 2, 3, 4], yerr=0.5, capsize=3, errorevery=2)
    return fig


def test_read_errorevery():
    (group,) = read_axes(every_second().axes[0]).marks
    line, errors = group.marks
    assert line.x == (0.0, 1.0, 2.0, 3.0)
    assert (errors.x, errors.y) == ((0.0, 2.0), (1.0, 3.0))
    assert (errors.ylow, errors.yhigh) == ((0.5, 2.5), (1.5, 3.5))


def test_errorevery_round_trip(round_trip):
    assert round_trip(every_second()) == []


def test_errorevery_on_dodged_bars():
    _fig, ax = small_figure()
    for move in (-0.2, 0.2):
        ax.bar(
            [i + move for i in range(4)],
            [1, 2, 3, 4],
            width=0.4,
            yerr=0.5,
            error_kw={"errorevery": (1, 2)},
        )
    (dodge,) = read_axes(ax).marks
    _bar, errors = dodge.marks[0].marks
    assert errors.x == (1.0, 3.0)  # the shared positions with errors
    assert errors.ylow == (1.5, 3.5)


def test_limits_are_read_as_flags():
    _fig, ax = small_figure()
    ax.errorbar(
        [1, 2, 3],
        [1, 2, 3],
        yerr=0.5,
        xerr=0.2,
        lolims=[True, False, False],
        uplims=[False, True, False],
        xlolims=[False, False, True],
        capsize=3,
    )
    chart = read_axes(ax)
    (group,) = chart.marks
    errors = group.marks[1]
    # matplotlib draws a limit from the value towards its arrow only
    assert errors.ylow == (1.0, 1.5, 2.5)
    assert errors.yhigh == (1.5, 2.0, 3.5)
    assert errors.lolims == (True, False, False)
    assert errors.uplims == (False, True, False)
    assert errors.xlolims == (False, False, True)
    assert errors.xuplims == ()
    assert errors.capsize == 3
    assert chart.unread == ()


def test_limits_round_trip(round_trip):
    fig, ax = small_figure()
    ax.errorbar([1, 2, 3], [1, 2, 3], yerr=0.5, lolims=[True, False, True], capsize=3)
    ax.errorbar([1, 2, 3], [2, 3, 4], xerr=0.3, xuplims=True, fmt="none")
    assert round_trip(fig) == []


def test_plotly_refuses_limits():
    from chartbridge.clients.plotly_chart import PlotlyChart
    from chartbridge.write import write

    _fig, ax = small_figure()
    ax.errorbar([1, 2], [1, 2], yerr=0.5, lolims=True)
    problems = write(read_axes(ax), PlotlyChart())
    assert any("cannot show limit arrows" in p for p in problems)
