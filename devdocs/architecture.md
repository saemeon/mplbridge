# Architecture

The agreed design, before any code. Open points are questions in ROADMAP.md; decisions and their reasons are in `log.md`.

## Purpose
Read a matplotlib figure into chartir, a neutral chart format, and write chartir to chart clients: matplotlib itself, Plotly, dygraphs, and clients of REST chart services. The first user is an in-house library whose export to an in-house chart service must work on mplbridge without friction. The design stays as generic as that needs, and no further.

## Three layers

```
matplotlib figure
  → reader (mplbridge.read)       artists → matplotlib calls → chartir
  → chartir (mplbridge.ir)         the neutral chart format
  → write(chartir, client)          dispatch by mark kind, one problems channel
  → client (mplbridge.client)     ChartClient and its subclasses
```

### 1. chartir (`mplbridge.ir`)
The Pandoc pattern: readers → one small neutral format → writers.
- **Level:** ggplot2's "built" level (`ggplot_build`): per mark, the data in data units and the resolved style; per axis, the scale, limits, breaks, unit kind and format. Not the spec level (mappings from columns to channels, as in Vega-Lite and ggplot2 specs). Not the shape level (paths and collections, as in mplexporter), where categories and z-order are lost (plotly issue #5059, matplotlylib issue #23).
- **Series, not a grammar:** most clients (Plotly traces, Highcharts, Excel, ECharts, REST chart services) take lists of typed series.
- **Nodes:** Document (version, `meta`, figures) → Figure (size, texts, charts, legends, tables, unread) → Chart (axes, marks, legends, unread, its cells of the subplot grid, attrs) → Axis (with attrs) and Mark; Table (column specs, head, bodies, foot, cells; `devdocs/design-tables.md`).
- **Axes carry a unit kind:** number, date or category; a date axis whose values stand for periods has a `time_unit` ("quarter", ...; Vega-Lite `timeUnit`), each value at the start of its period. Clients then never turn matplotlib numbers back into dates, periods or category names. The reader gets values from the inverse of the axis's conversion: a method `__crawl_values__(axis, numbers) -> (values, time_unit)` on the converter, the major locator or the major formatter (pandas' time axis built in).
- **Marks are typed, one kind per class:** line, area, bar, point, errorbar, boxplot, rect, arc, heatmap, rule, text, arrow. A heatmap carries its colour `Scale` (Vega-Lite names: type "threshold" or "linear", domain, range). Annotations are marks, so z-order works the same for all. `Chart.axes` holds the axes by ID ("x", "y", and "x2" for `twiny`, "y2" for `twinx`), each with its side (`orient`, as Vega-Lite); each mark names its axes (`xaxis`, `yaxis`); horizontal bars have `orient: "horizontal"`.
- **Relations are `Group` nodes** ("stack", "dodge", "with_errors", "stem", "pie", "histogram", "facets", or a library's own, such as `mylib.waterfall`), with the plain marks as parts and `attrs`, the data behind the group that the parts do not show (JSON values, as Pandoc's Div attributes; e.g. a histogram's bins and counts). The `Group` docstring is the list of core kinds and their attrs; a library documents the attrs of its own kinds. Groups nest: bars with error bars inside a dodge. A client uses the highest level it knows, else the parts. In a "dodge", every part has the shared positions as `x` (as Vega-Lite's `xOffset`); the client sets the parts apart. The reader finds a dodge on the drawn numbers, before unit conversion, so it works on names and dates.
- **A library's own facts:** `Chart.attrs` and `Axis.attrs` hold what chartir has no field for (e.g. a date format, reserved axis width), under keys namespaced as "library.name", with the same rules as `Group.attrs`. The reader leaves them empty; a library's filter writes them. Clients ignore attrs they do not know. A fact that more than one library needs becomes a field.
- **Neutral values, not matplotlib codes.** Every colour is "#rrggbbaa" (no separate alpha); channels are rounded half up, as Agg draws them, so the replay stays pixel-identical. Style values use Vega-Lite's names: `dash` ("solid", "dashed", "dotted", "dashdot", or lengths in points), `shape` ("circle", "square", ...; Plotly's names where Vega-Lite has none), `interpolate` ("step-after", ...), `align` and `baseline`; arrows have `arrowhead` and `arrowtail` ("none", "open", "filled").
- **JSON form:** `ir.to_dict` / `ir.from_dict` (and `to_json` / `from_json`). Each node is a dict with its class under "node"; a date is `{"date": "<ISO>"}`; a missing number is null. `from_dict` refuses a `Figure` of another major version. Golden fixtures in `tests/golden/` are written by hand.
- **Only what the crawl needs today.** No JSON Schema and no `Raw` node until a client needs them.

### 2. Reader (`mplbridge.read`)
- One stage: artists → chartir. A planned call stage (artists → matplotlib calls → chartir, like ggplotly's `to_basic` before `geom2trace`) was dropped: the target protocol is already matplotlib-shaped, so the matplotlib target replays through `write`.
- **Relate filters** find stacks (from `bottom`), bars side by side, error bars on bars, labels on points and twin axes, and wrap them in `Group` nodes.
- **Extension by protocol, not by registry:** a library wraps its artists in a matplotlib `Container` (`ax.add_container`) or gives an artist a `__crawl__(x, y)` method that returns a chartir mark (a `Group` for several), an `ir.Table`, or None, never matplotlib calls; a table goes to `Figure.tables`, and an Axes that holds tables and no marks gives no chart; the artists of such a container are not read again, and a plain container whose artists all belong to such a container (e.g. the `BarContainer` that `hist` adds) is skipped. The series positions of a `__crawl__` mark vote for the axis's time unit, through the axis's inverse. What a library notes on the Axes reaches chartir through filters: `read_axes(ax, filters)` applies each `filter(ax, chart) -> chart` in order, as Pandoc filters do; `read_figure(fig, filters, table_filters)` applies each `filter(ax, table) -> table` to the tables. House-specific parts (texts, periods, own chart types) reach chartir this way and through `meta`.
- **Names at number ticks** become a category axis when the rule is strict enough to be sure (`read._names_at_ticks`): ticks one apart at whole numbers, names that are not numbers, marks exactly on the ticks and a mark on each tick, and only marks with positions on that axis; a heatmap counts if its cells along the axis are one wide and centred on the ticks. Otherwise they stay `Axis.ticks` and `tick_labels`.
- What the reader cannot read goes into the chart's `unread` list.

### 3. Writer and clients (`mplbridge.client`)
`write(chart, target)` dispatches by mark kind and calls the target protocol. It returns the problems, what the target cannot show, and does not store them on the target; `strict=True` raises instead. `ChartClient.from_chart(chart)` writes and keeps them as `client.problems`. A `Group` goes to the target's method of its kind (`stack`, `dodge`, `with_errors`, `stem`, `pie`), a library's kind to `group`; if the target cannot show it as a whole, its parts are written. A method that raises `Unsupported` does so before it draws anything.

**`Target`**: the protocol, named after matplotlib's Axes API (`line`, `bar`, `stack`, `set_title`, `set_xlabel`, `set_ylabel`, `set_xlim`, `set_ylim`, `legend`). A mark method gets the typed mark (`line(mark: ir.Line)`), a group method the `ir.Group`; axis setters take the axis ID (`set_ylim(bottom, top, yaxis="y2")`). Every method raises `Unsupported`; a target overrides what it can show. The matplotlib target is a plain `Target`: it draws, it has no config.

**`ChartClient(Target)`**: a local builder, no server.
- State: the raw config that was loaded, plus the parts the builder set. `to_config()` lays the built parts over the raw config, so unknown keys survive a round trip (as datawrapper does; highcharts-core's `from_dict` loses them).
- `to_config()`, `to_data()`: the config and the data table, always apart. `from_config(config, data)`: a client of an existing chart.
- `update_config(change, overwrite=False)`: a dict merged by path (None removes a setting, lists of entries with a `key` merge by key) or a function of the config.
- Series bookkeeping: unique keys, find, remove, `**extra` passthrough on each entry.
- `check()` returns the problems; `copy()`; `show()`.
- Builder methods return the client itself, so calls chain (as in plotly, dygraphs, datawrapper).
- It inherits the target protocol; a subclass overrides the methods its client supports. A missing one is a problem, not a crash. More methods (`area`, `scatter`, `errorbar`, `axhline`, `axvspan`, `text`, `annotate`) come with the reader coverage.

A client of a chart service is a `ChartClient` subclass that implements its own service calls (decision 2026-12-18: `RestChartClient` removed).

**Tables** (`devdocs/design-tables.md`): `write_table(table, target)` hands the whole node to `TableTarget.table`. `TableClient` builds a table for a service on cell blocks of the drawn grid (`mplbridge.table.grid`) and dispatches each style property to whole rows, whole columns, header levels or single cells (`style_rows`, `style_columns`, `style_levels`, `style_cells`), never widening a selection. `write_figure(figure, target)` writes the charts and the tables.

**In the subclasses, not in the base classes:** plot types and their arguments, field names and config assembly, validation rules, colour palettes, layout fixes. Palette snapping is an optional helper function.

## Clients
- matplotlib target: replays chartir on a new figure. This is the round-trip test.
- `PlotlyChart(ChartClient)`: thin, wraps `go.Figure`, `to_config()` is `to_dict()`. It proves that the base class is generic. matplotlylib (`renderer.py`, `mpltools.py`) shows how matplotlib style and layout map to Plotly.
- dygraphs: later, a thin `ChartClient` over `Dygraph`.
- The in-house client lives in the in-house library as a `ChartClient` subclass with its own service calls.

## Checks
- Round trip: replay on a new figure and compare the pixels.
- Golden chartir fixtures.
- Each client: expected config and data for the same figures.
- The in-house library's export tests pass on mplbridge after each migration step (run there).

## Coverage target
Everything an existing in-house crawl reads today: lines, bars (stacked, side by side, horizontal), areas, scatter and bubbles, error bars, boxes, stairs, stems, pie, heatmap, annotations (lines, spans, rectangles, arrows, texts), twin axes, legend order, z-order, axis scale, limits, formats and categories, and the list of what it could not read.
