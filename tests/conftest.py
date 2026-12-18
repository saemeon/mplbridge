import matplotlib
import numpy as np
import pytest
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from chartbridge.clients.matplotlib_target import MatplotlibTarget
from chartbridge.clients.plotly_chart import PlotlyChart
from chartbridge.read import read_axes
from chartbridge.write import write

matplotlib.use("Agg")


def pixels(fig: Figure) -> np.ndarray:
    canvas = FigureCanvasAgg(fig)
    canvas.draw()
    return np.asarray(canvas.buffer_rgba()).copy()


@pytest.fixture
def round_trip():
    """Return a check: read the figure's first Axes, replay it, compare pixels."""

    def check(fig: Figure) -> list[str]:
        chart = read_axes(fig.axes[0])
        target = MatplotlibTarget(figsize=tuple(fig.get_size_inches()))
        target.ax.figure.set_dpi(fig.get_dpi())
        problems = write(chart, target)
        before, after = pixels(fig), pixels(target.ax.figure)
        assert before.shape == after.shape
        assert np.array_equal(before, after), "the replay differs from the original"
        return problems

    return check


@pytest.fixture
def to_plotly():
    """Return a function: the Plotly config of the figure's first Axes."""

    def convert(fig: Figure) -> dict:
        client = PlotlyChart()
        write(read_axes(fig.axes[0]), client, strict=True)
        client.to_figure()  # Plotly accepts it
        return client.to_config()

    return convert


def small_figure() -> tuple[Figure, object]:
    fig = Figure(figsize=(4, 3), dpi=100)
    return fig, fig.add_subplot()


@pytest.fixture
def stable_replay():
    """Return a check for marks matplotlib draws in another way when replayed.

    Read the figure's first Axes, replay it, read the replay: the chart is the same.
    """

    def check(fig: Figure):
        chart = read_axes(fig.axes[0])
        target = MatplotlibTarget(figsize=tuple(fig.get_size_inches()))
        problems = write(chart, target)
        assert read_axes(target.ax) == chart
        return chart, problems

    return check
