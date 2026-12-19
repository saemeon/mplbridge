# Roadmap
Read matplotlib figures into chartir, a neutral, versioned format for charts and tables, and write them to other targets through clients.

## In progress

## Todo
- [ ] [Release 0.1.0a1](#release-010a1)
- [ ] [Reader covers the crawl](#reader-covers-the-crawl)
- [ ] [dygraphs as the first user](#dygraphs-as-the-first-user)
- [ ] [Reader gaps from the shim run](#reader-gaps-from-the-shim-run)
- [ ] [Tables in chartir](#tables-in-chartir)
- [ ] [Cell blocks for table clients](#cell-blocks-for-table-clients)

## Review

## Ideas
- Table writers (owner, 2026-12-19): read mpltablelayers' public table description and write HTML, Excel, Plotly `go.Table` and the chartir Table node here; mpltablelayers reaches them through optional `Table.to_...()` methods. Waits for the table description design in mpltablelayers.
- Vega-Lite client, checked by rendering with vl-convert
- JSON form and JSON Schema of chartir, with golden fixtures in JSON
- Reuse matplotlylib's test figures as fixtures, after a licence check
- Guard test for each private matplotlib API the reader uses; CI against matplotlib's development version
- Table selection engine on the Table node (owner: not now, keep in mind)

## Topics

### First version
The design: `devdocs/architecture.md`. Decisions: `devdocs/log.md`.

#### Reader covers the crawl
done when: the in-house library's export tests pass with its crawl replaced by mplbridge's reader (through a shim to its old records), run in that library (owner)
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
- tables are in scope: the table drawing moves to mpltablelayers, and tables should export through chartir to other formats too [owner 2026-12-18]; design: `devdocs/design-tables.md`, item "Tables in chartir"

#### Reader gaps from the shim run
done when: each gap below is read, or reported in `unread`, with a test that failed before the fix
From the first run of the in-house export tests on the reader (2026-12-18), and the design review and coverage audit of the same day.
- [x] dates without an inverse: use the drawn numbers (`convert_units`, `num2date`), not `astype` of the data (pandas Periods became period ends)
- [x] limits do not go through the inverse (a limit at a period position snapped to the period start)
- [x] set or automatic limits: keep whether the user set them (`get_autoscale*_on`)
- [x] style fields: `Line` marker size and alpha; RGBA rect colours (API cut)
- [x] style fields: marker face colour (hollow markers); hatches (`pattern`, `patterncolor`); per-bar colours
- [x] annotations: an annotation without text (arrow alone), a lone `FancyArrowPatch`, an annotation in axes fractions, arrow `linewidth` and shrink
- [x] texts, annotations and lines across the plot shifted by points (`offset points`, `offset pixels`, `ScaledTranslation`, `offset_copy`), and a text at x in data and y in axes fractions: `Text.offset`, `Rule.offset`
- [ ] annotations: other arrowprops (e.g. `connectionstyle`) and `bar_label`; a shifted data line (`Line` has no offset)
- [x] `LineCollection` of straight segments (vlines, hlines, eventplot, network edges) as `Rule`s, `broken_barh` as `Rect`s, `axline` as a `Rule` across the view
- [x] `quiver` in data units as arrows (other units: an unread note)
- [ ] LineCollections of paths with more than two points
- [x] error bars: `errorevery` (fewer ends than centres breaks `ErrorBar`)
- [x] error bar limits (`lolims` and the like) as fields
- [x] dodged bars on a date axis (no "dodge" today; their offsets must not vote for the time unit): a dodge keeps the shared positions
- [x] a stack with one positive and one negative part per position
- [x] empty artists (legend handles only) are not marks; hidden artists are skipped; blank texts give no unread note
- [x] points coloured by value keep their classes and names; a colourbar as their legend
- [x] number formats: "%d" keeps the integer kind (`{x:d}`); `PercentFormatter` with automatic decimals
- [x] `PercentFormatter(xmax=1)` without a symbol, or with any `xmax`: `Axis.format_factor`; automatic decimals: `Axis.format_auto`
- [x] tick names drop empty labels
- [x] transforms compared by identity, not by value (a text in figure coordinates passed as axes coordinates); `axhline` on an empty Axes reads as a line
- [x] marker "." in `plot` and `scatter` read the same way
- [x] an artist id (`gid`) on marks, for series keys (`key`)
- [x] a line with category or date y values crashes the read
- [x] one artist that fails must become an `unread` note, not an exception
- [x] silent drops: `Table`, inset and child axes, secondary axes, figure legends (`Figure.unread`), polar and 3D projections land in `unread`
- [x] boxplot lines read as `Box`, not as plain lines
- [x] legend on the twin axes, figure legends
- [x] legend and colour-class nodes (`devdocs/design-legends.md`), chartir 0.3
- [x] legend handles without data (zero-size rectangles, empty lines, as seaborn adds) keep their labels and colours as legend entries

#### Cell blocks for table clients
done when: mplbridge and mpltablelayers agree in writing on the block format that the table client interface takes and the selection engine's `Cells` gives, and the tables design (`devdocs/design-tables.md`) states it
- mplbridge defines the table client interface on plain cell blocks and does not depend on the selection engine; the engine is mixed in on top [owner 2026-12-18]
- [x] agree the block format with the mpltablelayers coordinator: half-open row and column ranges on `grid(table)`, exact disjoint rectangles (their `Cells.rects()`), the node records spacer columns, empty rows, title rows and the label-column count
- [x] the tables design states the block format, the base class on blocks and the mixin (section 4.1 on the tables branch, 7fb79eb)
- [x] agree what `host.table_spec()` returns: a structural `GridLike` (index, columns, drawn rows and columns as tracks of region and position, title labels), defined in the engine and never imported by mplbridge
- [x] the tables design states `GridLike` and how `TableClient.table_spec()` builds it from the node (section 4.1 on the tables branch, ea0881e)

#### Tables in chartir
done when: an mpltablelayers table with a two-level header, title rows and shading reads into a `Table` node and writes to HTML, CSV and Pandoc JSON with expected outputs, and an mpltablelayers round trip gives the same node
Design: `devdocs/design-tables.md` (proposal 2026-12-18). A table is a node next to `Chart` in a `Figure`, with reader → node → table clients [owner 2026-12-18]. Part of chartir 0.3, with legends. The node is Pandoc-shaped and generic: Pandoc's structure and names where they fit, departures only for values, formats and resolved styles (design section 2.5) [owner 2026-12-18].
- Being built on branch `claude/tables-design-2b3eb5` on the design's recommended answers, owner review at merge (owner 2026-12-18: build now, bring it together later); the questions below stay open until then
- [ ] owner answers the questions below
- [x] node in `ir.py` (Pandoc-shaped, values next to texts, styles resolved per cell), its classes in `ir.CLASSES`, `Figure.tables`, golden JSON fixtures
- [x] reader: route `__crawl__` results by type, Axes roles (table only, chart and table), filters on tables (`table_filters`); a test library with a table `Container`
- [x] `TableTarget`, `TableClient` on cell blocks with the style scopes, `write_table` and `write_figure`, helpers `grid`, `rects`, `ranges`, `uniform`, `scopes` (`mplbridge.table`)
- [x] writers: HTML, CSV, Pandoc JSON (`mplbridge.clients.html_table`, `csv_table`, `pandoc_table`) with hand-written expected outputs
- [ ] check the Pandoc JSON with `pandoc -f json` (pandoc is not installed where it was built)
- [x] writer: Markdown pipe tables (`mplbridge.clients.markdown_table`)
- [x] writer: Excel (`mplbridge[excel]`, `mplbridge.clients.excel_table`)
- [x] writer: LaTeX booktabs (`mplbridge.clients.latex_table`)
- [ ] compile the LaTeX and Typst outputs (no TeX or Typst where they were built)
- [x] showcase: README with charts and tables, example `examples/plot_table_formats.py`
- [ ] docs site: `mkdocs build --strict` stops because `docs/` does not exist, and the gallery plugin (mkdocs-gallery) is not in the doc group
- [x] writer: Typst (`mplbridge.clients.typst_table`)
- [x] writer: great_tables (`mplbridge[gt]`, `mplbridge.clients.gt_table`)
- [ ] writer: Plotly `go.Table`
- [x] painter's order: `TableClient.layered` and `mplbridge.table.layers` [owner 2026-12-18]
- [ ] fallback reader for a plain matplotlib or blume `Table` (texts, no values); matplotlib round trip
- [ ] proposals M1–M12 of the design to mpltablelayers' roadmap, in its own session
- Q: Does a library return a table through the same `__crawl__` as marks, or through a method of its own?
  - why: one protocol is simpler for libraries; a separate name makes the intent explicit and needs no routing by return type
  - options: same `__crawl__`, routed by return type | `__crawl_table__()`
  - proposed: same `__crawl__`
- Q: Do table clients take the whole node (`TableTarget.table(node)`) instead of a call per row and cell?
  - why: charts go call by call; tables are one structure that Pandoc, HTML and Excel writers walk as a whole
  - options: whole node | call per element
  - proposed: whole node, with shared helpers; a `TableClient` and a shared REST base only when the in-house table client moves
- Q: Do axes over table cells (sparklines) become part of the cell (`Cell.chart`), or stay separate charts?
  - why: a nested chart makes the node recursive; separate charts lose which cell they belong to
  - options: separate charts now, `Cell.chart` when a client needs it | `Cell.chart` now
  - proposed: separate charts now
- Q: Does the table node keep only resolved cell styles, or also an optional list of verb records (resolved cell positions, verb name, properties) from mpltablelayers' selection engine?
  - why: verb records keep the styling intent, let a writer back to mpltablelayers replay it and give layers a path into chartir; they add a library-specific list to the node (design section 2.2)
  - options: resolved styles only | resolved styles plus optional verb records | verb records with keys as the styling form
  - proposed: no recommendation in the design; the mplbridge coordinator holds that resolved styles stay the contract and verb records are acceptable as an extra

#### dygraphs as the first user
done when: a matplotlib time-series figure becomes a dygraphs chart through mplbridge (reader → chartir → a dygraphs client), with tests
- dygraphs is the owner's own package, so it can be the first user outside the in-house library [owner 2026-12-18]
- the client lives in the dygraphs package, with mplbridge as an optional dependency [owner 2026-12-18]; built in its own session

### Release

#### Release 0.1.0a1
done when: mplbridge 0.1.0a1 is on PyPI (owner)
The dygraphs package and an in-house library need it from PyPI. Release steps: `CONTRIBUTING.md`, "Releasing".
- [x] docs build with `mkdocs build --strict`; CHANGELOG has one 0.1.0a1 entry; classifiers and keywords; publish workflow runs on a pushed `v*` tag
- [x] release check: `uv build`, `twine check` passed, sdist without repo notes, the wheel imports with and without extras (built as 0.1.0a1 with `SETUPTOOLS_SCM_PRETEND_VERSION`)
- [ ] set the date of 0.1.0a1 in `CHANGELOG.md` on the release day
- Q: Create the GitHub repo `saemeon/mplbridge` (public) and push main?
  - why: the publish and docs workflows run on GitHub; trusted publishing names this repo
  - options: done | later | drop
  - proposed: done
- Q: Add the trusted publisher on PyPI: project mplbridge, owner saemeon, repo mplbridge, workflow `publish.yml`, environment `pypi`?
  - why: `publish.yml` uploads through trusted publishing, without a token; a pending publisher also creates the project on the first upload
  - options: done | later | drop
  - proposed: done
- Q: Create the environment `pypi` in the GitHub repo settings?
  - why: `publish.yml` runs in that environment; GitHub creates it on the first run if it is missing, but then without protection rules
  - options: done | later | drop
  - proposed: done
- Q: Tag main `v0.1.0a1` and push the tag (`git tag v0.1.0a1`, `git push origin v0.1.0a1`)?
  - why: the pushed tag sets the version and starts the publish workflow
  - options: done | later | drop
  - proposed: done after the steps above
- Note: dygraphs pins `mplbridge>=0.1` in its `matplotlib` extra, which pip does not match with 0.1.0a1; it needs `mplbridge>=0.1.0a1`.
