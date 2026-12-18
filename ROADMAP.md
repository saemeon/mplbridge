# Roadmap
Bridge charts between plotting libraries through chartir, a neutral, versioned chart format.

## In progress

## Todo
- [ ] [Reader covers the crawl](#reader-covers-the-crawl)
- [ ] [dygraphs as the first user](#dygraphs-as-the-first-user)

## Review

## Ideas
- Vega-Lite client, checked by rendering with vl-convert
- JSON form and JSON Schema of chartir, with golden fixtures in JSON
- Reuse matplotlylib's test figures as fixtures, after a licence check
- Guard test for each private matplotlib API the reader uses; CI against matplotlib's development version

## Topics

### First version
The design: `devdocs/architecture.md`. Decisions: `devdocs/log.md`.

#### Reader covers the crawl
done when: the in-house library's export tests pass with its crawl replaced by chartbridge's reader (through a shim to its old records), run in that library (owner)
Each step: reader + chartir node + `MatplotlibTarget` (pixel round trip) + `PlotlyChart` (expected traces) + tests.
- [x] bars: horizontal, side by side (`Group("dodge")`), stacks with negative parts
- [x] areas: `fill_between`, `stackplot` (stack of areas)
- [x] scatter and bubbles
- [x] error bars, also on bars
- [x] annotations: `axhline`/`axvline` (rule), `axhspan`/`axvspan` (rect), `text`, `annotate` arrows
- [x] twin axes (`y2`), legend order, z-order
- [x] step lines, stairs, stems (`Group("stem")`)
- [x] pie (`Arc`, `Group("pie")`)
- [x] heatmap (`imshow`, `pcolormesh`, `pcolor`) and its colour scale
- [x] axis details: scale (log), inverted, number format, tick names on a value axis
- [x] the `__crawl__` / `Container` protocol and Axes filters, tested with a small library of its own in the tests; boxes (`Box` mark) come through it
- [x] periods: the inverse of an axis's conversion (`__crawl_values__` on converter, locator or formatter; pandas built in), `Axis.time_unit`
- [ ] shim to the old records and the export tests, in the in-house library (owner)
- Q: Do tables go into chartir (like Pandoc's `Table`), or stay out of chartbridge?
  - why: the existing crawl also reads tables; the table drawing moves to mpltablelayers at the same time
  - options: chartir `Table` node | out of scope
  - proposed: out of scope for the first version; decide when the table drawing has moved

#### dygraphs as the first user
done when: a matplotlib time-series figure becomes a dygraphs chart through chartbridge (reader → chartir → a dygraphs client), with tests
- dygraphs is the owner's own package, so it can be the first user outside the in-house library [owner 2026-12-18]
- Q: Where does the dygraphs client live?
  - why: chartbridge stays generic; dygraphs owns its config vocabulary
  - options: in dygraphs, with chartbridge as an optional dependency (`dygraphs.from_matplotlib`) | in `chartbridge.clients`, with dygraphs as an optional extra
  - proposed: in dygraphs, like the in-house client: chartbridge keeps the protocol, each library keeps its client
