"""Step lines, stairs and stems."""

from conftest import small_figure

from chartbridge import ir
from chartbridge.read import read_axes


def step_lines():
    fig, ax = small_figure()
    ax.step([0, 1, 2, 3], [1, 3, 2, 2], where="post", label="post")
    ax.step([0, 1, 2, 3], [0, 1, 0, 1], where="pre", label="pre")
    ax.plot([0, 1, 2, 3], [2, 2, 3, 1], drawstyle="steps-mid", label="mid")
    ax.legend()
    return fig


def stairs():
    fig, ax = small_figure()
    ax.stairs([1.0, 3.0, 2.0], [0, 1, 2, 3], baseline=None, color="red", label="counts")
    ax.stairs([0.5, 1.0, 0.5], [0, 1, 2, 3], fill=True, alpha=0.4, label="filled")
    ax.legend()
    return fig


def stems():
    fig, ax = small_figure()
    ax.stem(
        [1, 2, 3],
        [2.0, -1.0, 1.5],
        linefmt="C1--",
        markerfmt="D",
        bottom=0.5,
        label="s",
    )
    ax.legend()
    return fig


def test_read_step_lines():
    marks = read_axes(step_lines().axes[0]).marks
    assert [m.interpolate for m in marks] == ["step-after", "step-before", "step"]


def test_step_lines_round_trip(round_trip):
    assert round_trip(step_lines()) == []


def test_step_lines_plotly(to_plotly):
    shapes = [t["line"]["shape"] for t in to_plotly(step_lines())["data"]]
    assert shapes == ["hv", "vh", "hvh"]


def test_read_stairs():
    line, area = read_axes(stairs().axes[0]).marks
    assert isinstance(line, ir.Line)
    assert line.x == (0.0, 1.0, 2.0, 3.0)
    assert line.y == (1.0, 3.0, 2.0, 2.0)  # the last value reaches the last edge
    assert (line.interpolate, line.color, line.linewidth) == (
        "step-after",
        "#ff0000ff",
        1.0,
    )
    assert isinstance(area, ir.Area)
    assert area.height == (0.5, 1.0, 0.5, 0.5)
    assert area.bottom == (0.0, 0.0, 0.0, 0.0)
    assert area.color == "#1f77b466"  # alpha 0.4 = 102/255


def test_stairs_replay(stable_replay):
    _, problems = stable_replay(stairs())
    assert problems == []


def test_read_stems():
    (group,) = read_axes(stems().axes[0]).marks
    assert group.kind == "stem"
    heads, *rules = group.marks
    assert isinstance(heads, ir.Point)
    assert (heads.shape, heads.label, heads.size) == ("diamond", "s", 36.0)
    assert len(rules) == 4  # three stems and the base
    first, base = rules[0], rules[-1]
    assert (first.x, first.x2, first.y, first.y2) == (1.0, 1.0, 0.5, 2.0)
    assert (first.dash, first.color) == ("dashed", "#ff7f0eff")
    assert (base.x, base.x2, base.y, base.y2) == (1.0, 3.0, 0.5, 0.5)


def test_stems_round_trip(round_trip):
    assert round_trip(stems()) == []


def test_stems_plotly(to_plotly):
    config = to_plotly(stems())
    (heads,) = config["data"]
    assert heads["marker"]["symbol"] == "diamond"
    assert len(config["layout"]["shapes"]) == 4
