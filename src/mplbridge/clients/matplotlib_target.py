"""Replay chartir on a new matplotlib figure: the round-trip target."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from mplbridge import ir
from mplbridge.client import Target, Unsupported

if TYPE_CHECKING:
    from collections.abc import Sequence

    from matplotlib.axes import Axes
    from typing_extensions import Self

__all__ = ["MatplotlibTarget"]

#: `ir.Dash` name -> matplotlib line style.
LINESTYLES = {"solid": "-", "dashed": "--", "dotted": ":", "dashdot": "-."}
#: `ir.Line.interpolate` -> matplotlib draw style.
DRAWSTYLES = {
    "linear": "default",
    "step-before": "steps-pre",
    "step": "steps-mid",
    "step-after": "steps-post",
}
#: `ir.Point.shape` -> matplotlib marker.
MARKERS = {
    "circle": "o",
    "square": "s",
    "diamond": "D",
    "diamond-tall": "d",
    "triangle-up": "^",
    "triangle-down": "v",
    "triangle-left": "<",
    "triangle-right": ">",
    "cross": "P",
    "cross-thin": "+",
    "x": "X",
    "x-thin": "x",
    "pentagon": "p",
    "hexagon": "h",
    "star": "*",
}
#: `ir.Text.baseline` -> matplotlib vertical alignment.
VALIGNS = {
    "top": "top",
    "middle": "center",
    "bottom": "bottom",
    "alphabetic": "baseline",
}
#: (`ir.Text.arrowtail`, `ir.Text.arrowhead`) -> matplotlib arrow style.
ARROWSTYLES = {
    ("none", "none"): "-",
    ("none", "open"): "->",
    ("open", "none"): "<-",
    ("open", "open"): "<->",
    ("none", "filled"): "-|>",
    ("filled", "none"): "<|-",
    ("filled", "filled"): "<|-|>",
}


class MatplotlibTarget(Target):
    """Draw what `mplbridge.write` sends on a matplotlib Axes.

    Parameters
    ----------
    ax : matplotlib.axes.Axes, optional
        The Axes to draw on. If None, a new figure with one Axes.
    figsize : tuple of float, optional
        Size of the new figure in inches, if `ax` is None.
    """

    def __init__(
        self, ax: Axes | None = None, figsize: tuple[float, float] | None = None
    ) -> None:
        if ax is None:
            from matplotlib.figure import Figure

            ax = Figure(figsize=figsize).add_subplot()
        self.ax = ax
        self.twins: dict[str, Axes] = {}

    def _on(self, xaxis: str = "x", yaxis: str = "y") -> Axes:
        """Return the Axes of a mark's axes; a twin is made on first use."""
        if (xaxis, yaxis) == ("x", "y"):
            return self.ax
        if (xaxis, yaxis) == ("x", "y2"):
            if "y2" not in self.twins:
                self.twins["y2"] = self.ax.twinx()
            return self.twins["y2"]
        if (xaxis, yaxis) == ("x2", "y"):
            if "x2" not in self.twins:
                self.twins["x2"] = self.ax.twiny()
            return self.twins["x2"]
        msg = f"MatplotlibTarget cannot draw on the axes {xaxis!r} and {yaxis!r}"
        raise Unsupported(msg)

    def _of(self, mark: Any) -> Axes:
        return self._on(mark.xaxis, mark.yaxis)

    def line(self, mark: ir.Line) -> Self:
        """Draw a line with `Axes.plot`; see `Target.line`."""
        ax = self._of(mark)
        ax.plot(list(mark.x), list(mark.y), **_line_kwargs(mark))
        return self

    def bar(self, mark: ir.Bar) -> Self:
        """Draw bars with `Axes.bar` or `Axes.barh`; see `Target.bar`."""
        ax = self._of(mark)
        kwargs = _without_none(
            {
                "color": list(mark.colors) if mark.colors else mark.color,
                "edgecolor": mark.edgecolor,
                "hatch": mark.pattern,
                "linewidth": mark.linewidth,
                "label": mark.label,
                "zorder": mark.zorder,
            }
        )
        if mark.orient == "horizontal":
            bars = ax.barh(
                list(mark.x),
                list(mark.height),
                height=mark.width,
                left=list(mark.bottom),
                **kwargs,
            )
        else:
            bars = ax.bar(
                list(mark.x),
                list(mark.height),
                width=mark.width,
                bottom=list(mark.bottom),
                **kwargs,
            )
        for bar in bars:
            _set_hatchcolor(bar, mark.patterncolor)
        return self

    def area(self, mark: ir.Area) -> Self:
        """Fill an area with `Axes.fill_between`; see `Target.area`."""
        ax = self._of(mark)
        bottom = list(mark.bottom)
        top = [b + h for b, h in zip(bottom, mark.height, strict=True)]
        kwargs = _without_none(
            {
                "facecolor": mark.color,
                "edgecolor": mark.edgecolor or "none",
                "hatch": mark.pattern,
                "linewidth": mark.linewidth,
                "label": mark.label,
                "zorder": mark.zorder,
                "step": "post" if mark.interpolate == "step-after" else None,
            }
        )
        fill = ax.fill_betweenx if mark.orient == "horizontal" else ax.fill_between
        filled = fill(list(mark.x), bottom, top, **kwargs)
        _set_hatchcolor(filled, mark.patterncolor)
        return self

    def point(self, mark: ir.Point) -> Self:
        """Draw markers with `Axes.scatter`; see `Target.point`."""
        ax = self._of(mark)
        kwargs = _without_none(
            {
                "s": list(mark.sizes) if mark.sizes else mark.size,
                "c": list(mark.colors) if mark.colors else [mark.color],
                "marker": MARKERS.get(mark.shape),
                "edgecolors": mark.edgecolor or "none",
                "linewidths": mark.linewidth,
                "label": mark.label,
                "zorder": mark.zorder,
            }
        )
        if mark.values and mark.scale is not None:  # the same colours, as a mapping
            kwargs["c"] = list(mark.values)
            kwargs.update(_colormap(mark.scale))
        ax.scatter(list(mark.x), list(mark.y), **kwargs)
        return self

    def errorbar(self, mark: ir.ErrorBar) -> Self:
        """Draw error bars with `Axes.errorbar(fmt="none")`; see `Target.errorbar`."""
        ax = self._of(mark)
        ax.errorbar(list(mark.x), list(mark.y), fmt="none", **_errorbar_kwargs(mark))
        return self

    def dodge(self, group: ir.Group) -> Self:
        """Draw bars side by side, each part moved from the shared positions."""
        import dataclasses

        import numpy as np

        parts = list(group.marks)
        hosts = [p.marks[0] if isinstance(p, ir.Group) else p for p in parts]
        if not all(isinstance(h, ir.Bar) for h in hosts):
            raise Unsupported("MatplotlibTarget dodges bars only")
        first = hosts[0]
        assert isinstance(first, ir.Bar)
        ax = self._of(first)
        axis = ax.yaxis if first.orient == "horizontal" else ax.xaxis
        axis.update_units(list(first.x))  # names or dates: set the axis's units
        middles = np.asarray(axis.convert_units(list(first.x)), dtype=float)
        count = len(parts)
        for rank, (part, host) in enumerate(zip(parts, hosts, strict=True)):
            assert isinstance(host, ir.Bar)
            at = tuple((middles + (rank - (count - 1) / 2) * host.width).tolist())
            self.bar(dataclasses.replace(host, x=at))
            if isinstance(part, ir.Group):
                errors = part.marks[1]
                assert isinstance(errors, ir.ErrorBar)
                along = "y" if host.orient == "horizontal" else "x"
                self.errorbar(dataclasses.replace(errors, **{along: at}))
        return self

    def with_errors(self, group: ir.Group) -> Self:
        """Draw a line and its error bars in one `Axes.errorbar` call.

        Other marks with errors raise `Unsupported`, so `write` draws the parts.
        """
        line, errors = group.marks
        if not isinstance(line, ir.Line) or not isinstance(errors, ir.ErrorBar):
            raise Unsupported("MatplotlibTarget draws bars and their errors apart")
        if errors.x != line.x:  # errors at some points only (`errorevery`)
            raise Unsupported("MatplotlibTarget draws a line and some errors apart")
        ax = self._of(line)
        kwargs = _errorbar_kwargs(errors)
        kwargs.update(_line_kwargs(line))
        kwargs.pop("drawstyle", None)
        kwargs.setdefault("marker", "")
        ax.errorbar(list(line.x), list(line.y), **kwargs)
        return self

    def rule(self, mark: ir.Rule) -> Self:
        """Draw `axhline` or `axvline`; see `Target.rule`."""
        ax = self._of(mark)
        kwargs = _without_none(
            {
                "color": mark.color,
                "linestyle": _linestyle(mark.dash, mark.linewidth),
                "linewidth": mark.linewidth,
                "label": mark.label,
                "zorder": mark.zorder,
            }
        )
        x, x2, y, y2 = mark.x, mark.x2, mark.y, mark.y2
        if mark.xref == "axes" and mark.yref == "data" and y == y2:
            _shift(ax.axhline(y, xmin=x, xmax=x2, **kwargs), mark.offset)
        elif mark.xref == "data" and mark.yref == "axes" and x == x2:
            _shift(ax.axvline(x, ymin=y, ymax=y2, **kwargs), mark.offset)
        elif mark.offset != (0.0, 0.0):
            raise Unsupported("MatplotlibTarget shifts only axhline and axvline rules")
        elif mark.xref == mark.yref == "data":
            # one segment, as `vlines` draws it, so it reads back as a rule
            from matplotlib.collections import LineCollection

            ax.xaxis.update_units([x, x2])
            ax.yaxis.update_units([y, y2])
            ends = [
                (ax.xaxis.convert_units(x), ax.yaxis.convert_units(y)),
                (ax.xaxis.convert_units(x2), ax.yaxis.convert_units(y2)),
            ]
            kwargs["linestyles"] = kwargs.pop("linestyle", "solid")
            kwargs["colors"] = kwargs.pop("color")
            ax.add_collection(LineCollection([ends], **kwargs))
        else:
            raise Unsupported("MatplotlibTarget draws only axhline and axvline rules")
        return self

    def rect(self, mark: ir.Rect) -> Self:
        """Draw `axhspan`, `axvspan` or a `Rectangle`; see `Target.rect`."""
        ax = self._of(mark)
        kwargs = _without_none(
            {
                "facecolor": mark.color or "none",
                "edgecolor": mark.edgecolor or "none",
                "hatch": mark.pattern,
                "linewidth": mark.linewidth,
                "label": mark.label,
                "zorder": mark.zorder,
            }
        )
        x, x2, y, y2 = mark.x, mark.x2, mark.y, mark.y2
        if mark.xref == "axes" and mark.yref == "data":
            patch = ax.axhspan(y, y2, xmin=x, xmax=x2, **kwargs)
        elif mark.xref == "data" and mark.yref == "axes":
            patch = ax.axvspan(x, x2, ymin=y, ymax=y2, **kwargs)
        elif mark.xref == mark.yref == "data":
            from matplotlib.patches import Rectangle

            left, right = ax.convert_xunits(x), ax.convert_xunits(x2)
            bottom, top = ax.convert_yunits(y), ax.convert_yunits(y2)
            corner = (left, bottom)
            patch = Rectangle(corner, right - left, top - bottom, **kwargs)
            ax.add_patch(patch)
        else:
            raise Unsupported("MatplotlibTarget cannot draw a rectangle in axes units")
        _set_hatchcolor(patch, mark.patterncolor)
        return self

    def text(self, mark: ir.Text) -> Self:
        """Draw `Axes.text`, or `Axes.annotate` for a text with an arrow."""
        ax = self._of(mark)
        kwargs: dict[str, Any] = {
            "color": mark.color,
            "fontsize": mark.fontsize,
            "ha": mark.align,
            "va": VALIGNS[mark.baseline],
            "rotation": mark.rotation,
            "zorder": mark.zorder,
        }
        if mark.arrow_x is not None:
            props: dict[str, Any] = {
                "arrowstyle": ARROWSTYLES[(mark.arrowtail, mark.arrowhead)],
                "color": mark.arrowcolor,
            }
            if mark.arrowwidth is not None:
                props["linewidth"] = mark.arrowwidth
            if not mark.text:  # an arrow alone: its ends are as drawn
                props.update(shrinkA=0, shrinkB=0)
            xy = (mark.arrow_x, mark.arrow_y)
            if mark.offset != (0.0, 0.0):
                if (mark.x, mark.y) != xy:
                    raise Unsupported(
                        "MatplotlibTarget shifts a text with an arrow only from "
                        "the point the arrow points at"
                    )
                kwargs.update(xytext=mark.offset, textcoords="offset points")
            else:
                kwargs["xytext"] = (mark.x, mark.y)
            ax.annotate(mark.text, xy=xy, arrowprops=props, **kwargs)
        else:
            transforms = {
                ("data", "data"): ax.transData,
                ("axes", "axes"): ax.transAxes,
                ("data", "axes"): ax.get_xaxis_transform(which="grid"),
                ("axes", "data"): ax.get_yaxis_transform(which="grid"),
            }
            kwargs["transform"] = transforms[(mark.xref, mark.yref)]
            _shift(ax.text(mark.x, mark.y, mark.text, **kwargs), mark.offset)
        return self

    def arc(self, mark: ir.Arc) -> Self:
        """Draw a `Wedge` patch; see `Target.arc`."""
        from matplotlib.patches import Wedge

        ax = self._of(mark)
        width = mark.radius - mark.inner_radius if mark.inner_radius else None
        wedge = Wedge(
            (mark.x, mark.y),
            mark.radius,
            mark.theta,
            mark.theta2,
            width=width,
            **_without_none(
                {
                    "facecolor": mark.color,
                    "edgecolor": mark.edgecolor or "none",
                    "linewidth": mark.linewidth,
                    "label": mark.label,
                    "zorder": mark.zorder,
                }
            ),
        )
        ax.add_patch(wedge)
        return self

    def box(self, mark: ir.Box) -> Self:
        """Draw box plots with `Axes.bxp`; see `Target.box`."""
        import inspect

        ax = self._of(mark)
        n = len(mark.x)
        means = mark.mean or (None,) * n
        outliers = mark.outliers or ((),) * n
        stats = [
            {
                "whislo": mark.lowerfence[i],
                "q1": mark.q1[i],
                "med": mark.median[i],
                "q3": mark.q3[i],
                "whishi": mark.upperfence[i],
                "fliers": list(outliers[i]),
                "mean": means[i],
            }
            for i in range(n)
        ]
        line = {"color": mark.edgecolor}
        kwargs: dict[str, Any] = {
            "positions": list(mark.x),
            "widths": mark.width,
            "patch_artist": mark.color is not None,
            "showmeans": bool(mark.mean),
            # a filled box is a patch: `color` would also set its fill
            "boxprops": {"edgecolor": mark.edgecolor, "facecolor": mark.color}
            if mark.color
            else line,
            "whiskerprops": line,
            "capprops": line,
            "zorder": mark.zorder,
        }
        horizontal = mark.orient == "horizontal"
        if "orientation" in inspect.signature(ax.bxp).parameters:  # matplotlib >= 3.10
            kwargs["orientation"] = "horizontal" if horizontal else "vertical"
        else:
            kwargs["vert"] = not horizontal
        drawn = ax.bxp(stats, **kwargs)
        if mark.label is not None and drawn["boxes"]:
            drawn["boxes"][0].set_label(mark.label)
        return self

    def heatmap(self, mark: ir.Heatmap) -> Self:
        """Draw cells with `Axes.pcolormesh`, with the colour scale if there is one."""
        import numpy as np
        from matplotlib.colors import to_rgba

        ax = self._of(mark)
        grid = np.ma.masked_invalid(
            np.array(
                [[np.nan if v is None else v for v in row] for row in mark.values],
                float,
            )
        )
        kwargs: dict[str, Any] = {
            "edgecolors": mark.edgecolor or "none",
            "linewidth": mark.linewidth,
            "zorder": mark.zorder,
        }
        if mark.label is not None:
            kwargs["label"] = mark.label
        edges = list(mark.xedges), list(mark.yedges)
        scale = mark.scale
        if scale is None:
            rgba = [[to_rgba(c or "#00000000") for c in row] for row in mark.colors]
            ax.pcolormesh(*edges, np.array(rgba), **kwargs)
            return self
        ax.pcolormesh(*edges, grid, **_colormap(scale), **kwargs)
        return self

    def pie(self, group: ir.Group) -> Self:
        """Draw slices with `Axes.pie`, which also hides the frame and the ticks."""
        arcs = [m for m in group.marks if isinstance(m, ir.Arc)]
        if len(arcs) != len(group.marks):
            raise Unsupported("MatplotlibTarget draws a pie of arcs only")
        first = arcs[0]
        clockwise = len(arcs) > 1 and abs(arcs[1].theta2 - first.theta) < 1e-9
        start = first.theta2 if clockwise else first.theta
        ax = self._of(first)
        wedges, _ = ax.pie(
            [(a.theta2 - a.theta) / 360 for a in arcs],
            colors=[a.color for a in arcs],
            startangle=start,
            counterclock=not clockwise,
            radius=first.radius,
            center=(first.x, first.y),
            normalize=False,
            wedgeprops={"width": first.radius - first.inner_radius}
            if first.inner_radius
            else None,
        )
        for wedge, a in zip(wedges, arcs, strict=True):
            wedge.set(
                edgecolor=a.edgecolor or "none",
                linewidth=a.linewidth,
                zorder=a.zorder,
                label=a.label if a.label is not None else "_nolegend_",
            )
        return self

    def stem(self, group: ir.Group) -> Self:
        """Draw a stem plot with `Axes.stem`, then restore each part's style."""
        heads = [m for m in group.marks if isinstance(m, ir.Point)]
        rules = [m for m in group.marks if isinstance(m, ir.Rule)]
        if len(heads) != 1 or len(rules) < len(heads[0].x):
            raise Unsupported("MatplotlibTarget draws stems with heads as parts")
        head = heads[0]
        stems, base = rules[: len(head.x)], rules[len(head.x) :]
        ax = self._of(head)
        container = ax.stem(list(head.x), list(head.y), bottom=stems[0].y)
        if head.label is not None:
            container.set_label(head.label)
        edge = head.edgecolor
        container.markerline.set(
            marker=MARKERS.get(head.shape, "o"),
            markersize=head.size**0.5,
            markerfacecolor=head.color,
            markeredgecolor=head.color if edge == "face" else edge or "none",
            markeredgewidth=head.linewidth,
            zorder=head.zorder,
        )
        first = stems[0]
        container.stemlines.set(
            color=first.color,
            linestyle=_linestyle(first.dash, first.linewidth),
            linewidth=first.linewidth,
            zorder=first.zorder,
        )
        if base:
            (line,) = base
            container.baseline.set(
                xdata=[line.x, line.x2],
                ydata=[line.y, line.y2],
                color=line.color,
                linestyle=_linestyle(line.dash, line.linewidth),
                linewidth=line.linewidth,
                zorder=line.zorder,
            )
        else:
            container.baseline.set_visible(False)
        return self

    def set_title(self, title: str) -> Self:
        """Set the title; see `Target.set_title`."""
        self.ax.set_title(title)
        return self

    def set_xlabel(self, label: str, xaxis: str = "x") -> Self:
        """Set an x-axis label; see `Target.set_xlabel`."""
        self._on(xaxis=xaxis).set_xlabel(label)
        return self

    def set_ylabel(self, label: str, yaxis: str = "y") -> Self:
        """Set a y-axis label; see `Target.set_ylabel`."""
        self._on(yaxis=yaxis).set_ylabel(label)
        return self

    def set_xlim(
        self, left: Any, right: Any, xaxis: str = "x", auto: bool = False
    ) -> Self:
        """Set x limits; see `Target.set_xlim`."""
        self._on(xaxis=xaxis).set_xlim(left, right, auto=auto)
        return self

    def set_ylim(
        self, bottom: Any, top: Any, yaxis: str = "y", auto: bool = False
    ) -> Self:
        """Set y limits; see `Target.set_ylim`."""
        self._on(yaxis=yaxis).set_ylim(bottom, top, auto=auto)
        return self

    def set_xunit(
        self,
        unit: str,
        categories: Sequence[str] = (),
        *,
        orient: str = "bottom",
        xaxis: str = "x",
    ) -> Self:
        """Give a category axis its names in order, before any mark; see `Target`.

        matplotlib places names in the order it first sees them; set ahead,
        each name keeps its position, and the ticks and labels follow.
        """
        if unit == "category" and categories:
            self._on(xaxis=xaxis).xaxis.update_units(list(categories))
        return self

    def set_yunit(
        self,
        unit: str,
        categories: Sequence[str] = (),
        *,
        orient: str = "left",
        yaxis: str = "y",
    ) -> Self:
        """Give a category axis its names in order; see `set_xunit`."""
        if unit == "category" and categories:
            self._on(yaxis=yaxis).yaxis.update_units(list(categories))
        return self

    def set_xtimeunit(self, unit: str, xaxis: str = "x") -> Self:
        """Do nothing: the marks are already drawn at the starts of their periods."""
        return self

    def set_ytimeunit(self, unit: str, yaxis: str = "y") -> Self:
        """Do nothing: the marks are already drawn at the starts of their periods."""
        return self

    def set_xscale(self, value: str, xaxis: str = "x") -> Self:
        """Set an x scale; see `Target.set_xscale`."""
        self._on(xaxis=xaxis).set_xscale(value)
        return self

    def set_yscale(self, value: str, yaxis: str = "y") -> Self:
        """Set a y scale; see `Target.set_yscale`."""
        self._on(yaxis=yaxis).set_yscale(value)
        return self

    def set_xformat(
        self,
        template: str,
        xaxis: str = "x",
        *,
        factor: float = 1.0,
        auto: bool = False,
    ) -> Self:
        """Format x tick labels; see `Target.set_xformat`.

        On a date axis the template is a strftime format for a `DateFormatter`.
        """
        axis = self._on(xaxis=xaxis).xaxis
        axis.set_major_formatter(_formatter(template, factor, auto, _is_date(axis)))
        return self

    def set_xgrid(self, visible: bool, xaxis: str = "x") -> Self:
        """Show x grid lines with `Axis.grid`; see `Target.set_xgrid`."""
        self._on(xaxis=xaxis).xaxis.grid(visible)
        return self

    def set_xticklabels_visible(self, visible: bool, xaxis: str = "x") -> Self:
        """Show or hide x tick labels with `tick_params`.

        A twin axis shows its labels on the far side (label2); see
        `Target.set_xticklabels_visible`.
        """
        far = xaxis != "x"
        self._on(xaxis=xaxis).xaxis.set_tick_params(
            label1On=visible and not far, label2On=visible and far
        )
        return self

    def set_xtickstep(self, step: float, xaxis: str = "x") -> Self:
        """Set a `MultipleLocator`; see `Target.set_xtickstep`."""
        from matplotlib.ticker import MultipleLocator

        self._on(xaxis=xaxis).xaxis.set_major_locator(MultipleLocator(step))
        return self

    def set_yformat(
        self,
        template: str,
        yaxis: str = "y",
        *,
        factor: float = 1.0,
        auto: bool = False,
    ) -> Self:
        """Format y tick labels; see `Target.set_yformat`.

        On a date axis the template is a strftime format for a `DateFormatter`.
        """
        axis = self._on(yaxis=yaxis).yaxis
        axis.set_major_formatter(_formatter(template, factor, auto, _is_date(axis)))
        return self

    def set_ygrid(self, visible: bool, yaxis: str = "y") -> Self:
        """Show y grid lines with `Axis.grid`; see `Target.set_ygrid`."""
        self._on(yaxis=yaxis).yaxis.grid(visible)
        return self

    def set_yticklabels_visible(self, visible: bool, yaxis: str = "y") -> Self:
        """Show or hide y tick labels with `tick_params`.

        A twin axis shows its labels on the far side (label2); see
        `Target.set_yticklabels_visible`.
        """
        far = yaxis != "y"
        self._on(yaxis=yaxis).yaxis.set_tick_params(
            label1On=visible and not far, label2On=visible and far
        )
        return self

    def set_ytickstep(self, step: float, yaxis: str = "y") -> Self:
        """Set a `MultipleLocator`; see `Target.set_ytickstep`."""
        from matplotlib.ticker import MultipleLocator

        self._on(yaxis=yaxis).yaxis.set_major_locator(MultipleLocator(step))
        return self

    def set_xticks(
        self, ticks: Sequence[float], labels: Sequence[str], xaxis: str = "x"
    ) -> Self:
        """Set named x ticks; see `Target.set_xticks`."""
        self._on(xaxis=xaxis).set_xticks(list(ticks), list(labels))
        return self

    def set_yticks(
        self, ticks: Sequence[float], labels: Sequence[str], yaxis: str = "y"
    ) -> Self:
        """Set named y ticks; see `Target.set_yticks`."""
        self._on(yaxis=yaxis).set_yticks(list(ticks), list(labels))
        return self

    def legend(self, legend: ir.Legend) -> Self:
        """Show a legend or a colour bar; see `Target.legend`.

        An entry uses the drawn artist with its label, else a sample drawn from
        the entry. A legend with `x` and `y` stands with its top-left corner
        there; a second legend keeps the first.
        """
        from matplotlib.lines import Line2D

        if legend.scale is not None:
            return self._colorbar(legend)
        drawn: dict[str, Any] = {}
        for ax in (self.ax, *self.twins.values()):
            for handle, label in zip(*ax.get_legend_handles_labels(), strict=True):
                drawn.setdefault(label, handle)
        handles, labels, group = [], [], None
        for entry in legend.entries:
            if entry.group != group and entry.group is not None:
                handles.append(Line2D([], [], linestyle="", marker=""))  # a subtitle
                labels.append(entry.group)
            group = entry.group
            handles.append(drawn.get(entry.label) or _sample(entry))
            labels.append(entry.label)
        kwargs: dict[str, Any] = {
            "title": legend.title,
            "ncols": legend.columns,
            "frameon": legend.frame,
        }
        corner = legend.orient.count("-") == 1
        if not corner and legend.x is not None and legend.y is not None:
            kwargs.update(loc="upper left", bbox_to_anchor=(legend.x, legend.y))
            kwargs["borderaxespad"] = 0
        else:
            kwargs["loc"] = LOCS.get(legend.orient, "best")
        first = self.ax.get_legend()
        if first is not None:
            self.ax.add_artist(first)  # ax.legend replaces it
        self.ax.legend(handles, labels, **kwargs)
        return self

    def _colorbar(self, legend: ir.Legend) -> Self:
        """Draw a colour bar of the last mapped artist, or of the scale alone."""
        from matplotlib.cm import ScalarMappable

        assert legend.scale is not None
        mapped = [
            a
            for ax in (self.ax, *self.twins.values())
            for a in (*ax.collections, *ax.images)
            if a.get_array() is not None and getattr(a, "colorbar", None) is None
        ]
        mappable = mapped[-1] if mapped else ScalarMappable(**_colormap(legend.scale))
        self.ax.figure.colorbar(mappable, ax=self.ax, label=legend.title or "")
        return self


#: `ir.Legend.orient` -> matplotlib legend `loc`, when the legend has no corner.
LOCS = {
    "top-right": "upper right",
    "top-left": "upper left",
    "bottom-right": "lower right",
    "bottom-left": "lower left",
    "right": "center right",
    "left": "center left",
    "top": "upper center",
    "bottom": "lower center",
}


def _sample(entry: ir.LegendEntry) -> Any:
    """Return an artist that draws a legend entry's sample."""
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch

    if entry.symbol in ("line", "rule"):
        return Line2D(
            [],
            [],
            color=entry.color,
            linestyle=_linestyle(entry.dash, 1.5),
            marker=MARKERS.get(entry.shape or "", ""),
        )
    if entry.symbol == "point":
        marker = MARKERS.get(entry.shape or "circle", "o")
        return Line2D([], [], color=entry.color, linestyle="", marker=marker)
    return Patch(facecolor=entry.color)


def _colormap(scale: ir.Scale) -> dict[str, Any]:
    """Return the `cmap` and `norm` that map values to a scale's colours."""
    from matplotlib.colors import BoundaryNorm, ListedColormap, Normalize

    cmap = ListedColormap(list(scale.range))
    if scale.type == "threshold":
        return {"cmap": cmap, "norm": BoundaryNorm(list(scale.domain), cmap.N)}
    low, high = scale.domain
    return {"cmap": cmap, "norm": Normalize(low, high)}


def _formatter(
    template: str, factor: float = 1.0, auto: bool = False, date: bool = False
) -> Any:
    """Return a tick formatter: "{x:d}" cuts values off to integers, as "%d".

    A factor or automatic decimals of a percent give back a `PercentFormatter`;
    on a date axis, the template is a strftime format for a `DateFormatter`.
    """
    import re

    from matplotlib.dates import DateFormatter
    from matplotlib.ticker import FuncFormatter, PercentFormatter

    if date:
        return DateFormatter(template)

    percent = re.fullmatch(r"\{x:\.(\d+)([f%])\}(.*)", template)
    if percent is not None and (factor != 1 or auto):
        decimals, kind, symbol = percent.groups()
        xmax = 1.0 if kind == "%" else 100.0 / factor
        symbol = "%" if kind == "%" else symbol.replace("{{", "{").replace("}}", "}")
        return PercentFormatter(xmax, None if auto else int(decimals), symbol)
    if factor != 1:
        return FuncFormatter(lambda value, _: template.format(x=value * factor))
    match = re.fullmatch(r"(.*?)\{x:(,?)d\}(.*)", template)
    if match is None:
        return template
    prefix, separator, suffix = match.groups()
    spec = separator + "d"
    return FuncFormatter(lambda value, _: f"{prefix}{int(value):{spec}}{suffix}")


def _is_date(axis: Any) -> bool:
    """Return True if the axis converts dates (matplotlib's date converters)."""
    get = getattr(axis, "get_converter", None)  # matplotlib >= 3.10
    converter = get() if get is not None else axis.converter
    return converter is not None and type(converter).__module__ == "matplotlib.dates"


def _linestyle(dash: ir.Dash | None, linewidth: float) -> Any:
    """Return matplotlib's line style of a dash; a pattern is in points."""
    if dash is None:
        return "None"
    if isinstance(dash, str):
        return LINESTYLES[dash]
    import matplotlib as mpl

    scale = linewidth if mpl.rcParams["lines.scale_dashes"] and linewidth else 1.0
    return (0, tuple(d / scale for d in dash))


def _line_kwargs(mark: ir.Line) -> dict[str, Any]:
    kwargs = {
        "color": mark.color,
        "linestyle": _linestyle(mark.dash, mark.linewidth),
        "linewidth": mark.linewidth,
        "drawstyle": DRAWSTYLES[mark.interpolate],
        "label": mark.label,
        "zorder": mark.zorder,
    }
    if mark.shape is not None:
        kwargs["marker"] = MARKERS.get(mark.shape, "o")
        kwargs["markersize"] = mark.size**0.5
        if not mark.filled:
            kwargs["markerfacecolor"] = "none"
        elif mark.markerfill is not None:
            kwargs["markerfacecolor"] = mark.markerfill
    return _without_none(kwargs)


def _errorbar_kwargs(mark: ir.ErrorBar) -> dict[str, Any]:
    kwargs: dict[str, Any] = {
        "ecolor": mark.color,
        "elinewidth": mark.linewidth,
        "capsize": mark.capsize,
        "capthick": mark.capthick,
        "zorder": mark.zorder,
    }
    if mark.label is not None:
        kwargs["label"] = mark.label
    if mark.ylow:
        low = [c - lo for c, lo in zip(mark.y, mark.ylow, strict=True)]
        high = [hi - c for c, hi in zip(mark.y, mark.yhigh, strict=True)]
        kwargs["yerr"] = [low, high]
    if mark.xlow:
        low = [c - lo for c, lo in zip(mark.x, mark.xlow, strict=True)]
        high = [hi - c for c, hi in zip(mark.x, mark.xhigh, strict=True)]
        kwargs["xerr"] = [low, high]
    for field in ("lolims", "uplims", "xlolims", "xuplims"):
        if any(getattr(mark, field)):
            kwargs[field] = list(getattr(mark, field))
    return kwargs


def _shift(artist: Any, offset: tuple[float, float]) -> None:
    """Shift a drawn artist by `offset` points; a shifted line may leave the plot."""
    if offset == (0.0, 0.0):
        return
    from matplotlib.transforms import offset_copy

    shifted = offset_copy(
        artist.get_transform(), artist.figure, *offset, units="points"
    )
    artist.set_transform(shifted)
    artist.set_clip_on(False)


def _set_hatchcolor(artist: Any, color: str | None) -> None:
    """Set the colour of an artist's hatch lines, if one is given."""
    if color is None:
        return
    if hasattr(artist, "set_hatchcolor"):  # matplotlib >= 3.11
        artist.set_hatchcolor(color)
    else:  # no setter: older versions tie the hatch to the edge colour
        from matplotlib.colors import to_rgba

        artist._hatch_color = to_rgba(color)


def _without_none(style: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in style.items() if v is not None}
