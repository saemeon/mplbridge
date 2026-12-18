# chartbridge

hub: toolkit
kind: library
stage: alpha
naming reference: Vega-Lite for the IR, matplotlib (Axes API) for reader calls and client plotting methods, datawrapper (REST verbs) for client server calls, Pandoc for document structure; Python verbs (`to_`, `from_`) first; plain English where none of them has a term

Reads a matplotlib figure into chartir, a neutral, versioned chart format (an intermediate representation, IR), and writes chartir to chart clients: matplotlib (round trip), Plotly, dygraphs, and clients of REST chart services (`ChartClient`, `RestChartClient`).

## Commands
- Setup: `uv sync --group dev`
- Tests: `uv run pytest -q`
- Lint: `uv run prek run --all-files`
- Docs: `uv run mkdocs serve`

## Facts
- Read `devdocs/memory.md` before larger tasks. The design: `devdocs/architecture.md`.
- "chartbridge" is the package; "chartir" is the format (version field, schema, `.chartir.json`).
- The package stays generic: no names of in-house libraries or services in any tracked file or commit message. A local, untracked git hook checks this (see `devdocs/memory.md`).
- `MANIFEST.in` keeps CLAUDE.md, ROADMAP.md, `devdocs/` and `.claude/` out of the sdist.
- Extension is by protocol, not by registry: a library gives its artists or containers a `__crawl__` method.
