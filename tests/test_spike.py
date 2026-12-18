"""The spike: reader -> chartir -> write into three targets."""

import datetime

import matplotlib
import numpy as np
import pytest
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import EllipseCollection
from matplotlib.figure import Figure

from chartbridge import ir
from chartbridge.client import RestChartClient, Target, Unsupported, merge
from chartbridge.clients.matplotlib_target import MatplotlibTarget
from chartbridge.clients.plotly_chart import PlotlyChart
from chartbridge.read import read_axes
from chartbridge.write import write

matplotlib.use("Agg")

DATES = np.array(["2024-01-01", "2024-02-01", "2024-03-01"], dtype="datetime64[D]")


def line_figure() -> Figure:
    fig = Figure(figsize=(4, 3), dpi=100)
    ax = fig.add_subplot()
    ax.plot(DATES, [1.0, 3.0, 2.0], label="prices")
    ax.plot(DATES, [2.0, 2.5, 1.5], "--", marker="o", color="#d62728", label="wages")
    ax.set_title("Two lines")
    ax.set_ylabel("index")
    ax.legend()
    return fig


def bar_figure() -> Figure:
    fig = Figure(figsize=(4, 3), dpi=100)
    ax = fig.add_subplot()
    ax.bar(["a", "b", "c"], [1.0, 2.0, 3.0], label="first")
    ax.bar(["a", "b", "c"], [2.0, 1.0, 0.5], bottom=[1.0, 2.0, 3.0], label="second")
    ax.legend()
    return fig


def pixels(fig: Figure) -> np.ndarray:
    canvas = FigureCanvasAgg(fig)
    canvas.draw()
    return np.asarray(canvas.buffer_rgba()).copy()


# reader ------------------------------------------------------------------------------


def test_read_lines_on_a_date_axis():
    chart = read_axes(line_figure().axes[0])
    assert chart.x.unit == "date"
    assert chart.y.unit == "number"
    first, second = chart.marks
    assert first.x == (
        datetime.datetime(2024, 1, 1),
        datetime.datetime(2024, 2, 1),
        datetime.datetime(2024, 3, 1),
    )
    assert first.y == (1.0, 3.0, 2.0)
    assert first.label == "prices"
    assert first.color == "#1f77b4ff"  # matplotlib's first default colour
    assert (second.dash, second.shape, second.color) == (
        "dashed",
        "circle",
        "#d62728ff",
    )
    assert chart.title == "Two lines"
    assert chart.y.label == "index"
    assert chart.legends
    assert isinstance(chart.x.limits[0], datetime.datetime)


def test_read_stacked_bars_on_a_category_axis():
    chart = read_axes(bar_figure().axes[0])
    assert chart.x.unit == "category"
    assert chart.x.categories == ("a", "b", "c")
    (group,) = chart.marks
    assert isinstance(group, ir.Group)
    assert group.kind == "stack"
    first, second = group.marks
    assert first.x == ("a", "b", "c")
    assert first.height == (1.0, 2.0, 3.0)
    assert second.bottom == (1.0, 2.0, 3.0)
    assert second.label == "second"


def test_bars_side_by_side_are_no_stack():
    fig = Figure()
    ax = fig.add_subplot()
    ax.bar([0, 1], [1, 2], width=0.4)
    ax.bar([0.4, 1.4], [2, 1], width=0.4)
    chart = read_axes(ax)
    (group,) = chart.marks
    assert group.kind == "dodge"


def test_unread_artists_are_listed():
    fig = Figure()
    ax = fig.add_subplot()
    ax.plot([0, 1], [0, 1])
    ax.plot([0, 1], [1, 0], transform=ax.transAxes)
    ax.add_collection(
        EllipseCollection(
            [1], [1], [0], offsets=[(0.5, 0.5)], offset_transform=ax.transData
        )
    )
    chart = read_axes(ax)
    assert len(chart.unread) == 2  # the line in axes fractions, the ellipses
    assert len(chart.marks) == 1


def test_guard_category_mapping_is_private_api():
    """The reader relies on `UnitData._mapping` (private): fail loudly if it changes."""
    fig = Figure()
    ax = fig.add_subplot()
    ax.bar(["x", "y"], [1, 2])
    assert dict(ax.xaxis.get_units()._mapping) == {"x": 0, "y": 1}


# matplotlib target: the round trip ---------------------------------------------------


@pytest.mark.parametrize("make", [line_figure, bar_figure])
def test_round_trip_gives_the_same_pixels(make):
    original = make()
    chart = read_axes(original.axes[0])
    target = MatplotlibTarget(figsize=tuple(original.get_size_inches()))
    target.ax.figure.set_dpi(original.get_dpi())
    problems = write(chart, target)
    assert problems == []
    before, after = pixels(original), pixels(target.ax.figure)
    assert before.shape == after.shape
    assert np.array_equal(before, after)


def test_round_trip_detects_a_change():
    """The pixel check must fail when the replay differs."""
    original = bar_figure()
    chart = read_axes(original.axes[0])
    target = MatplotlibTarget(figsize=(4, 3))
    target.ax.figure.set_dpi(100)
    write(chart, target)
    target.ax.set_title("changed")
    assert not np.array_equal(pixels(original), pixels(target.ax.figure))


# Plotly client -----------------------------------------------------------------------


def test_plotly_stacked_bars():
    chart = read_axes(bar_figure().axes[0])
    client = PlotlyChart()
    assert write(chart, client) == []
    config = client.to_config()
    assert config["layout"]["barmode"] == "relative"
    assert config["layout"]["showlegend"] is True
    assert config["layout"]["xaxis"]["range"] == pytest.approx([-0.5, 2.5], abs=0.2)
    first, second = config["data"]
    assert first == {
        "type": "bar",
        "x": ["a", "b", "c"],
        "y": [1.0, 2.0, 3.0],
        "marker": {"color": "rgba(31, 119, 180, 1)"},
        "name": "first",
    }
    assert "base" not in second  # Plotly stacks itself
    assert second["y"] == [2.0, 1.0, 0.5]
    assert client.to_data() is None
    client.to_figure()  # Plotly accepts it


def test_plotly_lines_on_dates():
    chart = read_axes(line_figure().axes[0])
    client = PlotlyChart()
    assert write(chart, client) == []
    prices, wages = client.to_config()["data"]
    assert prices["x"] == [
        "2024-01-01T00:00:00",
        "2024-02-01T00:00:00",
        "2024-03-01T00:00:00",
    ]
    assert prices["line"] == {
        "color": "rgba(31, 119, 180, 1)",
        "width": 2.0,
        "dash": "solid",
    }
    assert wages["mode"] == "lines+markers"
    assert wages["line"]["dash"] == "dash"
    assert client.to_config()["layout"]["title"] == {"text": "Two lines"}
    client.to_figure()


# problems channel --------------------------------------------------------------------


class LinesOnly(Target):
    def __init__(self):
        self.lines = []

    def line(self, x, y, **style):
        self.lines.append((x, y))
        return self


def test_what_a_target_cannot_show_becomes_a_problem():
    chart = read_axes(bar_figure().axes[0])
    problems = write(chart, LinesOnly())
    # the stack falls back to its two bar series, each refused, then the legend
    assert problems == [
        "LinesOnly cannot show bars",
        "LinesOnly cannot show bars",
        "LinesOnly cannot set x limits",
        "LinesOnly cannot set y limits",
        "LinesOnly cannot show a legend",
    ]


def test_strict_raises_on_the_first_problem():
    chart = read_axes(bar_figure().axes[0])
    with pytest.raises(ValueError, match="cannot show bars"):
        write(chart, LinesOnly(), strict=True)


# REST client with a fake service -----------------------------------------------------


class FakeService(RestChartClient):
    """A client of an in-memory chart service: series entries plus a row table."""

    store: dict = {}  # noqa: RUF012

    def __init__(self):
        super().__init__()
        self._series = []
        self._rows = []

    def line(self, mark):
        key = mark.label or f"line-{len(self._series) + 1}"
        self._series.append({"key": key, "type": "line", "color": mark.color})
        self._rows += [
            {"series": key, "x": str(a), "y": b}
            for a, b in zip(mark.x, mark.y, strict=True)
        ]
        return self

    def set_title(self, title):
        self._title = title
        return self

    def _config(self):
        built = {}
        if self._series:
            built["series"] = self._series
        if getattr(self, "_title", None):
            built["title"] = self._title
        return built

    def _data(self):
        return (self._raw_data or []) + self._rows

    @classmethod
    def _send(cls, action, chart_id, config=None, data=None, **options):
        if action == "get":
            return cls.store[chart_id]
        if action == "create":
            new_id = str(len(cls.store) + 1)
            cls.store[new_id] = (config, data)
            return new_id
        if action == "update":
            cls.store[chart_id] = (config, data)
            return None
        if action == "duplicate":
            new_id = str(len(cls.store) + 1)
            cls.store[new_id] = cls.store[chart_id]
            return new_id
        if action == "export":
            return f"{options['format']}:{chart_id}".encode()
        return None


def test_loaded_config_keeps_unknown_keys_through_changes():
    config = {
        "title": "old",
        "theme": {"dark": True, "font": "serif"},
        "series": [{"key": "a", "type": "line", "custom": 7}],
        "vendor_option": [1, 2],
    }
    client = FakeService.from_config(config, [{"series": "a", "x": "1", "y": 1.0}])
    client.update_config(
        {"theme": {"dark": None}, "series": [{"key": "a", "color": "red"}]}
    )
    out = client.to_config()
    assert out == {
        "title": "old",
        "theme": {"font": "serif"},
        "series": [{"key": "a", "type": "line", "custom": 7, "color": "red"}],
        "vendor_option": [1, 2],
    }
    assert config["theme"] == {"dark": True, "font": "serif"}  # the input is unchanged


def test_written_chart_goes_to_the_service_and_back():
    FakeService.store = {}
    chart = read_axes(line_figure().axes[0])
    client = FakeService.from_chart(chart)
    assert "FakeService cannot set y limits" in client.problems
    with pytest.raises(ValueError, match="has problems"):
        client.create()  # strict by default
    client.create(strict=False)
    assert client.chart_id == "1"
    loaded = FakeService.get("1")
    assert loaded.to_config() == client.to_config()
    assert loaded.to_data() == client.to_data()
    loaded.update_config({"title": "new"}).update(strict=False)
    assert FakeService.store["1"][0]["title"] == "new"
    copy = loaded.duplicate()
    assert copy.chart_id == "2"
    assert loaded.export_png() == b"png:1"


def test_update_config_takes_a_function_and_overwrite():
    client = FakeService.from_config({"theme": {"dark": True, "font": "serif"}})
    client.update_config({"theme": {"font": "sans"}}, overwrite=True)
    client.update_config(lambda c: {**c, "extra": 1})
    assert client.to_config() == {"theme": {"font": "sans"}, "extra": 1}
    with pytest.raises(TypeError):
        client.update_config(3)


def test_merge_by_key_and_none_removes():
    base = {"s": [{"key": "a", "v": 1}, {"key": "b", "v": 2}], "x": 1}
    change = {"s": [{"key": "b", "v": None}, {"key": "c", "v": 3}], "x": None}
    assert merge(base, change) == {
        "s": [{"key": "a", "v": 1}, {"key": "b"}, {"key": "c", "v": 3}]
    }


def test_unsupported_is_raised_by_the_protocol():
    with pytest.raises(Unsupported):
        Target().line(ir.Line(x=(0.0,), y=(0.0,)))


def test_line_with_names_on_y_is_read():
    fig = Figure()
    ax = fig.add_subplot()
    ax.plot([1, 2], ["low", "high"])
    (line,) = read_axes(ax).marks
    assert line.y == ("low", "high")
    assert read_axes(ax).y.categories == ("low", "high")


def test_line_alpha_is_kept():
    fig = Figure()
    ax = fig.add_subplot()
    ax.plot([1, 2], [1, 2], color="blue", alpha=0.25)
    (line,) = read_axes(ax).marks
    assert line.color == "#0000ff40"  # 0.25 * 255 = 63.75, rounded to 64
