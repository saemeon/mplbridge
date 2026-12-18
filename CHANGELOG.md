# Changelog

All notable changes to chartbridge are documented here. The format is
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- chartir nodes `Figure`, `Chart`, `Axis` (unit kinds number, date, category), `Line`, `Bar`, `Group` (`chartbridge.ir`).
- Reader for lines and bars, with stacked bars as `Group("stack")` (`chartbridge.read`).
- `write(chart, target)` with one problems channel (`chartbridge.write`).
- `Target`, `ChartClient` and `RestChartClient` base classes, and `merge` (`chartbridge.client`).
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
- `MatplotlibTarget` (round trip) and `PlotlyChart` clients (`chartbridge.clients`).

### Changed

### Fixed
