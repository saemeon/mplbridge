# Changelog

All notable changes to mplbridge are documented here. The format is
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Removed
- `RestChartClient`. It had one user, and that user keeps its own service calls. A client of a chart service subclasses `ChartClient` and implements its own service calls (owner's decision, 2026-12-18).

### Changed
- Heatmaps (`imshow`, `pcolormesh`) whose tick labels sit at the cell centres, with cells one wide, get category axes with those names; `Heatmap.x` and `y` hold the names and the edges are in category positions. Names at number ticks may start at any position one apart, e.g. at 0.5 for `pcolormesh` cells.
- The reader reads names at number ticks as a category axis when they sit exactly on the marks: ticks one apart at whole numbers, no name that reads as a number, every mark on a tick and a mark on every tick, and only bars, boxes, lines, points and error bars on the axis (`ax.bar(range(n)); ax.set_xticks(range(n), names)`). Other named ticks stay `Axis.ticks` and `Axis.tick_labels`. `MatplotlibTarget.set_xunit` and `set_yunit` give a category axis its names in order before the marks, so the pixel round trip holds.
- chartir 0.4, additive: `Chart.grid_position` (the cells of the subplot grid a chart takes, half-open as table blocks, from `get_subplotspec`) and `Chart.grid_shape` (rows and columns of that grid), None off a grid or on a nested grid; and `Group.attrs`, the data behind a group as JSON values (as Pandoc's Div attributes), e.g. a histogram's "bins" and "counts" or a library's waterfall "steps" and "total". The `Group` docstring lists the core kinds and their attrs (stack, dodge, with_errors, stem, pie, histogram, facets); a library's own kind stays namespaced. A 0.3 file reads without change.
- The package is renamed from chartbridge to mplbridge: `import mplbridge`. matplotlib is the only reader. The format keeps its name, chartir (owner's decision, 2026-12-18).
- Unread notes name the artist first (its type, and its label if it has one), then say what is missing or what the reader reads instead, e.g. "Polygon 'shape': only rectangles, wedges, stairs and straight arrows are read of patches". Clients show these notes to users (owner's decision, 2026-12-18).
- chartir 0.3: legends as nodes (owner's approval, 2026-12-18). `Chart.legends` and `Figure.legends` hold `Legend` nodes (entries, title, Vega-Lite `orient`, top-left corner, columns, frame, or a colour bar's `Scale`); `LegendEntry` has label, symbol, colour, dash, shape and group. They replace `Chart.legend` and `Chart.legend_order`; a 0.2 file still reads. `Target.legend(legend)` is called once per legend.
- A "dodge" group keeps the shared positions as `x` in every part; the client sets the parts apart, as Vega-Lite's `xOffset`. The reader finds the dodge on the drawn numbers, so bars side by side on names and on dates are read. `MatplotlibTarget` gets a `dodge` method.
- chartir 0.2, a hard cut of the alpha API (owner's decision, 2026-12-18):
  - every colour is "#rrggbbaa", rounded half up as Agg draws; the `alpha` fields are gone; `Box.color` is the fill and `Box.edgecolor` the outline;
  - neutral style values: `dash` replaces `linestyle`, `shape` and `Line.size` replace `marker`, `interpolate` replaces `step`, `Text.align` and `Text.baseline` replace `ha` and `va`, `Text.arrowhead` and `Text.arrowtail` replace `arrowstyle`;
  - `Chart.axes` (axes by ID, each with `orient`) replaces `Chart.x`, `Chart.y` and `Chart.y2`; `Chart.x` and `Chart.y` remain as properties, with `Chart.axis(id)` and `Chart.replace_axis(axis)`; every mark has `xaxis`;
  - target methods get the typed mark (`line(mark)`) and group methods the `ir.Group`; axis setters take `xaxis` or `yaxis`; `set_ytimeunit`;
  - `write` returns the problems and no longer adds them to `target.problems`; `ChartClient.from_chart(chart)` keeps them.

### Added
- `Target.set_xunit` and `Target.set_yunit(unit, categories, orient=..., xaxis=/yaxis=)`: `write` calls them for every axis before any mark, so a target that turns values into positions (category names, dates in axes coordinates) knows the axes first. The default does nothing; other calls keep their order.
- `Axis.grid`, `Axis.labels` and `Axis.tick_step` in chartir 0.3: grid lines at the major ticks, whether the tick labels show (hidden by `tick_params`, a `NullFormatter`, empty labels or a hidden axis), and the step of a `MultipleLocator`. On a date axis, `Axis.format` holds the strftime format of a `DateFormatter`. New target methods `set_xgrid`, `set_ygrid`, `set_xticklabels_visible`, `set_yticklabels_visible`, `set_xtickstep` and `set_ytickstep`; `set_xformat` and `set_yformat` take a date format. `MatplotlibTarget` draws all four back; `PlotlyChart` maps them to `showgrid`, `showticklabels`, `dtick` and a d3 time `tickformat`, and refuses date codes that d3 reads in another way. `PlotlyChart` now turns off the grid lines of its template on axes without `Axis.grid`.
- Tables in chartir 0.3: `Figure.tables` holds `Table` nodes, structured as Pandoc's table (column specs, head rows, bodies with title rows, foot, cells with row and column spans) with per cell the value, the text as drawn, its format string, rich text (`Inline`), footnote marks and a resolved `CellStyle`. Built on the design's recommended answers (`devdocs/design-tables.md`), for the owner's review.
- The reader routes a `__crawl__` result that is an `ir.Table` to `Figure.tables`, also from a table artist in `ax.tables`; the table takes the artist's gid as its key. An Axes that holds such tables and no marks gives no chart. `read_figure` takes `table_filters`, functions `filter(ax, table) -> table`. `read_axes` notes a table it found in `unread`.
- Table clients: `TableTarget` (one method, `table`), `TableClient` on cell blocks with style scopes (`style_rows`, `style_columns`, `style_levels`, `style_cells`, with fallback to cells and no silent widening), `write_table` and `write_figure`. Helpers in `mplbridge.table`: `grid`, `rects`, `ranges`, `uniform`, `scopes`.
- `TableClient.problem`, a hook that words or counts what no style scope takes.
- `TableClient.style_cells` can leave out some blocks: `Unsupported(..., blocks=...)` names them.
- `ColSpec.start`: the start of the period a column shows, next to its key as given.
- Style scopes after review: a merged cell is styled whole or not at all (the scope "partial" for parts of one, reported as problems); selected title cells of a covered column are no longer dropped; `Scope.labels` and `Scope.header` replace `Scope.flag`.
- The reader turns numpy scalars, NaN, NaT, `pandas.NA`, timestamps and `Period` keys of a crawled table into JSON values.
- `write_table` keeps the problems in a `TableClient`'s `problems`. HTML checks colours and quotes font names; Pandoc writes newlines as line breaks.
- The example `examples/plot_table_formats.py`: a styled matplotlib table, read through `__crawl__` and written to every table format. The README opens with charts and tables.
- Painter's order for table clients (owner's decision, 2026-12-18): `TableClient.layered = True` declares that a later style overwrites an earlier one, and `write` then sends whole columns first, then rows, head rows and cells, so a column crossed by a row of another value comes whole (`mplbridge.table.layers`). The default is unchanged.
- `CellWriter` (`mplbridge.clients._cells`), the base of table writers that keep spans and styles per cell and report what their format cannot show as problems.
- great_tables (`mplbridge.clients.gt_table`: `to_gt`, `GtWriter`; optional extra `mplbridge[gt]` with great_tables and pandas): a `GT` object with the label column as stub, title rows as row groups, upper head rows as column spanners, texts as HTML, column alignment and widths, caption as title, notes as source notes, and cell styles through `tab_style`. Foot rows, spacer rows, indents and head texts above the stub are problems.
- Typst tables (`mplbridge.clients.typst_table`: `to_typst`, `TypstWriter`): `table.header` and `table.footer`, `table.cell` with colspan, rowspan, fill, alignment and stroke, `strong` and `emph`, text colour, size and font, indents, column widths, row heights, a caption in a `figure`, notes after the table. A cell alignment equal to its column's is left out of the cell.
- LaTeX booktabs tables (`mplbridge.clients.latex_table`: `to_latex`, `LatexWriter`): `\toprule`, `\midrule`, `\bottomrule`, `\multicolumn` and `\multirow` (package multirow), bold, italic, text and cell colours (`\usepackage[table]{xcolor}`), indents, black bottom borders as `\cmidrule`, spacer rows as `\addlinespace`, a caption in a `table` float, notes in small type. The first line names the packages it needs. Font sizes and families, vertical alignment, other borders and transparent colours are problems.
- Excel sheets (`mplbridge.clients.excel_table`: `to_excel`, `ExcelWriter`, `number_format`; optional extra `mplbridge[excel]` with openpyxl): values with number formats translated from `Cell.format`, merged cells, fills, fonts, alignment, indents, borders, row heights, notes as cell comments. Transparent colours and formats without an Excel number format are problems.
- Markdown pipe tables (`mplbridge.clients.markdown_table`: `to_markdown`, `MarkdownWriter`): head rows joined per column, bold and italic as `**` and `*`, column alignment, notes as GFM footnotes, the caption as "Table: ...". Spans, colours, fonts, indents, borders and cell alignments that are not the column's are problems.
- Table writers without dependencies: HTML (`mplbridge.clients.html_table`), CSV with values or texts (`mplbridge.clients.csv_table`) and Pandoc's JSON AST (`mplbridge.clients.pandoc_table`), each a function and a `TableTarget`.
- Shifts in points: `Text.offset` and `Rule.offset`. The reader reads annotations at `offset points` or `offset pixels`, and texts and lines across the plot whose transform is followed by a pure shift (`ScaledTranslation`, `offset_copy`), e.g. a line extended over the ticks and its label. An arrow alone from an offset is read at its drawn start. `MatplotlibTarget` draws shifts and texts at x in data and y in axes fractions; `PlotlyChart` shifts texts and refuses shifted rules.
- `fill_betweenx` is read as an `Area` with `orient="horizontal"`; `MatplotlibTarget` draws it back, `PlotlyChart` refuses it.
- Labelled artists that draw nothing (legend handles) name the unlabelled series of their colour also when no legend is drawn (owner's decision, 2026-12-18).
- Error bar limits: `ErrorBar.lolims`, `uplims`, `xlolims` and `xuplims` per point, read from the arrows `errorbar` draws (they were read as plain caps, with a note). `MatplotlibTarget` draws them; `PlotlyChart` refuses them.
- An annotation in axes fractions is read as a `Text` in axes coordinates; a sloped `axline` is clipped to the view in x and in y (it ran past the top or bottom), and one that misses the view gives no mark.
- Arrows alone: an annotation without text, a straight `FancyArrowPatch` (e.g. network edges) and a `Quiver` in data units are read as a `Text` with empty text and an arrow, at the ends as drawn (after `shrinkA` and `shrinkB`). `Text.arrowwidth` keeps the arrow's line width; annotation arrows may have `linewidth`, `shrinkA` and `shrinkB`.
- `Axis.format_factor` and `Axis.format_auto`: tick labels that show the value times a factor (`PercentFormatter` with any `xmax`, also without a symbol) and decimals that follow the view. `FormatStrFormatter` with text around the number is read. `set_xformat` and `set_yformat` take `factor` and `auto`; `PlotlyChart` refuses a factor.
- The reader names unlabelled series after the legend entry of their colour, when the entry's symbol fits the mark (seaborn labels only its handles), with a note when one entry names several marks. A scatter with one colour per class gets `Point.classes`. Seaborn's subtitles become entry groups. Figure legends, legends added with `add_artist` and colour bars are read.
- `Point.values` and `Point.scale` keep the values of `scatter(c=values)` and their colour scale.
- `MatplotlibTarget` and `PlotlyChart` draw legends with groups, places and entries without marks; `MatplotlibTarget` draws colour bars, `PlotlyChart` those of heatmaps.
- JSON form of chartir: `ir.to_dict`, `ir.from_dict`, `ir.to_json`, `ir.from_json`, with a version check and golden fixtures.
- `Target.group` for a library's own group kinds.
- `twiny` is read as the axis "x2".
- Zero-size rectangles (seaborn's legend handles) are left out as empty artists.
- A horizontal or vertical `axline` is read as a rule across the plot, as `axhline` and `axvline`.
- `write` reports a "dodge" group that the target drew as separate, overlapping bars. A container whose artists all belong to a `__crawl__` container is not read again. Series positions from `__crawl__` vote for the axis's time unit.
- Box plots drawn by `Axes.boxplot` (lines or filled patches, either orientation, with outliers and means) are read as `Box`. `MatplotlibTarget` fills boxes with their colour (`color` had overridden the fill).
- `vlines`, `hlines` and other LineCollections of straight segments are read as `Rule`s; `broken_barh` as `Rect`s; `axline` as a `Rule` from one edge of the view to the other. `MatplotlibTarget` draws a rule in data units as a one-segment LineCollection.
- Bars with one part up and one down at each position are read as a stack. Error bars with `errorevery` keep only the centres that have errors; error bars with limits are read with plain caps and an unread note.
- Style fields: `Line.filled` and `Line.markerfill` (hollow markers and marker fills); `pattern` and `patterncolor` on `Bar`, `Area` and `Rect` (matplotlib's hatches); `Bar.colors` for one colour per bar; `key` on every mark, read from the artist's `gid`. The format `{x:d}` shows a value as an integer, as `%d` does; `PercentFormatter` with automatic decimals is read.
- Dates are read from the numbers as drawn, so a converter that draws a period at its start is read right. Axis limits on a date axis are read as dates, not through the inverse, which may snap them to a period start. `Axis.autoscale` says whether the limits follow the data; `set_xlim` and `set_ylim` take `auto`, as matplotlib's do.
- The reader never raises on one artist: a failure becomes an `unread` note. Hidden and empty artists are left out. Tables, inset and secondary axes, artists added with `add_artist`, other projections and figure legends (`Figure.unread`) are reported. Transforms are compared by identity, so `axhline` on an empty Axes is a rule and a text in figure fractions is not read as axes fractions. Empty tick labels are left out.
- The point marker "." is read as a circle of a quarter of the area; a `Line` keeps its alpha and marker size; a line with names or dates on y is read instead of failing.
- chartir nodes `Figure`, `Chart`, `Axis` (unit kinds number, date, category), `Line`, `Bar`, `Group` (`mplbridge.ir`).
- Reader for lines and bars, with stacked bars as `Group("stack")` (`mplbridge.read`).
- `write(chart, target)` with one problems channel (`mplbridge.write`).
- `Target`, `ChartClient` and `RestChartClient` base classes, and `merge` (`mplbridge.client`).
- Horizontal bars, bars side by side as `Group("dodge")`, and stacks with negative parts in any series order; `Target.dodge`.
- `Area` mark from `fill_between` (also `step="post"`), `stackplot` as `Group("stack")`, and pandas' area edge lines dropped; `Target.area`. `Target.stack` and `Target.dodge` take (method, arguments) pairs.
- `Point` mark from `scatter`: one mark per call, sizes and colours per point when they differ, colours by value resolved, marker read from its shape; `Target.point`.
- `ErrorBar` mark from `errorbar` and from bars with `xerr`/`yerr`, grouped with its mark as `Group("with_errors")`, also inside stacks and dodges; `Target.errorbar` and `Target.with_errors`. Group calls can nest.
- `Rule` (`axhline`, `axvline`), `Rect` (`axhspan`, `axvspan`, `Rectangle` patches) and `Text` (`text`, `annotate` with an arrow) marks, with data or axes coordinates; `Target.rule`, `Target.rect`, `Target.text`.
- Twin axes: `Chart.y2` and a `yaxis` field on every mark; `set_ylim` and `set_ylabel` take `yaxis`. `Chart.legend_order` and `Target.legend(labels)`. Marks are read in drawing order (zorder, then the order they were added).
- `Line.step` from `step` and `drawstyle`; `stairs` as a step `Line` or `Area`; stems as `Group("stem")` of `Point` heads and `Rule` stems; `Target.stem`.
- `Arc` mark from `Wedge` patches; slices with one centre become `Group("pie")`; `Target.arc` and `Target.pie`.
- `Heatmap` mark with a Vega-Lite-named colour `Scale` ("threshold" classes or "linear"), from `pcolormesh`, `pcolor` and `imshow`; colour bars are not read as charts; `Target.heatmap`.
- `Axis.scale`, `Axis.format` (a Python format string such as "{x:.1f}%"), `Axis.ticks` and `Axis.tick_labels`; `Target.set_xscale`, `set_yscale`, `set_xformat`, `set_yformat`, `set_xticks`, `set_yticks`. Inverted axes keep their limits in drawn order.
- Extension protocol: a `Container` or artist with `__crawl__(x, y)` returns its own mark; `read_axes(ax, filters)` and `read_figure(fig, filters)` apply `filter(ax, chart) -> chart` functions. `Box` mark (Plotly names: lowerfence, q1, median, q3, upperfence, outliers), `Target.box`. Tick labels set as text are kept as `Axis.ticks` and `Axis.tick_labels`.
- Periods: the reader asks the axis's converter, locator or formatter for `__crawl_values__(axis, numbers)`, the inverse of its conversion; the inverse of pandas' own time axis is built in. `Axis.time_unit` ("year", "quarter", "month", "week", "day"); periods and dates mixed on one axis are read as dates and reported. `Target.set_xtimeunit`; Plotly sets `xperiod`. pandas' `DatetimeConverter` (`x_compat=True`) is read as a date axis.
- `MatplotlibTarget` (round trip) and `PlotlyChart` clients (`mplbridge.clients`).

### Changed

### Fixed
