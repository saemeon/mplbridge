# Roadmap
Bridge charts between plotting libraries through plotir, a neutral, versioned chart format.

## In progress

## Todo
- [ ] [Reader covers the crawl](#reader-covers-the-crawl)
- [ ] [dygraphs as the first user](#dygraphs-as-the-first-user)

## Review

## Ideas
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
- [x] annotations: `axhline`/`axvline` (rule), `axhspan`/`axvspan` (rect), `text`, `annotate` arrows
- [x] twin axes (`y2`), legend order, z-order
- [x] step lines, stairs, stems (`Group("stem")`)
- [x] pie (`Arc`, `Group("pie")`)
- [x] heatmap (`imshow`, `pcolormesh`, `pcolor`) and its colour scale
- [x] axis details: scale (log), inverted, number format, tick names on a value axis
- [x] the `__crawl__` / `Container` protocol and Axes filters, tested with a small library of its own in the tests; boxes (`Box` mark) come through it
- [ ] periods
- Q: How does plotir hold periods (e.g. quarters)?
  - why: the in-house library draws periods on a date axis and notes on the Axes which positions stand for which period; its gallery client takes periods or dates, one kind per chart
  - options: axis unit "period" with period strings ("2024Q1") | per mark: `periods` next to the datetime x | an `Axis.time_unit` ("year", "quarter", "month", "day"), x values stay datetimes at the period start (Vega-Lite `timeUnit`, Plotly `xperiod`)
  - finding: pandas plots a `PeriodIndex`, and a `DatetimeIndex` with a regular frequency, as period ordinals (2024Q1 → 216, Jan 2024 → 648) with its own `PeriodConverter` and a locator and formatter that hold the frequency; the reader today reads these as plain numbers
  - proposed (owner's idea): the reader asks the axis's unit machinery (converter, locator or formatter) for the inverse of its conversion: numbers → values, with the unit kind and `Axis.time_unit`; plotbridge ships inverses for matplotlib's dates and categories and for pandas, and a library such as the in-house one adds the inverse to its own converter
- [ ] shim to the old records and the export tests, in the in-house library (owner)
- Q: Do tables go into plotir (like Pandoc's `Table`), or stay out of plotbridge?
  - why: the existing crawl also reads tables; the table drawing moves to mpltablelayers at the same time
  - options: plotir `Table` node | out of scope
  - proposed: out of scope for the first version; decide when the table drawing has moved

#### dygraphs as the first user
done when: a matplotlib time-series figure becomes a dygraphs chart through plotbridge (reader → plotir → a dygraphs client), with tests
- dygraphs is the owner's own package, so it can be the first user outside the in-house library [owner 2026-12-18]
- Q: Where does the dygraphs client live?
  - why: plotbridge stays generic; dygraphs owns its config vocabulary
  - options: in dygraphs, with plotbridge as an optional dependency (`dygraphs.from_matplotlib`) | in `plotbridge.clients`, with dygraphs as an optional extra
  - proposed: in dygraphs, like the in-house client: plotbridge keeps the protocol, each library keeps its client
