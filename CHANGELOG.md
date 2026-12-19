# Changelog

All notable changes to mplbridge are documented here. The format is
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0a1] - YYYY-MM-DD

### Added
- Initial release. mplbridge reads matplotlib figures into chartir 0.5, a neutral, versioned format for charts and tables, and writes chartir to clients. Each client reports what it cannot show as problems.
- Reader (`mplbridge.read`): lines, bars, areas, points, error bars, boxes, rules, rectangles, texts and arrows, arcs and pies, heatmaps, stacks and dodges; axes with scales, formats, dates, periods and categories; legends and colour bars; tables through the `__crawl__` protocol. What it cannot read becomes an `unread` note.
- chartir (`mplbridge.ir`): typed nodes with a JSON form (`to_json`, `from_json`) and a version check. `attrs` on `Chart`, `Axis` and `Group` keep a library's own facts, under namespaced keys.
- Chart clients: matplotlib (`MatplotlibTarget`, the round trip) and Plotly (`PlotlyChart`). Base classes `Target` and `ChartClient` for other chart clients.
- Table clients: HTML, CSV, Pandoc JSON, Markdown, LaTeX, Typst, Excel and great_tables. Base classes `TableTarget` and `TableClient` for other table clients.
- Optional extras: `mplbridge[plotly]`, `mplbridge[excel]` (openpyxl) and `mplbridge[gt]` (great_tables and pandas).
