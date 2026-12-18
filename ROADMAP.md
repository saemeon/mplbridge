# Roadmap
Bridge charts between plotting libraries through plotir, a neutral, versioned chart format.

## In progress

## Todo
- [ ] [Reader covers the crawl](#reader-covers-the-crawl)

## Review

## Ideas
- dygraphs client: a thin `ChartClient` over `Dygraph`
- Vega-Lite client, checked by rendering with vl-convert
- JSON form and JSON Schema of plotir, with golden fixtures in JSON
- Reuse matplotlylib's test figures as fixtures, after a licence check
- Guard test for each private matplotlib API the reader uses; CI against matplotlib's development version

## Topics

### First version
The design: `devdocs/architecture.md`. Decisions: `devdocs/log.md`.

#### Reader covers the crawl
done when: the in-house library's export tests pass with its crawl replaced by plotbridge's reader (through a shim to its old records), run in that library (owner)
Each step: reader + plotir node + `MatplotlibTarget` (pixel round trip) + `PlotlyChart` (expected traces) + tests.
- [x] bars: horizontal, side by side (`Group("dodge")`), stacks with negative parts
- [x] areas: `fill_between`, `stackplot` (stack of areas)
- [x] scatter and bubbles
- [x] error bars, also on bars
- [ ] annotations: `axhline`/`axvline` (rule), `axhspan`/`axvspan` (rect), `text`, `annotate` arrows
- [ ] twin axes (`y2`), legend order, z-order
- [ ] stairs, stems, boxes
- [ ] pie (arc) and heatmap (rect cells with a colour scale)
- [ ] axis details: scale (log), inverted, number format, tick names on a value axis
- [ ] period unit kind and the `__crawl__` / `Container` protocol, tested with a small library of its own in the tests
- [ ] shim to the old records and the export tests, in the in-house library (owner)
- Q: Do tables go into plotir (like Pandoc's `Table`), or stay out of plotbridge?
  - why: the existing crawl also reads tables; the table drawing moves to mpltablelayers at the same time
  - options: plotir `Table` node | out of scope
  - proposed: out of scope for the first version; decide when the table drawing has moved
