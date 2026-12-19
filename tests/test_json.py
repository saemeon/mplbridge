"""The JSON form of chartir: golden fixtures and the version check."""

import dataclasses
import datetime
import json
import math
from pathlib import Path

import numpy as np
import pytest
from matplotlib.figure import Figure

from mplbridge import ir
from mplbridge.read import read_figure

GOLDEN = Path(__file__).parent / "golden"


def line_figure(legend=False):
    """The figure of the golden fixtures; 0.2 was written by hand.

    With `legend`, the figure of 0.3, which adds a legend in the top-left corner.
    """
    fig = Figure(figsize=(4, 3))
    ax = fig.add_subplot()
    dates = np.array(["2024-01-01", "2024-02-01", "2024-03-01"], dtype="datetime64[D]")
    ax.plot(
        dates,
        [1.0, np.nan, 4.0],
        "--o",
        color="red",
        alpha=0.5,
        linewidth=2,
        markersize=4,
        label="prices",
    )
    ax.set_xlim(datetime.datetime(2024, 1, 1), datetime.datetime(2024, 3, 1))
    ax.set_ylim(0, 5)
    ax.set_ylabel("index")
    ax.set_title("Prices")
    if legend:
        ax.legend(loc="upper left")
    return fig


def test_reader_gives_the_golden_fixture():
    expected = json.loads((GOLDEN / "line-0.5.chartir.json").read_text())
    assert ir.to_dict(read_figure(line_figure(legend=True))) == expected


def test_golden_legend():
    figure = ir.from_json((GOLDEN / "line-0.5.chartir.json").read_text())
    (legend,) = figure.charts[0].legends
    assert legend.entries == (
        ir.LegendEntry("prices", "line", "#ff000080", "dashed", "circle"),
    )
    # 4 x 3 inches at 100 dpi, axes box 0.125-0.9 x 0.11-0.88 (310 x 231 px):
    # the legend stands 0.5 font size (10 pt = 13.9 px) from the top-left corner
    pad = 0.5 * 10 * 100 / 72
    assert legend.orient == "top-left"
    assert legend.x == pytest.approx(pad / 310, abs=1e-6)
    assert legend.y == pytest.approx(1 - pad / 231, abs=1e-6)


def test_version_02_reads_with_its_legend():
    data = json.loads((GOLDEN / "line-0.2.chartir.json").read_text())
    assert ir.from_dict(data).charts[0].legends == ()
    data["charts"][0].update(legend=True, legend_order=["prices"])
    (legend,) = ir.from_dict(data).charts[0].legends
    assert legend.entries == (ir.LegendEntry("prices", "line", "#ff000080"),)


def test_golden_fixture_reads_back():
    text = (GOLDEN / "line-0.5.chartir.json").read_text()
    figure = ir.from_json(text)
    (chart,) = figure.charts
    (line,) = chart.marks
    assert chart.x.limits == (
        datetime.datetime(2024, 1, 1),
        datetime.datetime(2024, 3, 1),
    )
    assert line.x[1] == datetime.datetime(2024, 2, 1)
    assert math.isnan(line.y[1])  # a missing number is null in JSON, NaN in chartir
    assert (line.dash, line.shape, line.size) == ("dashed", "circle", 16.0)
    assert ir.to_dict(figure) == json.loads(text)


def test_json_keeps_empty_cells_and_groups():
    heatmap = ir.Heatmap(
        x=(0.5,),
        y=(0.5, 1.5),
        values=((1.0,), (None,)),
        xedges=(0.0, 1.0),
        yedges=(0.0, 1.0, 2.0),
        colors=(("#ff0000ff",), (None,)),
        scale=ir.Scale("threshold", (0.0, 2.0), ("#ff0000ff",), ("0 to 2",)),
    )
    chart = ir.Chart(
        axes=(ir.Axis("x"), ir.Axis("y", "left")),
        marks=(ir.Group("mylib.waterfall", (heatmap,)),),
    )
    assert ir.from_json(ir.to_json(chart)) == chart


def test_other_major_version_is_refused():
    data = json.loads((GOLDEN / "line-0.3.chartir.json").read_text())
    data["version"] = "1.0"
    with pytest.raises(ValueError, match="cannot be read"):
        ir.from_dict(data)


def test_json_text_is_standard():
    text = ir.to_json(read_figure(line_figure()))
    assert "NaN" not in text  # JavaScript's JSON.parse refuses NaN


def test_version_03_reads_as_04_without_change():
    old = ir.from_json((GOLDEN / "line-0.3.chartir.json").read_text())
    new = ir.from_json((GOLDEN / "line-0.4.chartir.json").read_text())
    assert old.version == "0.3"
    assert old.charts[0].grid_position is None  # new in 0.4
    charts = tuple(
        dataclasses.replace(c, grid_position=(0, 1, 0, 1), grid_shape=(1, 1))
        for c in old.charts
    )
    assert dataclasses.replace(old, version="0.4", charts=charts) == new


def test_golden_group_attrs():
    chart = ir.from_json((GOLDEN / "group-0.4.chartir.json").read_text())
    histogram, waterfall = chart.marks
    assert histogram.kind == "histogram"
    assert histogram.attrs == {"bins": (0.0, 1.0, 2.0), "counts": ((3, 1),)}
    assert waterfall.attrs == {"steps": ("start", "change", "end"), "total": 4.5}
    assert waterfall.marks == ()
    assert ir.from_json(ir.to_json(chart)) == chart


def test_group_attrs_keep_lists_as_tuples_and_default_to_empty():
    group = ir.Group("mylib.waterfall", (), attrs={"steps": [1, [2, 3]]})
    assert group.attrs == {"steps": (1, (2, 3))}
    assert ir.Group("stack", ()).attrs == {}
    assert ir.to_dict(group)["attrs"] == {"steps": [1, [2, 3]]}
    assert ir.from_dict(ir.to_dict(group)) == group


@pytest.mark.parametrize(
    ("template", "expected"),
    [
        ("{x:,.1f}", ir.Format("fixed", 1, 1.0, ",", "", "", ",.1f")),
        ("{x:.0%}", ir.Format("percent", 0, 100.0, "", "", "", ".0%")),
        ("{x:%}", ir.Format("percent", 6, 100.0, "", "", "", "%")),
        ("{x:d} kg", ir.Format("integer", 0, 1.0, "", "", " kg", "d")),
        ("CHF {x:_.2f}", ir.Format("fixed", 2, 1.0, "_", "CHF ", "", "_.2f")),
        ("{x:+.3e}", ir.Format("exponent", 3, 1.0, "", "", "", "+.3e")),
        ("{x:.3g}", ir.Format("general", None, 1.0, "", "", "", ".3g")),
        ("{x}", ir.Format("general", None, 1.0, "", "", "", "")),
        ("{x:x}", ir.Format("other", None, 1.0, "", "", "", "x")),
        ("%Y-%m", ir.Format("date", None, 1.0, "", "", "", "%Y-%m")),
        ("Q {x:%Y}", ir.Format("date", None, 1.0, "", "Q ", "", "%Y")),
    ],
)
def test_parse_format(template, expected):
    assert ir.parse_format(template) == expected


@pytest.mark.parametrize("template", ["{y:.1f}", "{x:.1f} {x:.2f}", "{x:.1q}", "plain"])
def test_parse_format_refuses_other_texts(template):
    with pytest.raises(ValueError, match="format"):
        ir.parse_format(template)


def test_version_04_reads_as_05_without_change():
    old = ir.from_json((GOLDEN / "line-0.4.chartir.json").read_text())
    new = ir.from_json((GOLDEN / "line-0.5.chartir.json").read_text())
    assert old.version == "0.4"
    assert old.charts[0].attrs == {}  # new in 0.5
    assert old.charts[0].x.attrs == {}
    assert dataclasses.replace(old, version="0.5") == new


def test_golden_chart_and_axis_attrs():
    chart = ir.from_json((GOLDEN / "attrs-0.5.chartir.json").read_text())
    assert chart.attrs == {
        "mylib.language": "de",
        "mylib.source": {"name": "survey", "year": 2024},
    }
    assert chart.x.attrs == {
        "mylib.date_format": "%b %Y",
        "mylib.weekdays": (0, 1, 2, 3, 4),
    }
    assert chart.y.attrs == {"mylib.width": 0.12}
    assert ir.from_json(ir.to_json(chart)) == chart


def test_chart_and_axis_attrs_keep_lists_as_tuples_and_default_to_empty():
    axis = ir.Axis("x", attrs={"mylib.weekdays": [0, [1, 2]]})
    chart = ir.Chart(axes=(axis, ir.Axis("y", "left")), attrs={"mylib.tags": ["a"]})
    assert axis.attrs == {"mylib.weekdays": (0, (1, 2))}
    assert chart.attrs == {"mylib.tags": ("a",)}
    assert ir.Axis("x").attrs == {}
    assert ir.Chart(axes=()).attrs == {}
    assert ir.to_dict(chart)["attrs"] == {"mylib.tags": ["a"]}
    assert ir.to_dict(axis)["attrs"] == {"mylib.weekdays": [0, [1, 2]]}


def test_chart_and_axis_attrs_survive_replace_and_leave_the_hash():
    axis = ir.Axis("x", attrs={"mylib.width": 0.12})
    chart = ir.Chart(axes=(axis, ir.Axis("y", "left")), attrs={"mylib.language": "de"})
    moved = dataclasses.replace(chart, title="Prices").replace_axis(
        dataclasses.replace(axis, label="year")
    )
    assert moved.attrs == {"mylib.language": "de"}
    assert moved.x.attrs == {"mylib.width": 0.12}
    # attrs are dicts, so they stay out of the hash, as Group.attrs
    assert hash(chart) == hash(dataclasses.replace(chart, attrs={"mylib.x": 1}))
    assert hash(axis) == hash(ir.Axis("x"))


def test_reader_leaves_chart_and_axis_attrs_empty():
    figure = read_figure(line_figure(legend=True))
    (chart,) = figure.charts
    assert chart.attrs == {}
    assert all(axis.attrs == {} for axis in chart.axes)


def test_filter_attrs_reach_the_json_form():
    def note_language(ax, chart):
        x = dataclasses.replace(chart.x, attrs={"mylib.date_format": "%b %Y"})
        chart = dataclasses.replace(chart, attrs={"mylib.language": "de"})
        return chart.replace_axis(x)

    figure = read_figure(line_figure(), filters=[note_language])
    back = ir.from_json(ir.to_json(figure))
    assert back.charts[0].attrs == {"mylib.language": "de"}
    assert back.charts[0].x.attrs == {"mylib.date_format": "%b %Y"}
