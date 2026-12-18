"""Periods: the inverse of an axis's conversion, from pandas or from a library."""

import datetime

import matplotlib.dates as mdates
import pytest
from conftest import small_figure

from chartbridge.read import read_axes

pd = pytest.importorskip("pandas", reason="pandas plots periods on its own axis")

QUARTERS = [datetime.datetime(2024, month, 1) for month in (1, 4, 7)]


def pandas_quarters():
    fig, ax = small_figure()
    index = pd.period_range("2024Q1", periods=3, freq="Q")
    pd.Series([1.0, 3.0, 2.0], index=index).plot(ax=ax)
    return fig


def test_read_pandas_quarters():
    chart = read_axes(pandas_quarters().axes[0])
    (line,) = chart.marks
    assert line.x == tuple(QUARTERS)  # not the period numbers 216, 217, 218
    assert chart.x.unit == "date"
    assert chart.x.time_unit == "quarter"
    assert chart.x.limits == (QUARTERS[0], QUARTERS[-1])
    assert chart.unread == ()


def test_read_pandas_regular_dates():
    _fig, ax = small_figure()
    index = pd.date_range("2024-01-01", periods=3, freq="MS")
    pd.Series([1.0, 3.0, 2.0], index=index).plot(ax=ax)
    chart = read_axes(ax)
    assert chart.marks[0].x == (
        datetime.datetime(2024, 1, 1),
        datetime.datetime(2024, 2, 1),
        datetime.datetime(2024, 3, 1),
    )
    assert chart.x.time_unit == "month"


def test_read_pandas_dates_by_matplotlib():
    _fig, ax = small_figure()
    index = pd.date_range("2024-01-01", periods=2, freq="MS")
    pd.Series([1.0, 3.0], index=index).plot(ax=ax, x_compat=True)
    chart = read_axes(ax)
    assert chart.x.unit == "date"  # pandas' own DateConverter
    assert chart.x.time_unit is None


def test_pandas_quarters_plotly(to_plotly):
    (trace,) = to_plotly(pandas_quarters())["data"]
    assert trace["x"][0] == "2024-01-01T00:00:00"
    assert (trace["xperiod"], trace["xperiodalignment"]) == ("M3", "start")


class NotedFormatter(mdates.AutoDateFormatter):
    """A library's formatter that knows which date numbers stand for quarters."""

    def __init__(self, locator, quarters):
        super().__init__(locator)
        self.noted = {mdates.date2num(q) for q in quarters}

    def __crawl_values__(self, axis, numbers):
        dates = [mdates.num2date(n).replace(tzinfo=None) for n in numbers]
        return dates, ("quarter" if all(n in self.noted for n in numbers) else None)


def noted(mixed):
    fig, ax = small_figure()
    ax.plot(QUARTERS, [1.0, 3.0, 2.0])
    if mixed:
        ax.plot([datetime.datetime(2024, 2, 14)], [2.0], marker="o")
    locator = ax.xaxis.get_major_locator()
    ax.xaxis.set_major_formatter(NotedFormatter(locator, QUARTERS))
    return fig


def test_library_inverse():
    chart = read_axes(noted(mixed=False).axes[0])
    assert chart.x.time_unit == "quarter"
    assert chart.marks[0].x == tuple(QUARTERS)


def test_annotations_do_not_decide_the_time_unit():
    fig = noted(mixed=False)
    fig.axes[0].axvline(datetime.datetime(2024, 2, 14))  # not a quarter start
    chart = read_axes(fig.axes[0])
    assert chart.x.time_unit == "quarter"
    assert chart.unread == ()


def test_periods_and_dates_mixed():
    chart = read_axes(noted(mixed=True).axes[0])
    assert chart.x.time_unit is None
    assert chart.unread == ("periods and dates mixed on the x axis: read as dates",)
    assert chart.marks[1].x == (datetime.datetime(2024, 2, 14),)
