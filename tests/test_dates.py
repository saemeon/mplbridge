"""Dates on an axis: values as drawn, limits as set, and whether they were set."""

import datetime

import matplotlib.dates as mdates
import matplotlib.units as munits
import numpy as np
import pandas as pd
import pytest
from matplotlib.figure import Figure

from chartbridge.read import read_axes


class PeriodStarts(mdates.DateConverter):
    """A converter that draws a pandas Period at its start, as some libraries do."""

    @staticmethod
    def convert(value, unit, axis):
        def number(v):
            if isinstance(v, pd.Period):
                return mdates.date2num(v.start_time.to_pydatetime())
            return mdates.DateConverter.convert(v, unit, axis)

        if isinstance(value, (list, tuple, np.ndarray)):
            return np.array([number(v) for v in value], dtype=float)
        return number(value)


@pytest.fixture
def periods_drawn_at_start(monkeypatch):
    monkeypatch.setitem(munits.registry, pd.Period, PeriodStarts())


def test_values_are_read_as_drawn(periods_drawn_at_start):
    ax = Figure().add_subplot()
    quarters = list(pd.period_range("2024Q1", periods=3, freq="Q"))
    ax.plot(quarters, [1.0, 2.0, 3.0])
    (line,) = read_axes(ax).marks
    # drawn at the starts of the quarters, not at their ends
    assert line.x == (
        datetime.datetime(2024, 1, 1),
        datetime.datetime(2024, 4, 1),
        datetime.datetime(2024, 7, 1),
    )


class MonthStarts(mdates.AutoDateLocator):
    """A locator whose inverse snaps every number to the start of its month."""

    def __crawl_values__(self, axis, numbers):
        dates = [mdates.num2date(n).replace(tzinfo=None) for n in numbers]
        return [d.replace(day=1, hour=0) for d in dates], "month"


def test_limits_are_not_snapped_by_the_inverse():
    ax = Figure().add_subplot()
    ax.plot([datetime.datetime(2024, 1, 1), datetime.datetime(2024, 3, 1)], [1, 2])
    ax.xaxis.set_major_locator(MonthStarts())
    ax.set_xlim(datetime.datetime(2023, 12, 15), datetime.datetime(2024, 3, 15))
    x = read_axes(ax).x
    assert x.limits == (datetime.datetime(2023, 12, 15), datetime.datetime(2024, 3, 15))
    assert x.time_unit == "month"


def test_autoscale_says_whether_limits_were_set():
    ax = Figure().add_subplot()
    ax.plot([0, 1], [0, 1])
    ax.set_ylim(-1, 2)
    chart = read_axes(ax)
    assert (chart.x.autoscale, chart.y.autoscale) == (True, False)
