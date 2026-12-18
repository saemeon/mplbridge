"""Clients that chartir is written to: the target protocol and the base classes."""

from __future__ import annotations

import copy
from collections.abc import Callable, Mapping, Sequence
from typing import TYPE_CHECKING, Any, ClassVar

if TYPE_CHECKING:
    from typing_extensions import Self

__all__ = [
    "Change",
    "ChartClient",
    "RestChartClient",
    "Target",
    "Unsupported",
    "merge",
]

#: What `ChartClient.update_config` takes: settings by path, or a function.
Change = Mapping[str, Any] | Callable[[dict[str, Any]], "dict[str, Any] | None"]


class Unsupported(Exception):  # noqa: N818 - reads as "raise Unsupported(...)"
    """Raised by a target that cannot show what it was asked to show."""


class Target:
    """The methods `chartbridge.write` calls, named after matplotlib's Axes API.

    Each method raises `Unsupported` here. A target overrides the ones it can
    show; `write` turns every other call into a problem, or, for a group such as
    `stack`, draws its parts instead.
    """

    def line(self, x: Any, y: Any, **style: Any) -> Self:
        """Add a line through the points (x, y).

        Parameters
        ----------
        x, y : sequence
            Values in data units.
        **style
            label, color, linestyle, linewidth, marker, step, zorder, yaxis, as in
            `ir.Line`.
        """
        raise Unsupported(f"{type(self).__name__} cannot show a line")

    def bar(self, x: Any, height: Any, **style: Any) -> Self:
        """Add bars of the given heights at positions x.

        Parameters
        ----------
        x : sequence
            Positions in data units.
        height : sequence of float
            The values.
        **style
            bottom, width, label, color, edgecolor, linewidth, orient, zorder, yaxis, as
            in `ir.Bar`.
        """
        raise Unsupported(f"{type(self).__name__} cannot show bars")

    def area(self, x: Any, height: Any, **style: Any) -> Self:
        """Add a filled area of the given heights above `bottom`.

        Parameters
        ----------
        x : sequence
            Positions in data units.
        height : sequence of float
            Height above the bottom edge.
        **style
            bottom, label, color, alpha, edgecolor, linewidth, step, zorder, yaxis, as
            in `ir.Area`.
        """
        raise Unsupported(f"{type(self).__name__} cannot show an area")

    def point(self, x: Any, y: Any, **style: Any) -> Self:
        """Add markers at the points (x, y).

        Parameters
        ----------
        x, y : sequence
            Values in data units.
        **style
            size, sizes, color, colors, alpha, marker, edgecolor, linewidth,
            label, zorder, yaxis, as in `ir.Point`.
        """
        raise Unsupported(f"{type(self).__name__} cannot show points")

    def errorbar(self, x: Any, y: Any, **style: Any) -> Self:
        """Add error bars around the centres (x, y).

        Parameters
        ----------
        x, y : sequence
            Centres in data units.
        **style
            xlow, xhigh, ylow, yhigh, color, linewidth, capsize, capthick, label,
            zorder, as in `ir.ErrorBar`.
        """
        raise Unsupported(f"{type(self).__name__} cannot show error bars")

    def with_errors(self, parts: list[tuple[str, Any]]) -> Self:
        """Add a mark together with its error bars.

        Parameters
        ----------
        parts : list of (str, dict)
            The mark's method and arguments, then ("errorbar", arguments).
        """
        raise Unsupported(f"{type(self).__name__} cannot attach error bars")

    def rule(self, x: Any, x2: Any, y: Any, y2: Any, **style: Any) -> Self:
        """Add a straight line from (x, y) to (x2, y2).

        Parameters
        ----------
        x, x2, y, y2 : float or datetime.datetime
            Ends, in the units `xref` and `yref` name.
        **style
            xref, yref, color, alpha, linestyle, linewidth, label, zorder, yaxis, as in
            `ir.Rule`.
        """
        raise Unsupported(f"{type(self).__name__} cannot show a rule")

    def rect(self, x: Any, x2: Any, y: Any, y2: Any, **style: Any) -> Self:
        """Add a rectangle from (x, y) to (x2, y2).

        Parameters
        ----------
        x, x2, y, y2 : float or datetime.datetime
            Corners, in the units `xref` and `yref` name.
        **style
            xref, yref, color, alpha, edgecolor, linewidth, label, zorder, yaxis, as in
            `ir.Rect`.
        """
        raise Unsupported(f"{type(self).__name__} cannot show a rectangle")

    def text(self, x: Any, y: Any, text: str, **style: Any) -> Self:
        """Add a text at (x, y), optionally with an arrow.

        Parameters
        ----------
        x, y : float or datetime.datetime
            Anchor, in the units `xref` and `yref` name.
        text : str
            The text.
        **style
            xref, yref, color, fontsize, ha, va, rotation, arrow_x, arrow_y,
            arrowstyle, arrowcolor, zorder, yaxis, as in `ir.Text`.
        """
        raise Unsupported(f"{type(self).__name__} cannot show a text")

    def arc(
        self,
        x: float,
        y: float,
        radius: float,
        theta: float,
        theta2: float,
        **style: Any,
    ) -> Self:
        """Add a slice of a circle or ring.

        Parameters
        ----------
        x, y : float
            Centre in data units.
        radius : float
            Outer radius in data units.
        theta, theta2 : float
            Start and end angle in degrees, counter-clockwise from the positive x
            direction.
        **style
            inner_radius, color, alpha, edgecolor, linewidth, label, zorder, yaxis,
            as in `ir.Arc`.
        """
        raise Unsupported(f"{type(self).__name__} cannot show an arc")

    def box(self, x: Any, **style: Any) -> Self:
        """Add box plots from their numbers.

        Parameters
        ----------
        x : sequence
            Position of each box.
        **style
            lowerfence, q1, median, q3, upperfence, outliers, mean, width, orient,
            color, facecolor, label, zorder, yaxis, as in `ir.Box`.
        """
        raise Unsupported(f"{type(self).__name__} cannot show box plots")

    def heatmap(self, x: Any, y: Any, values: Any, **style: Any) -> Self:
        """Add cells on a grid, coloured by their values.

        Parameters
        ----------
        x, y : sequence
            Centres of the columns and of the rows (from the lowest up).
        values : sequence of sequence of float
            A row of values per row; None for an empty cell.
        **style
            xedges, yedges, colors, scale (a dict as `dataclasses.asdict` gives
            for `ir.Scale`), edgecolor, linewidth, label, zorder, yaxis, as in
            `ir.Heatmap`.
        """
        raise Unsupported(f"{type(self).__name__} cannot show a heatmap")

    def pie(self, parts: list[tuple[str, Any]]) -> Self:
        """Add a pie: slices with one centre that follow each other.

        Parameters
        ----------
        parts : list of (str, dict)
            ("arc", arguments) per slice, in drawing order.
        """
        raise Unsupported(f"{type(self).__name__} cannot show a pie as a whole")

    def stem(self, parts: list[tuple[str, Any]]) -> Self:
        """Add a stem plot.

        Parameters
        ----------
        parts : list of (str, dict)
            ("point", arguments) for the heads if drawn, ("rule", arguments) per
            stem, then ("rule", arguments) for the base if drawn.
        """
        raise Unsupported(f"{type(self).__name__} cannot show stems as a whole")

    def stack(self, parts: list[tuple[str, dict[str, Any]]]) -> Self:
        """Add series stacked on each other.

        Parameters
        ----------
        parts : list of (str, dict)
            Per series, the method ("bar" or "area") and its keyword arguments
            without `bottom`, from the lowest series up; a nested group is
            (kind, parts), e.g. ("with_errors", [...]).
        """
        raise Unsupported(f"{type(self).__name__} cannot stack series")

    def dodge(self, parts: list[tuple[str, dict[str, Any]]]) -> Self:
        """Add bar series that stand side by side.

        Parameters
        ----------
        parts : list of (str, dict)
            Per series, the method ("bar") and its keyword arguments; `x` holds
            each bar's own position.
        """
        raise Unsupported(f"{type(self).__name__} cannot dodge bars")

    def set_title(self, title: str) -> Self:
        """Set the chart title.

        Parameters
        ----------
        title : str
            The text.
        """
        raise Unsupported(f"{type(self).__name__} cannot show a title")

    def set_xlabel(self, label: str) -> Self:
        """Set the x-axis label.

        Parameters
        ----------
        label : str
            The text.
        """
        raise Unsupported(f"{type(self).__name__} cannot show an x-axis label")

    def set_ylabel(self, label: str, yaxis: str = "y") -> Self:
        """Set the y-axis label.

        Parameters
        ----------
        label : str
            The text.
        yaxis : str
            ID of the y axis: "y", or "y2" for the twin axis.
        """
        raise Unsupported(f"{type(self).__name__} cannot show a y-axis label")

    def set_xlim(self, left: Any, right: Any) -> Self:
        """Set the ends of the x axis.

        Parameters
        ----------
        left, right : float or datetime.datetime
            The ends in data units; on a category axis, positions.
        """
        raise Unsupported(f"{type(self).__name__} cannot set x limits")

    def set_ylim(self, bottom: Any, top: Any, yaxis: str = "y") -> Self:
        """Set the ends of the y axis.

        Parameters
        ----------
        bottom, top : float
            The ends in data units.
        yaxis : str
            ID of the y axis: "y", or "y2" for the twin axis.
        """
        raise Unsupported(f"{type(self).__name__} cannot set y limits")

    def set_xtimeunit(self, unit: str) -> Self:
        """Say that the x values stand for periods, each value at its start.

        Parameters
        ----------
        unit : {"year", "quarter", "month", "week", "day"}
            The period.
        """
        raise Unsupported(f"{type(self).__name__} cannot show x values as periods")

    def set_xscale(self, value: str) -> Self:
        """Set the scale of the x axis.

        Parameters
        ----------
        value : str
            matplotlib's scale name, e.g. "log", "symlog".
        """
        raise Unsupported(f"{type(self).__name__} cannot show an x scale {value!r}")

    def set_yscale(self, value: str, yaxis: str = "y") -> Self:
        """Set the scale of a y axis.

        Parameters
        ----------
        value : str
            matplotlib's scale name, e.g. "log", "symlog".
        yaxis : str
            ID of the y axis: "y", or "y2" for the twin axis.
        """
        raise Unsupported(f"{type(self).__name__} cannot show a y scale {value!r}")

    def set_xformat(self, template: str) -> Self:
        """Set how the x tick labels show the values.

        Parameters
        ----------
        template : str
            Python format string with the value as x, e.g. "{x:,.2f}", "{x:.0%}".
        """
        raise Unsupported(f"{type(self).__name__} cannot format x tick labels")

    def set_yformat(self, template: str, yaxis: str = "y") -> Self:
        """Set how the tick labels of a y axis show the values.

        Parameters
        ----------
        template : str
            Python format string with the value as x, e.g. "{x:,.2f}", "{x:.0%}".
        yaxis : str
            ID of the y axis: "y", or "y2" for the twin axis.
        """
        raise Unsupported(f"{type(self).__name__} cannot format y tick labels")

    def set_xticks(self, ticks: Sequence[float], labels: Sequence[str]) -> Self:
        """Set fixed x ticks with names.

        Parameters
        ----------
        ticks : sequence of float
            Tick positions in data units.
        labels : sequence of str
            The name at each tick.
        """
        raise Unsupported(f"{type(self).__name__} cannot name x ticks")

    def set_yticks(
        self, ticks: Sequence[float], labels: Sequence[str], yaxis: str = "y"
    ) -> Self:
        """Set fixed ticks with names on a y axis.

        Parameters
        ----------
        ticks : sequence of float
            Tick positions in data units.
        labels : sequence of str
            The name at each tick.
        yaxis : str
            ID of the y axis: "y", or "y2" for the twin axis.
        """
        raise Unsupported(f"{type(self).__name__} cannot name y ticks")

    def legend(self, labels: Sequence[str] = ()) -> Self:
        """Show a legend of the labelled marks.

        Parameters
        ----------
        labels : sequence of str
            The labels to show, in this order. If empty, all labels in the order
            of the marks.
        """
        raise Unsupported(f"{type(self).__name__} cannot show a legend")


class ChartClient(Target):
    """Base of a client that builds a chart config and its data, with no server.

    A client keeps the raw config it was made from (`from_config`) and lays the
    parts it builds over it, so settings it has no method for survive. Changes
    from `update_config` apply last. Methods that build return the client, so
    calls chain.
    """

    def __init__(self) -> None:
        self._raw: dict[str, Any] = {}
        self._raw_data: Any = None
        self._changes: list[tuple[Change, bool]] = []
        self.problems: list[str] = []

    @classmethod
    def from_config(cls, config: Mapping[str, Any], data: Any = None) -> Self:
        """Return a client of an existing chart.

        Parameters
        ----------
        config : dict
            The chart config, as the client's service reads it.
        data : object, optional
            The data, as `to_data` gives it.
        """
        client = cls()
        client._raw = copy.deepcopy(dict(config))
        client._raw_data = copy.deepcopy(data)
        client._load(client._raw, client._raw_data)
        return client

    def to_config(self) -> dict[str, Any]:
        """Return the config: the raw config, the built parts, then the changes."""
        config = merge(self._raw, self._config())
        for change, overwrite in self._changes:
            config = _apply(config, change, overwrite)
        return config

    def to_data(self) -> Any:
        """Return the data that goes with the config, or None if the config holds it."""
        return self._data()

    def update_config(self, change: Change, *, overwrite: bool = False) -> Self:
        """Change the config directly; the change applies when the config is made.

        Parameters
        ----------
        change : dict or callable
            Settings by path, merged as `merge` does; or a function that gets a
            copy of the config and returns the changed one (or changes the copy).
        overwrite : bool
            If True, a dict replaces each top-level entry it names instead of
            merging into it.
        """
        if not isinstance(change, Mapping) and not callable(change):
            msg = f"a change is a dict or a function, not a {type(change).__name__}"
            raise TypeError(msg)
        self._changes.append((change, overwrite))
        return self

    def check(self) -> list[str]:
        """Return the problems: what could not be shown, and what the client refuses."""
        problems = [*self.problems, *self._check()]
        return problems

    def copy(self) -> Self:
        """Return a deep copy, e.g. to make a variant of a chart."""
        return copy.deepcopy(self)

    def show(self) -> None:
        """Show the chart; a subclass shows it in its own way."""
        msg = f"{type(self).__name__} has no show"
        raise NotImplementedError(msg)

    # hooks for subclasses -----------------------------------------------------------

    def _load(self, config: dict[str, Any], data: Any) -> None:
        """Read builder state from a loaded config; the default keeps it raw only."""

    def _config(self) -> dict[str, Any]:
        """Return the parts of the config the builder made."""
        return {}

    def _data(self) -> Any:
        """Return the data; the default is the data the client was made from."""
        return copy.deepcopy(self._raw_data)

    def _check(self) -> list[str]:
        """Return the client's own problems with the config and the data."""
        return []


class RestChartClient(ChartClient):
    """Base of a client of a chart service, with REST verbs.

    A subclass implements `_send`, the one call to its service. Local edits never
    touch the service; only `get`, `create`, `update`, `publish`, `delete`,
    `duplicate` and the exports do.
    """

    #: Actions `_send` receives.
    ACTIONS: ClassVar[tuple[str, ...]] = (
        "get",
        "create",
        "update",
        "publish",
        "delete",
        "duplicate",
        "export",
    )

    def __init__(self) -> None:
        super().__init__()
        self.chart_id: str | None = None

    @classmethod
    def get(cls, chart_id: str) -> Self:
        """Return the client of a chart on the service.

        Parameters
        ----------
        chart_id : str
            The chart's ID on the service.
        """
        config, data = cls._send("get", chart_id)
        client = cls.from_config(config, data)
        client.chart_id = chart_id
        return client

    def create(self, *, strict: bool = True) -> Self:
        """Create the chart on the service and keep its new ID.

        Parameters
        ----------
        strict : bool
            If True, raise `ValueError` when `check` finds problems.
        """
        self._before_sending(strict)
        self.chart_id = self._send("create", None, self.to_config(), self.to_data())
        return self

    def update(self, *, strict: bool = True) -> Self:
        """Send the whole config and data to the chart on the service.

        Parameters
        ----------
        strict : bool
            If True, raise `ValueError` when `check` finds problems.
        """
        self._before_sending(strict)
        self._send("update", self._id(), self.to_config(), self.to_data())
        return self

    def publish(self) -> Self:
        """Publish the chart on the service."""
        self._send("publish", self._id())
        return self

    def delete(self) -> None:
        """Delete the chart on the service and forget its ID."""
        self._send("delete", self._id())
        self.chart_id = None

    def duplicate(self) -> Self:
        """Copy the chart on the service and return the client of the copy."""
        new_id = self._send("duplicate", self._id())
        return type(self).get(new_id)

    def export_png(self) -> bytes:
        """Return the service's PNG image of the chart."""
        return self._send("export", self._id(), format="png")

    def export_svg(self) -> bytes:
        """Return the service's SVG image of the chart."""
        return self._send("export", self._id(), format="svg")

    def export_pdf(self) -> bytes:
        """Return the service's PDF of the chart."""
        return self._send("export", self._id(), format="pdf")

    @classmethod
    def _send(
        cls,
        action: str,
        chart_id: str | None,
        config: dict[str, Any] | None = None,
        data: Any = None,
        **options: Any,
    ) -> Any:
        """Call the service; a subclass implements it with its raw client.

        Returns, by action: "get" (config, data); "create" and "duplicate" the
        new chart ID; "export" bytes; the others anything.
        """
        msg = f"{cls.__name__} has no transport: implement _send"
        raise NotImplementedError(msg)

    def _id(self) -> str:
        if self.chart_id is None:
            msg = "the chart has no ID on the service: create() or get() first"
            raise ValueError(msg)
        return self.chart_id

    def _before_sending(self, strict: bool) -> None:
        problems = self.check()
        if strict and problems:
            msg = "the chart has problems: " + "; ".join(problems)
            raise ValueError(msg)


def merge(base: Mapping[str, Any], change: Mapping[str, Any]) -> dict[str, Any]:
    """Return `base` with `change` merged in; neither is changed.

    A dict merges key by key, and None removes a setting. In a list whose entries
    are dicts with a "key", an entry changes the one with its key or is added.
    Any other value replaces the one in `base`.

    Parameters
    ----------
    base : dict
        The config.
    change : dict
        The settings to merge in.
    """
    result = copy.deepcopy(dict(base))
    for name, value in change.items():
        if value is None:
            result.pop(name, None)
        elif isinstance(value, Mapping):
            before = result.get(name)
            result[name] = merge(before if isinstance(before, Mapping) else {}, value)
        elif _keyed(value) and _keyed(result.get(name)):
            entries = {entry["key"]: entry for entry in result[name]}
            for entry in value:
                entries[entry["key"]] = merge(entries.get(entry["key"], {}), entry)
            result[name] = list(entries.values())
        else:
            result[name] = copy.deepcopy(value)
    return result


def _keyed(value: Any) -> bool:
    return (
        isinstance(value, list)
        and bool(value)
        and all(isinstance(v, Mapping) and "key" in v for v in value)
    )


def _apply(config: dict[str, Any], change: Change, overwrite: bool) -> dict[str, Any]:
    if isinstance(change, Mapping):
        if not overwrite:
            return merge(config, change)
        result = copy.deepcopy(config)
        for name, value in change.items():
            if value is None:
                result.pop(name, None)
            else:
                result[name] = copy.deepcopy(value)
        return result
    given = copy.deepcopy(config)
    returned = change(given)
    return given if returned is None else returned
