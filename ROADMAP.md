# Roadmap
Bridge charts between plotting libraries through plotir, a neutral, versioned chart format.

## In progress

## Todo
- [ ] [Reader covers the crawl](#reader-covers-the-crawl)

## Review
- [ ] [Spike through all three layers](#spike-through-all-three-layers)

## Ideas
- dygraphs client: a thin `ChartClient` over `Dygraph`
- Vega-Lite client, checked by rendering with vl-convert
- JSON form and JSON Schema of plotir, with golden fixtures in JSON
- Reuse matplotlylib's test figures as fixtures, after a licence check
- Guard test for each private matplotlib API the reader uses; CI against matplotlib's development version

## Topics

### First version
The design: `devdocs/architecture.md`. Decisions: `devdocs/log.md`.

#### Spike through all three layers
done when: a line chart and a bar chart with categories go reader → plotir → `write` into (1) the matplotlib target with matching pixels, (2) `PlotlyChart(ChartClient)` with the expected `to_config()`, (3) a fake `RestChartClient` with an in-memory transport whose `from_config` → `update_config` → `to_config` keeps unknown keys
- [x] plotir nodes for line, bar, axes with unit kinds, `Group`
- [x] reader for `plot` and `bar` (categories, stacks)
- [x] `write` with the problems channel
- [x] `ChartClient`, `RestChartClient`
- [x] matplotlib target and pixel comparison
- [x] `PlotlyChart`
- Q: Are marks typed, one class per kind, or one generic mark with a kind and attributes?
  - why: decides how `write` dispatches and how the format is checked
  - options: typed classes | one generic class
  - proposed: typed classes. Spike: two mark classes cost about 60 lines in `ir.py` with docstrings; `write` dispatches with one `isinstance` per kind
- Q: Drop the planned call stage of the reader (artists → matplotlib calls → plotir)?
  - why: the spike reads artists → plotir directly and replays through `write`, whose protocol is already matplotlib-shaped
  - options: drop it | keep it for libraries whose `__crawl__` returns calls
  - proposed: drop it; `__crawl__` returns plotir marks or a `Group`

#### Reader covers the crawl
done when: the in-house library's export tests pass with its crawl replaced by plotbridge's reader (through a shim to its old records), run in that library (owner)
- [ ] one mark kind at a time: lines, bars, areas, scatter and bubbles, error bars, boxes, stairs, stems, pie, heatmap, annotations, twin axes
- Q: Do tables go into plotir (like Pandoc's `Table`), or stay out of plotbridge?
  - why: the existing crawl also reads tables; the table drawing moves to mpltablelayers at the same time
  - options: plotir `Table` node | out of scope
  - proposed: out of scope for the first version; decide when the table drawing has moved
