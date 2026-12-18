# Log

Append-only. Format: `## [YYYY-MM-DD] decision|done|finding|revisit | title`.

## [2026-12-18] decision | Created from pytemplate
hub: toolkit, kind: library, stage: alpha, licence MIT. Naming reference: Vega-Lite for the IR, matplotlib (Axes API) for reader calls, Pandoc for document structure (owner choice; options were matplotlib, Vega-Lite or ggplot2 throughout, or Plotly).

## [2026-12-18] decision | Package and format names
The package is "plotbridge", the format is "plotir". "pyplotbridge" was dropped: "pyplot" names matplotlib's state interface and ties the name to the first reader. Both names were free on PyPI (2026-12-18).

## [2026-12-18] decision | Design pattern and level
Readers → plotir → writers with filters, `Group`, `Raw`, `meta` and a version field (Pandoc pattern). plotir sits at ggplot2's built level and is a list of typed series, not a grammar. The matplotlib reader has two stages: artists → matplotlib calls → plotir. Extension is by protocol (`Container`, `__crawl__`), not by registry. Details: `architecture.md`. Reason: prior-art research (mplexporter, matplotlylib, ggplotly, Vega-Lite, Pandoc) found no maintained package that gives semantic series back from a matplotlib figure; converters at the shape level lose categories and z-order.

## [2026-12-18] decision | Scope of the first version
The first version covers everything an existing in-house crawl reads today. House-specific parts reach plotir through the protocol and `meta`; an adapter back to the house records lives in the house library, not here. Writers in order: matplotlib (round trip), Vega-Lite, Plotly. No bridge helpers until a second writer exists; no reader other than matplotlib.

## [2026-12-18] decision | Writers become clients; scope narrowed to what the crawl needs
Replaces the writer order of "Scope of the first version". The first user is an in-house export to a REST chart service; it must work on plotbridge without friction. plotir covers only what the existing crawl reads; no JSON Schema and no `Raw` node until a client needs them. Axes get a unit kind (number, date, period, category): an inventory of the in-house bridge found that converting date numbers back and moving positions onto name ticks are its largest parts that a generic IR removes. Clients: matplotlib (round trip), Plotly, later dygraphs; Vega-Lite moves to Ideas. Migration goes in steps, each ending with the in-house export tests green.

## [2026-12-18] decision | Two client base classes
`ChartClient` (local builder: config and data apart, `from_config`, `update_config`, problems, target protocol) and `RestChartClient(ChartClient)` (chart service: `chart_id`, REST verbs, one transport hook). Two, not one: wrappers without a service (Plotly, dygraphs) need no server methods; the REST layer is generic too. No third layer or mixins until a second REST service exists. Reason for base classes at all: no library offers a generic base for clients of chart config APIs (two web searches, unchecked beyond), and separating machinery from vocabulary enforces the right level of abstraction (owner). Sources: datawrapper `charts/base.py` (raw config kept and overlaid; config and data serialised apart) [https://datawrapper.readthedocs.io/en/latest/_modules/datawrapper/charts/base.html]; plotly.py `basedatatypes.py` (raw dicts, recursive `update`); highcharts-core `metaclasses.py` (`from_dict` drops unknown keys: the failure to avoid); Altair `schemapi.py` (schema-generated classes).

## [2026-12-18] decision | Client vocabulary
Server calls follow datawrapper's REST verbs: `get(chart_id)`, `create`, `update` (server), `publish`, `delete`, `duplicate`, `export_png/svg/pdf`. Local conversion follows Python: `to_config`, `to_data`, `from_config` (not datawrapper's `serialize_model`: Python's verbs come first). The local merge is `update_config`, so `update` keeps its REST meaning. Plotting and axis methods follow matplotlib; `show` is shared by matplotlib, plotly and dygraphs. Builder methods return the client itself.

## [2026-12-18] finding | Spike through all three layers
A line chart on a date axis (two lines, one dashed with markers, legend, title) and a stacked bar chart on a category axis go reader → plotir → `write` into three targets. The matplotlib replay is pixel-identical to the original for both figures (`np.array_equal` on Agg RGBA, 400×300); a changed replay is detected. `PlotlyChart` gives the hand-written trace dicts and Plotly accepts them (`go.Figure`). A fake `RestChartClient` keeps unknown keys through `from_config` → `update_config` → `to_config`, and round-trips create, get, update, duplicate and export. `uv run pytest -q`: 19 passed. Not run: Python 3.10 (development ran on 3.14).

## [2026-12-18] finding | `Target` below `ChartClient`; the reader skips the call stage for now
The matplotlib target draws and has no config, so the protocol is its own class: `Target` ← `ChartClient` ← `RestChartClient`. The reader goes from artists straight to plotir; the planned call stage (artists → matplotlib calls) was not needed, because `write` already speaks matplotlib-shaped calls. Kept open as a question until the reader covers more artists. Axis limits are stored in data units (datetimes on a date axis), so writers need no matplotlib.

## [2026-12-18] decision | Typed marks; no call stage in the reader
Owner's choice on the spike's two questions. Marks are typed, one class per kind: in the spike two classes cost about 60 lines with docstrings, and `write` dispatches with one `isinstance` per kind. The reader goes artists → plotir in one stage; `__crawl__` returns plotir marks or a `Group`, not matplotlib calls.

## [2026-12-18] done | Spike through all three layers
Reader → plotir → `write` into `MatplotlibTarget` (pixel-identical replay of a date-line and a stacked-bar figure), `PlotlyChart` (hand-written expected traces) and a fake `RestChartClient` (unknown keys kept; create, get, update, duplicate, export). `uv run pytest -q`: 19 passed, coverage 91%. Commit 6d1ae71.

## [2026-12-18] decision | One `Point` mark per scatter call, colours resolved per point
The existing crawl splits a scatter into one series per colour, because its client wants that. plotir keeps one mark per `scatter` call, with per-point colours and sizes when they differ; colours mapped by value are resolved to hex (the built level). Splitting by colour is the client's job.

## [2026-12-18] decision | Twin axes as `y2`, legend order as labels, marks in drawing order
A `twinx` Axes is read into the chart of its main Axes: `Chart.y2` holds the axis, each mark names its y axis in `yaxis` ("y" or "y2"), as the architecture planned. A twin is found by public API only: a later Axes in the same place that shares x. `Chart.legend_order` holds the legend's labels in its order; matplotlib lists containers (bars, error bars) after other artists, so this order often differs from the drawing order. The reader sorts marks by zorder, then by the order they were added, which is how matplotlib draws them; Plotly then stacks traces the same way. A legend on the twin, `twiny` and figure legends are not read yet.

## [2026-12-18] decision | Stairs and stems from existing marks; boxes wait for the protocol
`stairs` is a step `Line` (unfilled) or a step `Area` (filled); the sides that unfilled stairs draw down to the baseline are not read, as in the existing crawl. matplotlib draws a stairs patch with other line caps than a line, so its test checks that read → replay → read gives the same chart instead of the same pixels. A stem plot is `Group("stem")`: `Point` heads, a `Rule` per stem and the base `Rule`; `MatplotlibTarget.stem` replays it pixel-identical, other clients draw the parts. Boxes move to the protocol step: `boxplot` leaves only lines and no container, so the box numbers can only come from a library that keeps them (the existing crawl reads them from its own Axes subclass).

## [2026-12-18] decision | Heatmap as one mark with values and a colour scale
The owner chose a `Heatmap` mark over one `Rect` per cell: clients such as the in-house gallery client need the values and the colour classes, which cells with colours only would lose. The mark holds column and row centres and edges, the values (None for empty cells), each cell's colour as drawn, and a `Scale` named as in Vega-Lite: "threshold" (class edges, a colour and a name per class; from a `BoundaryNorm` or a colour map with few colours) or "linear" (vmin, vmax and the colour map's full table, so a replay gives the same pixels). Rows go from the lowest y up; `imshow` with origin "upper" keeps row 0 lowest in data units and inverts the axis, which the axis-details step reads. Colour bars (Axes labelled "<colorbar>") are not read as charts.

## [2026-12-18] decision | Number formats as Python format strings
`Axis.format` is a Python format string with the value as x ("{x:,.2f}", "{x:.0%}", "{x:.1f}%"): matplotlib's `StrMethodFormatter` takes it as is, and Plotly's d3 tick formats follow Python's format spec, so the part in braces becomes `tickformat` and the text around it the prefix and suffix. `FormatStrFormatter` ("%.1f", "%d") and `PercentFormatter` with fixed decimals are translated; the automatic formatters give None; other formatters (e.g. `FuncFormatter`) are reported as unread. An inverted axis needs no field: its limits are in drawn order (higher value first). Fixed ticks whose labels name them become `Axis.ticks` and `Axis.tick_labels` (matplotlib's `set_yticks(ticks, labels)` names).

## [2026-12-18] decision | Axes filters next to `__crawl__`; Box with Plotly names; periods open
Owner's choices. Besides `__crawl__` on containers and artists, the reader takes filters, `filter(ax, chart) -> chart`, because the in-house library keeps period notes and box numbers on the Axes, not on artists. The `Box` mark names its numbers as Plotly and Vega-Lite do (lowerfence, q1, median, q3, upperfence, outliers), not as matplotlib's `bxp`. Tests use a small library of their own (`tests/boxlib.py`): a `BoxContainer` with `__crawl__` and a filter. Tick labels set as text (`FixedFormatter`) are now kept even when they show their positions, since the replay must show the same text ("1", not "1.0"). How plotir holds periods is open (ROADMAP Q).

## [2026-12-18] decision | Periods through the inverse of the axis's conversion
Owner's idea. pandas plots a `PeriodIndex`, and a `DatetimeIndex` with a regular frequency, at period numbers (2024Q1 is 216) with its own converter, locator and formatter; the reader read them as plain numbers. Each library's unit machinery knows its encoding, so it also gives the inverse: the reader looks for `__crawl_values__(axis, numbers) -> (values, time_unit)` on the converter, the major locator and the major formatter, in this order. plotbridge brings the inverse of pandas' time axis (numbers to period starts, frequency from pandas' formatter); the in-house library adds the method to its own converter. plotir has no "period" unit kind: a date axis gets `time_unit` (Vega-Lite `timeUnit`, Plotly `xperiod`) only if the values of every series report the same unit (annotations do not count, as in the in-house gallery client, which writes periods only if every series has periods of one frequency); the in-house library may mix periods and dates on one axis, which is then read as dates and reported. pandas joined the test group.

## [2026-12-18] decision | Renamed to chartbridge, format chartir
Owner's choice. The package is "chartbridge" and the format "chartir" (were "plotbridge" and "plotir"): the targets (Plotly, dygraphs, Vega-Lite, chart services) call themselves charting libraries, and the code already says "chart" (`ir.Chart`, `ChartClient`). All four names were free on PyPI (2026-12-18). Entries above keep the old names.
