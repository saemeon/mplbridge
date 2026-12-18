"""Replay chartir on a new matplotlib figure: the round-trip target."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from chartbridge.client import Target, Unsupported

if TYPE_CHECKING:
    from collections.abc import Sequence

    from matplotlib.axes import Axes
    from typing_extensions import Self

__all__ = ["MatplotlibTarget"]


class MatplotlibTarget(Target):
    """Draw what `chartbridge.write` sends on a matplotlib Axes.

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
        self.twin: Axes | None = None

    def _on(self, style: dict[str, Any]) -> Axes:
        """Return the Axes of the mark's y axis; a twin is made on first use."""
        if style.pop("yaxis", "y") == "y":
            return self.ax
        if self.twin is None:
            self.twin = self.ax.twinx()
        return self.twin

    def line(self, x: Any, y: Any, **style: Any) -> Self:
        """Draw a line with `Axes.plot`; see `Target.line`."""
        ax = self._on(style)
        kwargs = _without_none(style)
        if "step" in kwargs:
            kwargs["drawstyle"] = f"steps-{kwargs.pop('step')}"
        ax.plot(list(x), list(y), **kwargs)
        return self

    def bar(self, x: Any, height: Any, **style: Any) -> Self:
        """Draw bars with `Axes.bar`; see `Target.bar`."""
        ax = self._on(style)
        kwargs = _without_none(style)
        if kwargs.pop("orient", "vertical") == "horizontal":
            left = kwargs.pop("bottom", None)
            thickness = kwargs.pop("width", 0.8)
            ax.barh(list(x), list(height), height=thickness, left=left, **kwargs)
        else:
            ax.bar(list(x), list(height), **kwargs)
        return self

    def area(self, x: Any, height: Any, **style: Any) -> Self:
        """Fill an area with `Axes.fill_between`; see `Target.area`."""
        ax = self._on(style)
        kwargs = _without_none(style)
        bottom = list(kwargs.pop("bottom"))
        top = [b + h for b, h in zip(bottom, height, strict=True)]
        kwargs["facecolor"] = kwargs.pop("color")
        if "edgecolor" not in kwargs:
            kwargs["edgecolor"] = "none"
        ax.fill_between(list(x), bottom, top, **kwargs)
        return self

    def point(self, x: Any, y: Any, **style: Any) -> Self:
        """Draw markers with `Axes.scatter`; see `Target.point`."""
        ax = self._on(style)
        kwargs = _without_none(style)
        sizes, colors = kwargs.pop("sizes", ()), kwargs.pop("colors", ())
        kwargs["s"] = list(sizes) if sizes else kwargs.pop("size", None)
        kwargs.pop("size", None)
        kwargs["c"] = list(colors) if colors else [kwargs.pop("color")]
        kwargs.pop("color", None)
        if kwargs.get("marker") == "custom":
            kwargs.pop("marker")
        kwargs["edgecolors"] = kwargs.pop("edgecolor", "none")
        kwargs["linewidths"] = kwargs.pop("linewidth", None)
        ax.scatter(list(x), list(y), **kwargs)
        return self

    def errorbar(self, x: Any, y: Any, **style: Any) -> Self:
        """Draw error bars with `Axes.errorbar(fmt="none")`; see `Target.errorbar`."""
        ax = self._on(style)
        ax.errorbar(list(x), list(y), fmt="none", **_errorbar_kwargs(y, x, style))
        return self

    def with_errors(self, parts: list[tuple[str, Any]]) -> Self:
        """Draw a line and its error bars in one `Axes.errorbar` call.

        Other marks with errors raise `Unsupported`, so `write` draws the parts.
        """
        (host, line), (_, errors) = parts
        if host != "line":
            raise Unsupported("MatplotlibTarget draws bars and their errors apart")
        ax = self._on(dict(line))
        kwargs = _errorbar_kwargs(errors["y"], errors["x"], errors)
        kwargs.update(
            color=line["color"],
            linestyle=line["linestyle"],
            linewidth=line["linewidth"],
            marker=line["marker"] or "",
            label=line["label"],
        )
        ax.errorbar(list(line["x"]), list(line["y"]), **_without_none(kwargs))
        return self

    def rule(self, x: Any, x2: Any, y: Any, y2: Any, **style: Any) -> Self:
        """Draw `axhline` or `axvline`; see `Target.rule`."""
        ax = self._on(style)
        kwargs = _without_none(style)
        xref, yref = kwargs.pop("xref"), kwargs.pop("yref")
        if xref == "axes" and yref == "data" and y == y2:
            ax.axhline(y, xmin=x, xmax=x2, **kwargs)
        elif xref == "data" and yref == "axes" and x == x2:
            ax.axvline(x, ymin=y, ymax=y2, **kwargs)
        elif xref == yref == "data":
            ax.plot([x, x2], [y, y2], **kwargs)
        else:
            raise Unsupported("MatplotlibTarget draws only axhline and axvline rules")
        return self

    def rect(self, x: Any, x2: Any, y: Any, y2: Any, **style: Any) -> Self:
        """Draw `axhspan`, `axvspan` or a `Rectangle`; see `Target.rect`."""
        ax = self._on(style)
        kwargs = _without_none(style)
        xref, yref = kwargs.pop("xref"), kwargs.pop("yref")
        kwargs["facecolor"] = kwargs.pop("color", "none")
        kwargs.setdefault("edgecolor", "none")
        if xref == "axes" and yref == "data":
            ax.axhspan(y, y2, xmin=x, xmax=x2, **kwargs)
        elif xref == "data" and yref == "axes":
            ax.axvspan(x, x2, ymin=y, ymax=y2, **kwargs)
        elif xref == yref == "data":
            from matplotlib.patches import Rectangle

            left, right = ax.convert_xunits(x), ax.convert_xunits(x2)
            bottom, top = ax.convert_yunits(y), ax.convert_yunits(y2)
            corner = (left, bottom)
            ax.add_patch(Rectangle(corner, right - left, top - bottom, **kwargs))
        else:
            raise Unsupported("MatplotlibTarget cannot draw a rectangle in axes units")
        return self

    def text(self, x: Any, y: Any, text: str, **style: Any) -> Self:
        """Draw `Axes.text`, or `Axes.annotate` for a text with an arrow."""
        ax = self._on(style)
        kwargs = _without_none(style)
        xref, yref = kwargs.pop("xref"), kwargs.pop("yref")
        arrow = {k: kwargs.pop(k, None) for k in ("arrow_x", "arrow_y")}
        style_ = kwargs.pop("arrowstyle", None)
        arrowcolor = kwargs.pop("arrowcolor", None)
        if style_ is not None:
            props = {"arrowstyle": style_, "color": arrowcolor}
            xy = (arrow["arrow_x"], arrow["arrow_y"])
            ax.annotate(text, xy=xy, xytext=(x, y), arrowprops=props, **kwargs)
        elif xref == yref:
            if xref == "axes":
                kwargs["transform"] = ax.transAxes
            ax.text(x, y, text, **kwargs)
        else:
            raise Unsupported("MatplotlibTarget cannot place a text in mixed units")
        return self

    def arc(
        self,
        x: float,
        y: float,
        radius: float,
        theta: float,
        theta2: float,
        **style: Any,
    ) -> Self:
        """Draw a `Wedge` patch; see `Target.arc`."""
        from matplotlib.patches import Wedge

        ax = self._on(style)
        kwargs = _without_none(style)
        inner = kwargs.pop("inner_radius", 0.0)
        kwargs["facecolor"] = kwargs.pop("color")
        kwargs.setdefault("edgecolor", "none")
        width = radius - inner if inner else None
        ax.add_patch(Wedge((x, y), radius, theta, theta2, width=width, **kwargs))
        return self

    def box(self, x: Any, **style: Any) -> Self:
        """Draw box plots with `Axes.bxp`; see `Target.box`."""
        import inspect

        ax = self._on(style)
        n = len(x)
        means = style.get("mean") or [None] * n
        outliers = style.get("outliers") or [()] * n
        stats = [
            {
                "whislo": style["lowerfence"][i],
                "q1": style["q1"][i],
                "med": style["median"][i],
                "q3": style["q3"][i],
                "whishi": style["upperfence"][i],
                "fliers": list(outliers[i]),
                "mean": means[i],
            }
            for i in range(n)
        ]
        line = {"color": style["color"]}
        kwargs: dict[str, Any] = {
            "positions": list(x),
            "widths": style["width"],
            "patch_artist": style.get("facecolor") is not None,
            "showmeans": bool(style.get("mean")),
            "boxprops": {**line, "facecolor": style["facecolor"]}
            if style.get("facecolor")
            else line,
            "whiskerprops": line,
            "capprops": line,
            "zorder": style["zorder"],
        }
        horizontal = style.get("orient", "vertical") == "horizontal"
        if "orientation" in inspect.signature(ax.bxp).parameters:  # matplotlib >= 3.10
            kwargs["orientation"] = "horizontal" if horizontal else "vertical"
        else:
            kwargs["vert"] = not horizontal
        drawn = ax.bxp(stats, **kwargs)
        if style.get("label") is not None and drawn["boxes"]:
            drawn["boxes"][0].set_label(style["label"])
        return self

    def heatmap(self, x: Any, y: Any, values: Any, **style: Any) -> Self:
        """Draw cells with `Axes.pcolormesh`, with the colour scale if there is one."""
        import numpy as np
        from matplotlib.colors import BoundaryNorm, ListedColormap, Normalize

        ax = self._on(style)
        grid = np.ma.masked_invalid(
            np.array(
                [[np.nan if v is None else v for v in row] for row in values], float
            )
        )
        kwargs: dict[str, Any] = {
            "edgecolors": style.get("edgecolor") or "none",
            "linewidth": style.get("linewidth", 0.0),
            "zorder": style.get("zorder", 1.0),
        }
        if style.get("label") is not None:
            kwargs["label"] = style["label"]
        edges = list(style["xedges"]), list(style["yedges"])
        scale = style.get("scale")
        if scale is None:
            colors = [[c or "#00000000" for c in row] for row in style["colors"]]
            ax.pcolormesh(
                *edges, np.array([[_rgba(c) for c in r] for r in colors]), **kwargs
            )
            return self
        cmap = ListedColormap(list(scale["range"]))
        if scale["type"] == "threshold":
            norm = BoundaryNorm(list(scale["domain"]), cmap.N)
        else:
            norm = Normalize(*scale["domain"])
        ax.pcolormesh(*edges, grid, cmap=cmap, norm=norm, **kwargs)
        return self

    def pie(self, parts: list[tuple[str, Any]]) -> Self:
        """Draw slices with `Axes.pie`, which also hides the frame and the ticks."""
        arcs = [call for _, call in parts]
        first = arcs[0]
        clockwise = len(arcs) > 1 and abs(arcs[1]["theta2"] - first["theta"]) < 1e-9
        start = first["theta2"] if clockwise else first["theta"]
        inner = first.get("inner_radius", 0.0)
        ax = self._on(dict(first))
        wedges, _ = ax.pie(
            [(a["theta2"] - a["theta"]) / 360 for a in arcs],
            colors=[a["color"] for a in arcs],
            startangle=start,
            counterclock=not clockwise,
            radius=first["radius"],
            center=(first["x"], first["y"]),
            normalize=False,
            wedgeprops={"width": first["radius"] - inner} if inner else None,
        )
        for wedge, a in zip(wedges, arcs, strict=True):
            wedge.set(
                alpha=a["alpha"],
                edgecolor=a["edgecolor"] or "none",
                linewidth=a["linewidth"],
                zorder=a["zorder"],
                label=a["label"] if a["label"] is not None else "_nolegend_",
            )
        return self

    def stem(self, parts: list[tuple[str, Any]]) -> Self:
        """Draw a stem plot with `Axes.stem`, then restore each part's style."""
        heads = [call for method, call in parts if method == "point"]
        rules = [call for method, call in parts if method == "rule"]
        if len(heads) != 1 or len(rules) < len(heads[0]["x"]):
            raise Unsupported("MatplotlibTarget draws stems with heads as parts")
        head = dict(heads[0])
        stems, base = rules[: len(head["x"])], rules[len(head["x"]) :]
        ax = self._on(head)
        bottom = stems[0]["y"]
        container = ax.stem(list(head["x"]), list(head["y"]), bottom=bottom)
        if head.get("label") is not None:
            container.set_label(head["label"])
        edge = head["edgecolor"]
        container.markerline.set(
            marker=head["marker"],
            markersize=head["size"] ** 0.5,
            markerfacecolor=head["color"],
            markeredgecolor=head["color"] if edge == "face" else edge or "none",
            markeredgewidth=head["linewidth"],
            alpha=head["alpha"],
            zorder=head["zorder"],
        )
        first = stems[0]
        container.stemlines.set(
            color=first["color"],
            alpha=first["alpha"],
            linestyle=first["linestyle"],
            linewidth=first["linewidth"],
            zorder=first["zorder"],
        )
        if base:
            (line,) = base
            container.baseline.set(
                xdata=[line["x"], line["x2"]],
                ydata=[line["y"], line["y2"]],
                color=line["color"],
                alpha=line["alpha"],
                linestyle=line["linestyle"],
                linewidth=line["linewidth"],
                zorder=line["zorder"],
            )
        else:
            container.baseline.set_visible(False)
        return self

    def set_title(self, title: str) -> Self:
        """Set the title; see `Target.set_title`."""
        self.ax.set_title(title)
        return self

    def set_xlabel(self, label: str) -> Self:
        """Set the x-axis label; see `Target.set_xlabel`."""
        self.ax.set_xlabel(label)
        return self

    def set_ylabel(self, label: str, yaxis: str = "y") -> Self:
        """Set the y-axis label; see `Target.set_ylabel`."""
        self._on({"yaxis": yaxis}).set_ylabel(label)
        return self

    def set_xlim(self, left: Any, right: Any) -> Self:
        """Set the x limits; see `Target.set_xlim`."""
        self.ax.set_xlim(left, right)
        return self

    def set_ylim(self, bottom: Any, top: Any, yaxis: str = "y") -> Self:
        """Set the y limits; see `Target.set_ylim`."""
        self._on({"yaxis": yaxis}).set_ylim(bottom, top)
        return self

    def set_xtimeunit(self, unit: str) -> Self:
        """Do nothing: the marks are already drawn at the starts of their periods."""
        return self

    def set_xscale(self, value: str) -> Self:
        """Set the x scale; see `Target.set_xscale`."""
        self.ax.set_xscale(value)
        return self

    def set_yscale(self, value: str, yaxis: str = "y") -> Self:
        """Set a y scale; see `Target.set_yscale`."""
        self._on({"yaxis": yaxis}).set_yscale(value)
        return self

    def set_xformat(self, template: str) -> Self:
        """Format x tick labels with `StrMethodFormatter`."""
        self.ax.xaxis.set_major_formatter(template)
        return self

    def set_yformat(self, template: str, yaxis: str = "y") -> Self:
        """Format y tick labels with `StrMethodFormatter`."""
        self._on({"yaxis": yaxis}).yaxis.set_major_formatter(template)
        return self

    def set_xticks(self, ticks: Sequence[float], labels: Sequence[str]) -> Self:
        """Set named x ticks; see `Target.set_xticks`."""
        self.ax.set_xticks(list(ticks), list(labels))
        return self

    def set_yticks(
        self, ticks: Sequence[float], labels: Sequence[str], yaxis: str = "y"
    ) -> Self:
        """Set named y ticks; see `Target.set_yticks`."""
        self._on({"yaxis": yaxis}).set_yticks(list(ticks), list(labels))
        return self

    def legend(self, labels: Sequence[str] = ()) -> Self:
        """Show a legend on the main Axes, with the marks of the twin too."""
        handles: dict[str, Any] = {}
        for ax in (self.ax, self.twin):
            if ax is not None:
                for handle, label in zip(*ax.get_legend_handles_labels(), strict=True):
                    handles.setdefault(label, handle)
        names = [name for name in labels if name in handles] or list(handles)
        self.ax.legend([handles[name] for name in names], names)
        return self


def _errorbar_kwargs(y: Any, x: Any, style: dict[str, Any]) -> dict[str, Any]:
    kwargs: dict[str, Any] = {
        "ecolor": style["color"],
        "elinewidth": style["linewidth"],
        "capsize": style["capsize"],
        "capthick": style["capthick"],
        "zorder": style["zorder"],
    }
    if style.get("label") is not None:
        kwargs["label"] = style["label"]
    if style.get("ylow"):
        low = [c - lo for c, lo in zip(y, style["ylow"], strict=True)]
        high = [hi - c for c, hi in zip(y, style["yhigh"], strict=True)]
        kwargs["yerr"] = [low, high]
    if style.get("xlow"):
        low = [c - lo for c, lo in zip(x, style["xlow"], strict=True)]
        high = [hi - c for c, hi in zip(x, style["xhigh"], strict=True)]
        kwargs["xerr"] = [low, high]
    return kwargs


def _rgba(color: str) -> tuple[float, ...]:
    from matplotlib.colors import to_rgba

    return to_rgba(color)


def _without_none(style: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in style.items() if v is not None}
