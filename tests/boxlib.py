"""A small library of its own that extends the reader through the protocol."""

import dataclasses

from matplotlib import cbook
from matplotlib.container import Container

from chartbridge import ir


class BoxContainer(Container):
    """The artists of box plots, with the numbers they were drawn from."""

    def __init__(self, artists, stats, positions, width):
        super().__init__(artists)
        self.stats, self.positions, self.width = stats, positions, width

    def __crawl__(self, x, y):
        box = ir.Box(
            x=tuple(float(p) for p in self.positions),
            lowerfence=tuple(float(s["whislo"]) for s in self.stats),
            q1=tuple(float(s["q1"]) for s in self.stats),
            median=tuple(float(s["med"]) for s in self.stats),
            q3=tuple(float(s["q3"]) for s in self.stats),
            upperfence=tuple(float(s["whishi"]) for s in self.stats),
            outliers=tuple(tuple(float(v) for v in s["fliers"]) for s in self.stats),
            width=self.width,
        )
        return box


def boxplot(ax, data, positions, width=0.5):
    """Draw box plots and keep their numbers for the reader."""
    stats = cbook.boxplot_stats(data)
    drawn = ax.bxp(stats, positions=positions, widths=width)
    artists = [artist for artists in drawn.values() for artist in artists]
    ax.add_container(BoxContainer(artists, stats, positions, width))


def add_unit(ax, chart):
    """A filter: name the y axis with the unit the library noted on the Axes."""
    unit = getattr(ax, "boxlib_unit", None)
    if unit is None:
        return chart
    return dataclasses.replace(chart, y=dataclasses.replace(chart.y, label=unit))
