# Design: tables in chartir

Status: being built on branch `claude/tables-design-2b3eb5` (owner, 2026-12-18: build now, bring it together later). The owner decided the node question (2026-12-18, in their words: "I think the intermediate representation should be as generic as possible, so really Pandoc style"): the node is Pandoc-shaped and generic. It follows Pandoc's structure and names where they fit, and departs from Pandoc only where a client needs data that Pandoc lacks (values, formats, resolved styles). Section 2.5 lists each departure.

The other open questions in ROADMAP.md ("Tables in chartir") have no answer yet, so the build takes the recommended answers below. Each is **built on the recommendation, owner review at merge**:

| Question | Answer built |
|---|---|
| Reader (section 3) | the same `__crawl__`, routed by the type it returns |
| Clients (section 4) | the whole node (`TableTarget.table`), plus `TableClient` on cell blocks with the style scopes of 4.2 |
| Excel (section 5) | `mplbridge[excel]`, later |
| Cells with charts (section 2) | sparklines stay separate charts |
| Verb records (section 2.2) | none |
| Grid gaps (section 2.3) | `Table.row_head_columns`; label cells in head and title rows; an empty last row kept as a spacer row |

Section 2.4 lists where the built node differs from the sketch in section 2.

Owner's direction (2026-12-18): a table is not a mark inside a chart. It is a node of its own next to `Chart` in a `Figure`, and it takes the same path as a chart: reader → table node → table clients. Names can still change.

Sources, read on 2026-12-18: this repo's `src/mplbridge/` (`ir.py`, `read.py`, `write.py`), mpltablelayers (`devdocs/design-table-object.md`, `_spec.py`, `_table.py`), the table export of the first in-house user (read only, described in generic terms in section 1), `~/Git/excel_export_utils`. Pandoc's `Table` type and matplotlib's `Table` artist from memory [U]: check them against the Pandoc API docs and matplotlib's `table.py` before the node is built.

The design fits the API cut on main (3f1579b, chartir 0.2): every colour is "#rrggbbaa", style values use Vega-Lite's names (`align`, `baseline`, `fontsize` as on `Text`), the protocol passes typed nodes, `write` returns the problems, and the JSON form is `ir.to_dict` / `ir.from_dict` with the class under "node". Section 2.1 says how the table node fits the JSON form.

## 1. What the first user's table export needs

The in-house export reads a table that its own table function drew, from notes the function leaves on the Axes, and writes it to a table resource of a chart service. In generic terms it needs:

| # | Need | Where it goes in the node (section 2) |
|---|---|---|
| N1 | The values with all their digits, apart from the drawn texts | `Cell.value`, `Cell.text` |
| N2 | The decimals of each number as drawn (per cell; the client sets them by row or by column) | `Cell.format` |
| N3 | Missing values (NaN, or a dash drawn as text) | `Cell.value` None, `Cell.text` as drawn |
| N4 | Column keys that are periods (year, quarter, month), in blocks of one frequency; a table of periods or a table of categories, forced or inferred | `ColSpec.key`, `ColSpec.kind`, `ColSpec.time_unit` |
| N5 | A header of several levels, each upper cell spanning a range of columns | head rows, `Cell.colspan` |
| N6 | Bold header levels; the alignment of the header | `CellStyle` of head cells |
| N7 | Row labels; nested rows (a parent row, its children indented) | row-head cells, `Row.level`, `CellStyle.indent` |
| N8 | Title rows that start a group of rows; empty rows between groups | `Body.head`, `Row.spacer` |
| N9 | Empty columns between groups of columns | `ColSpec.spacer` |
| N10 | Repeated row labels, and labels that are not drawn | `Cell.text` "" with `Row.key` kept |
| N11 | Background colours of cell ranges, the label column included | `CellStyle.background` per cell; helper `ranges` |
| N12 | Bold and italic cells; text colours of cells | `CellStyle` |
| N13 | The alignment of the body, and whether it differs between cells | `ColSpec.align`, `Cell.align` |
| N14 | Rich text in labels, header and titles: bold, italic, superscript, subscript, line breaks | `Cell.content` (inlines) |
| N15 | Numbered footnotes: marks in cell texts that refer to notes below the table; marks without a note stay text | `Table.notes`, `Cell.notes` |
| N16 | Figure texts: title, subtitle, a right title, sources, a footnote, a description; and house-specific texts | `Figure` texts (shared with charts); house texts through `meta` and filters |
| N17 | The language of the texts | `Figure.meta["lang"]` (Pandoc's metadata name) |
| N18 | The width of the table, from the figure size | `Figure.size`, `Table.bbox` |
| N19 | Styles from a pandas Styler (fills, weight, style, colour, alignment, formats) | resolved per cell by the library that draws; the node holds the result |
| N20 | A list of what could not be shown | the problems channel of `write` |

What stays in the in-house client, not in mplbridge: the service's colour names and palette snapping, its two table kinds and their file layout, its rules about what it can set by row or by column only, its date text forms, its limits. The client reads these from the node and reports what does not fit (N20).

## 2. The table node (question 1)

### Sources compared
- **Pandoc `Table`** [U]: `Table Attr Caption [ColSpec] TableHead [TableBody] TableFoot`. `ColSpec` = alignment and width (a fraction, or default). `TableBody` = attributes, the number of row-head columns, intermediate head rows, body rows. `Cell` = attributes, alignment, row span, column span, blocks. No styles beyond attributes, no values: a Pandoc cell holds text.
- **matplotlib `Axes.table`** [U]: a grid of `Cell` patches keyed by (row, col), each with text, face colour, edge colour, visible edges, padding; row labels in column -1, column labels in row 0. No spans, no values, no levels.
- **blume**: a fork of matplotlib's table with automatic font size and padding; the same grid.
- **plottable**: column definitions (title, group of one level, formatter, text properties, plot function per cell), rectangles in data coordinates, one group level above the column titles.
- **mpltablelayers**: a `TableSpec` with regions (header, title, empty, body; label columns), header levels with spans, row levels with indent in em, title and empty rows, empty columns, a Styler read per cell, span cells, shading, footnote marks, shapes (ellipses, brackets, arrows) and axes over cells (sparklines). It keeps the DataFrame (`Table.data`) and draws texts from it with formats.

### Options
- **A. A Pandoc-shaped node with values and resolved styles** (recommended). Pandoc's structure (caption, column specs, head, bodies with row-head columns and intermediate heads, foot, cells with spans), plus per cell the value, the format and a resolved style. The built level, as for charts: what is drawn, in data values.
  - Effort: about 250 lines in `ir.py` with docstrings; JSON and golden fixtures as for charts.
  - Impact: maps one to one to Pandoc, HTML and Excel; covers N1–N20. Clients that want ranges or levels (the chart service) aggregate with shared helpers.
- **B. A spec-level node**: the DataFrame, the header and row layouts, the style rules (by row, by column, by level), as mpltablelayers builds them.
  - Effort: similar, but each client resolves the rules.
  - Impact: closer to what the chart service takes, further from every other format; ties chartir to one drawing library's model. Against the chart design (built level, not spec level).
- **C. A flat grid**: drawn cells with spans and styles, no head, body or groups.
  - Effort: smallest.
  - Impact: loses groups, title rows and row heads (N7, N8); each client guesses them back.

### Recommendation: A

```python
@dataclass(frozen=True)
class Table:
    key: str | None  # the artist's gid, or a key the library gives; as on marks
    caption: tuple[Inline, ...]  # Pandoc's caption; often empty
    colspecs: tuple[ColSpec, ...]  # one per drawn column, row-head columns first
    head: tuple[Row, ...]  # header rows, from the top
    bodies: tuple[Body, ...]  # groups of rows
    foot: tuple[Row, ...] = ()
    notes: tuple[Note, ...] = ()  # footnotes below the table
    bbox: tuple[float, float, float, float] | None = None  # in figure fractions
    unread: tuple[str, ...] = ()


@dataclass(frozen=True)
class ColSpec:
    align: str | None = None  # "left", "center", "right"; None: AlignDefault
    width: float | None = None  # fraction of the table width
    key: Any = None  # the column's data key: a date, a number or a text
    kind: UnitKind | None = None  # "number", "date", "category", as for an axis
    time_unit: str | None = None  # "year", "quarter", "month", ...: as Axis.time_unit
    spacer: bool = False  # an empty column between groups


@dataclass(frozen=True)
class Body:
    row_head_columns: int  # number of label columns (Pandoc's RowHeadColumns)
    head: tuple[Row, ...] = ()  # intermediate head rows: the group's title row
    rows: tuple[Row, ...] = ()


@dataclass(frozen=True)
class Row:
    cells: tuple[Cell, ...]
    key: Any = None  # the row's data key, also when it repeats
    level: int = 0  # nesting level: 0 top, 1 a child, ...
    spacer: bool = False  # an empty row
    height: float | None = None  # in points, as drawn; None if not known


@dataclass(frozen=True)
class Cell:
    text: str  # as drawn, plain
    value: Any = None  # number, date or text; None if missing or not a value
    format: str | None = (
        None  # Python format string with the value as x, as Axis.format
    )
    content: tuple[Inline, ...] = ()  # rich text, if the text has any; else empty
    align: str | None = None  # if it differs from its column
    rowspan: int = 1
    colspan: int = 1
    style: CellStyle = CellStyle()
    notes: tuple[str, ...] = ()  # marks of the footnotes the cell refers to


@dataclass(frozen=True)
class CellStyle:
    background: str | None = None  # "#rrggbbaa"
    color: str | None = None  # of the text
    baseline: str | None = None  # vertical: "top", "middle", "bottom", as on Text
    bold: bool = False
    italic: bool = False
    fontsize: float | None = None  # in points
    fontfamily: str | None = None
    indent: float = 0.0  # in em
    edges: Edges | None = None  # lines on the four sides


@dataclass(frozen=True)
class Edges:  # each side: (width in points, "#rrggbbaa"), or None for no line
    top: tuple[float, str] | None = None
    bottom: tuple[float, str] | None = None
    left: tuple[float, str] | None = None
    right: tuple[float, str] | None = None


@dataclass(frozen=True)
class Inline:  # one run of text in one style
    text: str  # "\n" is a line break
    strong: bool = False  # Pandoc's names
    emph: bool = False
    script: str | None = None  # "superscript" or "subscript"


@dataclass(frozen=True)
class Note:
    mark: str
    content: tuple[Inline, ...]
```

Choices inside the recommendation:
- **Values next to texts.** `value` holds the data value with all its digits (N1), `text` the drawn text, `format` the format string when it is known ("{x:.1f}"; None for a callable). CSV and Excel write values; HTML, Pandoc and Markdown write texts. Values on a date column are `datetime` at the start of the period, as on a date axis.
- **Column keys typed as axis values.** `ColSpec.kind` and `time_unit` reuse the axis unit kinds, so a table of periods and a chart of periods read the same way (N4). Head cells keep their drawn texts ("2025" above "Q1"); the key is on the column.
- **Spans on the cell, not as ranges.** Pandoc and HTML use row and column spans; a spanned position has no cell. A helper `grid(table)` expands the spans to a full grid, for clients that need it (Excel merges, the chart service's header spans).
- **Styles resolved per cell.** No style rules in the node. Helpers `ranges(table, field)` (cells of equal value of a style field as blocks, section 4.1; both the in-house client and mpltablelayers already compute such rectangles) and `uniform(table, field, by="row" | "column" | "level")` give the aggregates that services which style by row or by level need (N6, N11, N12).
- **Groups as bodies.** A title row is the intermediate head of the body it starts (Pandoc's own pattern); an empty row is a `spacer` row, because some formats (the chart service, Excel) draw it and Pandoc drops nothing either.
- **Rich text as inlines.** `Inline` is a flat run, not Pandoc's nested inlines: the in-house client and mpltablelayers' Styler reader both produce runs. Pandoc's writer nests them. The same type can later hold chart texts (`Text` marks, titles).
- **Figure texts stay on the figure.** A title, subtitle, sources and a figure footnote are figure texts (N16), shared by charts and tables; they come in a later step (today `Figure.meta`), not with the table node. `caption` is there for formats that place a caption (Pandoc, HTML) and is empty by default.
- **Shapes and cell charts not in the first node.** Ellipses, brackets, arrows and links go to `unread`. Axes over cells (sparklines) are read as charts of their own for now; a `Cell.chart` comes later if a client needs it (ROADMAP question).
- **Layout.** `bbox` in figure fractions places the table in its figure (N18, and a table below a chart). `Figure` gets `tables: tuple[Table, ...]` next to `charts`; the drawing order of charts and tables follows from `bbox`.
- **Version.** Adding `Figure.tables` (default empty) is a minor change: chartir 0.3, the same version that adds `Chart.legends` and `Figure.legends` (owner, 2026-12-18). `from_dict` checks the major version only, so a 0.2 figure still reads.

### 2.1 Fit to the JSON form

- **Classes.** `Table`, `ColSpec`, `Body`, `Row`, `Cell`, `CellStyle`, `Edges`, `Inline` and `Note` join `ir.CLASSES`. None clashes with a chart class (`Text` stays the mark; the rich-text run is `Inline`), and no field is named "node".
- **Values.** `Cell.value`, `ColSpec.key` and `Row.key` are typed `Any` and hold JSON values only: `float`, `int`, `str`, `bool`, `None`, `datetime.datetime` (written as `{"date": ...}`), or a tuple of these (a MultiIndex key, written as a list and read back as a tuple). The reader converts: numpy scalars to Python numbers, `pandas.Timestamp` to `datetime`, a `pandas.Period` key to its text, with the `datetime` of its start in `ColSpec.start` and `time_unit` on its column, NaN and `pd.NA` to None. `json.dumps` refuses numpy scalars, so this happens in the reader, not in `to_dict`.
- **Missing values.** `Cell.value` is None, never NaN: `from_dict` turns null into NaN only in lists of numbers, and a cell is not one.
- **Defaults.** `Cell.style` defaults to `CellStyle()` (frozen, so one shared instance is safe); `to_dict` writes every field, so the JSON of a large table repeats default styles. If size matters, a later step can leave out default fields in `to_dict`; not now.
- **Key.** `Table.key` is a string or None, read from the gid as a mark's `key` is; problems of a table name it.
- **Golden fixtures.** In `tests/golden/`, written by hand: a plain table, a table with a two-level header and title rows, a styled table with rich text and footnotes.

### 2.4 As built

The node in `src/mplbridge/ir.py` differs from the sketch above:
- `Table.row_head_columns` holds the label-column count for the whole table; `Body` has no count of its own. A Pandoc writer copies it into every body.
- `align` is a field of `CellStyle`, resolved per cell like every other style; `Cell` has no `align`. `ColSpec.align` stays as the column's alignment (Pandoc's `ColSpec`). `align` is None for the default, not "default".
- A side of `Edges` is a `Border` node (width in points, colour), not a tuple.
- Every row has a cell for every column it does not share with a cell spanning down from above, label columns included; head rows and title rows hold empty label cells. The grid is a rectangle.
- A title row's label as given is its `Row.key`; `Body` has no key.
- `ColSpec.key` stays the column key as given (a date column may have a text key, e.g. ("2025", "Q1")), and `ColSpec.start` holds the start of the period the column shows. A client that writes the table as discrete writes the key; one that writes it by dates uses `start` and `time_unit`. Added at the port session's request.
- Level names (`Table.index_names`, `Table.column_names`) and `Row.header_level` of section 2.3 are not built: no client uses them yet.
- Classes in `ir.CLASSES`: `Inline`, `Note`, `Border`, `Edges`, `CellStyle`, `Cell`, `Row`, `Body`, `ColSpec`, `Table`. `Figure.tables` is part of chartir 0.3, the version that also brought legends.
- Golden fixture: `tests/golden/table-0.3.chartir.json`, written by hand.

### 2.5 Where the node departs from Pandoc

Decided by the owner: the node follows Pandoc's `Table` (pandoc-types 1.23) and departs only where a client needs data that Pandoc lacks. As built:

| Pandoc | Node | Why it departs |
|---|---|---|
| `Table Attr Caption [ColSpec] TableHead [TableBody] TableFoot` | `Table(colspecs, head, bodies, foot, caption, ...)` | same structure and names |
| `ColSpec = (Alignment, ColWidth)`, width a fraction or default | `ColSpec(align, width)`, width a fraction or None | same |
| `TableBody Attr RowHeadColumns [Row] [Row]` | `Body(rows, head)`: `head` is Pandoc's intermediate head | same, except the row-head count: see `row_head_columns` |
| `RowHeadColumns` per body | `Table.row_head_columns`, one for the table | the drawn grid has one label-column count; the Pandoc writer copies it into every body |
| `Cell Attr Alignment RowSpan ColSpan [Block]` | `Cell(content, rowspan, colspan, style, ...)`, alignment in `CellStyle.align` (None is `AlignDefault`) | alignment is a resolved style like the others, so that clients get all styles from one place |
| `Attr` (identifier, classes, key-value pairs) on table, head, body, foot, row and cell | none; `Table.key`, `Row.key` and `ColSpec.key` instead of identifiers, `Row.spacer` and `ColSpec.spacer` instead of classes | clients need typed data (keys, flags), not free text attributes |
| `TableHead Attr [Row]`, `TableFoot Attr [Row]` | `head` and `foot` as tuples of rows | no `Attr` (above) |
| `Caption (Maybe ShortCaption) [Block]` | `caption` as rich text (inlines) | a drawn table has one caption line; no short caption |
| cell content as `[Block]` of nested `Inline`s | `content` as a flat tuple of `Inline` runs (text, strong, emph, superscript or subscript; a run "\n" is a line break) | the drawn texts have these styles only; a flat run is what chart clients write. `Inline` is a run, not Pandoc's `Inline` type |
| `Note` inline inside the text | `Cell.notes` (marks) and `Table.notes` (mark, text) | footnotes of a table are listed below it, and clients set them by mark |
| none | `Cell.text`, `Cell.value`, `Cell.format` | clients that keep numbers (Excel, chart services, CSV) need the value and its format next to the drawn text |
| none | `CellStyle` (background, colour, bold, italic, font, alignment, baseline, indent, edges) | resolved styles per cell; Pandoc keeps no styles |
| none | `Row.level`, `Row.spacer`, `Row.height`; `ColSpec.key`, `ColSpec.start`, `ColSpec.kind`, `ColSpec.time_unit`, `ColSpec.spacer` | row nesting, empty rows and columns, and the meaning of the columns (dates) for clients that group or format by them |
| none | `Table.bbox`, `Table.unread` | as on charts: where the table was drawn, and what the reader could not read |
| cells may leave holes | the grid is a rectangle, with label cells in head and title rows | block selections (section 4.1) need every position to have a cell |

### 2.2 Open: styling intent as verb records

Input of 2026-12-18 from the mpltablelayers coordinator; open for the owner (ROADMAP question), not decided here.

mpltablelayers now has a selection engine that it treats as load-bearing. The engine turns pandas-style keys into a `Selection` of drawn cell positions (`t.loc[rows, cols]`, `t.header[levels, cols]`, `t.cells[i, j]`, conditions with `pd.col`, `Selection.where`). Verbs act on positions only: `set(**props)`; layers such as shade, outline, rule, span, heat, data bars, icons and footnotes; links to charts. The Styler is only an input adapter that calls the public verbs. mpltablelayers proposes that a table description keep its styling as records of (selection, verb, properties), and that one key language serve every table client.

- **A. Resolved styles only** (the design as it stands, M3): the node holds the resulting style of each cell. Clients never run a key language. Intent (which call set what) is lost, and layers stay out of scope (`unread`).
  - Effort: none beyond section 2.
  - Impact: every client reads one style per cell; a writer back to mpltablelayers (M12) sets cell by cell.
- **B. Resolved styles plus optional verb records**: as A, and the `Table` node gets an extra, optional list, e.g. `operations: tuple[Operation, ...]`. Each record holds resolved cell positions (never keys), the verb name and its properties. The resolved styles stay the contract; a client may ignore the list.
  - Effort: small in chartir (one class, one field, JSON as for the other nodes); mpltablelayers records each verb call with its positions.
  - Impact: keeps the intent; a writer back to mpltablelayers (M12) can replay the verbs; layers (shade, rule, data bars, icons, chart links) get a path into chartir without a node per layer. Verb names and properties are mpltablelayers' vocabulary, so the list is library-specific, as a `Group` kind such as "mylib.waterfall" is.
- **C. Verb records with keys as the styling form**: the node holds (keys, verb, properties); clients resolve the keys.
  - Effort: large: every client needs the key language.
  - Impact: against the built level of chartir (section 2, option B there); ties chartir to one library's selection model.

The mplbridge coordinator's view: chartir stays at the built level, so clients never re-run a key language, and the resolved per-cell style (M3) stays the contract; B is acceptable as an extra. This design gives no recommendation; the owner decides.

### 2.3 Kept in mind: a selection engine on the node

Owner, 2026-12-18, on a pandas-style key engine on the `Table` node (a user edits with `table.loc[...].set(...)` before writing; Excel and HTML clients ask for ranges, not single cells; the file still stores resolved per-cell styles): "not now. but lets keep it in mind i.e. it should work as ideally as possible." So the node must keep what such an engine needs. Check of the node in section 2 against that list:

| Needed | In the node | Gap |
|---|---|---|
| Row keys as given | `Row.key` (a tuple for a MultiIndex; kept when keys repeat) | none |
| Column keys as given | `ColSpec.key` (a tuple for column levels) | none |
| Names of the index levels and of the header levels (pandas `index.names`, `columns.names`) | not held | add `Table.index_names` and `Table.column_names`, tuples of str or None |
| Which header level a head row draws | not held; an expanded header (a year above quarters) may have more rows than the columns have levels | add `Row.header_level` (int or None) on head rows, None for a head row that no column level gives |
| Values of head cells | `Cell.value` exists; section 2 does not say what a head cell holds | state it: a head cell's value is its level's label as given (a date for a period), its text as drawn |
| Each cell's position in head, body and row-head columns | by structure: `head[i]`, `bodies[b].rows[r]`, the first `Body.row_head_columns` cells are row heads | a spanned position has no cell; the engine needs `grid(table)` (section 2) to map drawn positions to cells, and data positions skip spacers and title rows. Derivable, no field needed |
| Group and title rows addressable | a title row is `Body.head`; a body has no key | add `Body.key`: the outer label as given that starts the group (None if the group has none) |
| Data values next to the texts | `Cell.value`, `Cell.text`, `Cell.format` | none |
| Spacer columns as data (block contract, section 4.1) | `ColSpec.spacer` | none |
| Empty rows as data, also an empty last row (kept for a chart row) | `Row.spacer`; nothing forbids a spacer row at the end of the last body | state it: an empty last row is a spacer row at the end of the last body, not dropped |
| Title rows as data, not derived from the index | `Body.head`: a title row starts a new body | none; a title row at any drawn position splits the body there |
| The label-column count as data, one for the whole table (in "titles" mode it differs from the number of index levels) | `Body.row_head_columns`, per body; Pandoc allows it to differ between bodies | add `Table.row_head_columns` (or a rule: every body has the same count); head rows and title rows carry cells for the label columns too, so the grid stays rectangular |
| Each drawn track's region and position, for `table_spec()` (section 4.1) | head rows: their order gives the header position (0 at the top); body rows and columns: data positions follow by counting rows and columns that are neither spacer, title nor label; title and spacer tracks: the data position they stand before follows the same way | none for positions. `Row.header_level` above is needed only to map a head row to a column level's name, not for the track |
| The label of each title row as given (`title_labels`) | a title row's text is in its cells; `Row.key` exists on every row | state it: a title row's `Row.key` holds its label as given. This replaces the proposed `Body.key`, and it also covers two title rows above one group |
| Foot rows on the engine's grid | `Table.foot` exists (Pandoc); the engine's tracks have no foot region | the grids agree only for tables without foot rows. Options: the engine adds a region "foot" (mpltablelayers' choice), or `table_spec()` refuses a table with foot rows and `ranges` still covers them. Proposed: refuse for now, since no reader fills `foot` yet |

The gaps are small fields with defaults or rules, so adding them now costs little and keeps the JSON stable when the engine comes. They are proposals for the owner's review of section 2, not yet part of the sketch.

## 3. How a table reaches the reader (question 2)

Today `read_axes` reads lines, patches, collections, texts and containers; `ax.tables` is never looked at, so a table vanishes without an `unread` note.

### Options
- **A. Protocol only.** A library gives its table a `Container` or an artist with `__crawl__` that returns an `ir.Table`. A plain matplotlib table stays unread (with a note).
  - Effort: small in mplbridge (about 40 lines: route the return type, put the table on the figure).
  - Impact: mpltablelayers gives full detail (values, spans, levels, styles). Plain `ax.table`, blume and plottable without mpltablelayers give nothing.
- **B. Built-in reader of matplotlib's `Table` only.** mplbridge reads `ax.tables`: the cell grid (`get_celld`), texts, face and edge colours, visible edges, text properties, alignment; row labels from column -1, column labels from row 0.
  - Effort: about 150 lines and tests.
  - Impact: works for every matplotlib and blume table. Values are unknown (only texts; numbers could be parsed, but a parsed value is a guess), spans and levels are not visible, layer artists would be read again as chart marks.
- **C. Both** (recommended): the protocol first, the built-in reader as a fallback for a `Table` that no `__crawl__` claims.

### Recommendation: C, in this order
1. **Protocol.** Reuse `__crawl__`, as one protocol for charts and tables: the reader routes by the type it gets back. An `ir.Table` goes to `Figure.tables`, a mark to the chart. A library that draws a table with extra artists (shades, span texts, footnote marks) wraps them all in one `Container` with `__crawl__`, so the reader does not read them again as marks: the same rule that already holds for containers. The arguments `x, y` are the Axes' axes, unused by a table. (ROADMAP question: one `__crawl__` or a separate `__crawl_table__`.)
2. **Axes roles.** An Axes whose only content is claimed tables (axis off, no marks) gives no `Chart`; an Axes with marks and a table (`ax.table(loc="bottom")` under a plot) gives both, and the table's `bbox` says where it sits.
3. **Filters.** A house library adds its texts to a table as it does to a chart. As built: through a separate argument, `read_figure(fig, filters, table_filters)`, each `filter(ax, table) -> table`. Reason: filters written for charts (such as one that changes an axis) would fail on a table if they got both. `read_axes` returns a chart only, so it notes each table it found in `unread` ("read by read_figure").
4. **Fallback reader** for a plain matplotlib or blume `Table`: one body, the texts, `value` None (the problem "values not known" once per table), row labels as row-head column, column labels as head row, styles from the cell patches and texts. Until it is built, a `Table` gives an `unread` note (already in "Reader gaps from the shim run").
5. **plottable** without mpltablelayers: plottable draws rectangles and texts in data coordinates, not a `Table` artist. Out of scope; through mpltablelayers' `Table.wrap` it gets the protocol.

## 4. Table clients (question 3)

Charts are written mark by mark into a matplotlib-shaped protocol (`Target`). A table is one structure; writers in Pandoc, HTML and Excel walk the whole of it.

### Options
- **A. A call per element**, as for charts: `table()`, `add_row()`, `set_cell()`, `merge()`, `set_style()`.
  - Effort: large; the protocol grows with every style field.
  - Impact: matches `Target`, but every client rebuilds the structure from calls.
- **B. The whole node** (recommended): a protocol `TableTarget` with one method, `table(table: ir.Table)`, named after `Axes.table`. The client walks the node with the shared helpers (`grid`, `ranges`, `uniform`) and reports what it cannot show through `problems`.
  - Effort: small in mplbridge (protocol, helpers, dispatch: about 120 lines).
  - Impact: each client is one function over a typed node, as a Pandoc writer is.
- **C. B for local writers, plus a builder base class for clients of services**: `TableClient(TableTarget)` with the parts of `ChartClient` that are not about charts: raw config kept under the built parts (`to_config`, `to_data`, `from_config`, `update_config`), `check()`, `copy()`, `show()`; REST verbs from `RestChartClient`. Its edit methods take cell blocks (section 4.1), for example `style(blocks, **props)` and `merge(block)`, never keys.
  - Effort: medium: the REST verbs and the config bookkeeping move to a shared base (`RestClient`) that both `RestChartClient` and a `RestTableClient` use.
  - Impact: the in-house service client keeps the same shape for charts and tables.

### Recommendation: B now, C when the in-house table client moves
- `write_figure(figure, target) -> list[str]` (new; main has `write` per chart only) writes each chart with `write` and each table with `target.table(node)`, and returns all problems, as `write` does. A target without `table` gives the problem "cannot show tables", as a missing mark method does; `strict=True` raises. Problems of a table carry its key.
- A figure target that takes both (an HTML page, a Pandoc document, the chart service) implements `Target` and `TableTarget`; a table-only writer implements `TableTarget` alone.
- Writers that return a value (`to_html(table) -> str`, `to_pandoc(table) -> dict`) are functions over the node, with a thin `TableTarget` around them for `write_figure`. Naming: Python's `to_`.
- `TableClient.from_table(table)` writes and keeps the problems as `client.problems`, as `ChartClient.from_chart` does.
- `TableClient` and the shared REST base wait for the in-house client (ROADMAP question).

### 4.1 Cell blocks: the contract with the selection engine

Owner, 2026-12-18 (log: "Table clients take cell blocks; the selection engine mixes in on top"): mplbridge defines the table client interface on plain cell blocks and does not depend on the selection engine. The engine is a package of its own, without matplotlib (being split out of mpltablelayers); its selectors give cells, and the cells become blocks. Format agreed with the mpltablelayers coordinator, checked against its engine (2026-12-18):

1. **Block.** A tuple `(row_start, row_stop, col_start, col_stop)`: 0-based, half-open, as Python slices.
2. **Grid.** Positions are on the drawn grid of the whole table, `grid(table)`, with spans expanded. Rows: the head rows from the top, then for each body its head rows (title rows) and its rows (spacer rows included), then the foot rows. Columns: the column specs in order (label columns first, spacer columns in place). The part of a block (head, body, foot, label columns) follows from the grid; it is not in the block.
3. **Selection.** A tuple of exact, disjoint rectangles in row-major order. Each selected cell is in exactly one rectangle, and no unselected cell is in any. The fewest rectangles is not required. On the engine side this is a new method `Cells.rects()` (not built yet; on mpltablelayers' roadmap). Its `Cells.blocks()` stays a drawing choice of the engine and may skip title and empty rows, so it is not the contract.
4. **Same grid on both sides.** The engine's drawn grid has, as rows, one header row per column level, then the body rows with title rows and empty rows inserted, an empty last row kept for a chart row included; as columns, the label columns, then the body columns with empty spacer columns inserted. In "titles" mode a first-level index label moves to a title row of its own, so the number of label columns differs from the number of index levels. The two grids agree only if the node records spacer columns, empty rows, title rows and the label-column count as data, not derived from the index. Section 2.3 lists what the node still lacks for this.
5. **Mixin.** The selectors (`loc`, `header`, `cells`, conditions) come as a mixin from the engine package. It reads only `host.table_spec()` and `host.table_data()`; the engine's indexer takes `(spec, select, data=None, wrap=None)`. A client class mixes it in on top of `TableClient`, e.g. `class MyClient(EngineMixin, TableClient)`, and its selections end as `style(selection.rects(), ...)`. mplbridge does not import the engine; a client that already has positions calls the block methods directly.

**What `host.table_spec()` returns** (agreed with the mpltablelayers coordinator, 2026-12-18, pending the owner's review like the block format): any object of the shape below. The engine defines it as a structural `Protocol` in its own package; mplbridge never imports it.

```
GridLike:
  index: pd.Index                    # data row keys; levels and names (MultiIndex allowed)
  columns: pd.Index                  # data column keys; levels and names
  drawn_rows: Sequence[TrackLike]    # one per drawn row, top to bottom
  drawn_cols: Sequence[TrackLike]    # one per drawn column, left to right
  title_labels: Sequence[Hashable]   # the label of each title row, in drawn order
TrackLike:
  region: str  # rows: "header" | "title" | "empty" | "body"; columns: "label" | "empty" | "body"
  pos: int     # body: data position; header and label: level (0 at the top or left);
               # title and empty: the data position it stands before (len: after the last)
```

The engine derives the shape, the region, the data key and the level of each position from this. Level names come from `index.names` and `columns.names`. `table_data()` gives the DataFrame, a separate argument the engine needs only for function keys, `pd.col` keys and `where`.

From the node, `TableClient.table_spec()` builds it as follows; pandas is imported inside `table_spec()` and `table_data()` only, so mplbridge gets no pandas dependency:
- `drawn_rows` from the rows of `grid(table)`: head rows are "header" with their order as `pos`; title rows (`Body.head`) "title"; spacer rows "empty"; other body rows "body" with their data position. `pos` of a title or empty track is the data position of the next body row (the number of body rows after the last).
- `drawn_cols` from `colspecs`: the first `row_head_columns` are "label" with their order as `pos`; spacer columns "empty" with the data position of the next body column; the others "body".
- `index` from the `Row.key` of the body rows (a MultiIndex if the keys are tuples), with `Table.index_names`; `columns` from the `ColSpec.key` of the body columns, with `Table.column_names`.
- `title_labels` from the `Row.key` of the title rows.
- `table_data()`: the `Cell.value` of the body cells in the body columns, with that index and those columns.

Section 2.3 lists what the node lacks for this (level names, one label-column count, title labels on `Row.key`, foot rows).

On the mplbridge side:
- `ranges(table, field)` returns blocks in this format.
- `TableClient` provides `table_spec()` and `table_data()` from the node (the grid and the values), so the mixin works on a client of a node read from any figure.
- `style(blocks, **props)` sets resolved style fields on every cell in the blocks; `merge(block)` makes one cell span a block. Both change the node the client holds, so the file still stores resolved per-cell styles.

### 4.2 Style scopes: services that style whole rows or columns only

Owner, 2026-12-18: table services may accept some styles only for whole rows or whole columns, and the design must handle that. A service supports each style property at some scopes only: whole rows, whole columns (sometimes with their header cells), header levels, single cells or rectangles. The scopes differ by property and can differ by the kind of table the service builds. Patterns seen:
- background only on whole rows or whole columns, or on any rectangle, by table kind;
- bold and italic only by row;
- the number of decimals only by row or by column, never per cell;
- text colour only on body cells, not on labels or the header;
- alignment only for all values alike, plus the header.

Such a client today finds the whole-row and whole-column parts itself and leaves the rest out with a problem. It never widens a selection silently. The design keeps that rule.

**1. Dispatch by scope**, as `write` does for marks. `TableClient.style(blocks, **props)` splits the blocks by scope and calls, once per property:
- `style_rows(rows, labels, **props)` for blocks that cover whole body rows; `rows` are data positions, `labels` is True if the block also covers the row's label cells;
- `style_columns(columns, header, **props)` for blocks that cover whole body columns; `columns` are data positions, `header` is True if the block also covers the column's head cells;
- `style_levels(levels, **props)` for blocks that cover whole head rows; `levels` are header positions (0 at the top);
- `style_cells(blocks, **props)` for the rest, as blocks on the grid.

Each method raises `Unsupported` by default. A client overrides what its service can do and raises `Unsupported` for a property it cannot apply at that scope, or on those cells (e.g. text colour on label cells). One call per property, so a property the service refuses does not block the others.

**2. "Whole" is judged without the tracks that hold no data.** A block covers whole rows if it spans every body column; label and spacer columns do not count. A block covers whole columns if it spans every body row; title and spacer rows do not count. The exact rectangles of the block contract are split by title and spacer rows, so they are merged across those tracks before the test. A shared helper does this: `scopes(table, blocks) -> (rows, columns, levels, cells)`, each part with the flags above.

**3. Order of preference, with fallback, never wider.** A block that fits several scopes (a whole row is also a rectangle) is offered to the coarsest scope first: rows, then columns, then cells; head rows: levels, then cells. If that method raises `Unsupported`, the same cells go to the next scope that covers exactly them. A block that covers every body cell is offered as rows first; a client whose service sets a property for all values alike checks that `rows` holds every row. What no scope takes becomes a problem with the block and the property; `strict=True` raises. No method receives a cell that the block does not hold.

**4. Writing a node uses the same dispatch.** `TableClient.table(node)` turns each style field of the node into blocks of equal value (`ranges(table, field)`) and calls `style` with them. So a node from any reader and an edit through `style` reach the service the same way.

**5. Values that must be uniform by row or by column** (decimals, bold): `uniform(table, field, by="row" | "column")` says where a field is uniform. A client may choose an aggregation instead (e.g. the most decimals in the row) and reports it as a problem, so the change is visible.

Checks (added to section 5):
- a block that covers a whole body row reaches `style_rows`;
- a block that covers a whole body column, split by a title row into two rectangles, still reaches `style_columns`;
- a partial block on a client without `style_cells` gives a problem that names the block and the property;
- a client that raises `Unsupported` in `style_rows` for a whole-row block gets the same cells through `style_cells`, never more.

### 4.3 As built

- `mplbridge.table`: `Track` and `Grid` (`grid(table)`: tracks with the regions and positions of `GridLike`, the cell and its origin at each position; it refuses a row that does not fill the grid and a span that leaves its part), `Block`, `rects(positions)`, `ranges(table, field)`, `uniform(table, field, by)`, `Scope` and `scopes(table, blocks)`. The style fields are those of `CellStyle` plus `format`.
- `mplbridge.client`: `TableTarget.table(table)`; `TableClient` with `set_data(table)` (values, texts and structure), `merge(block)`, `style(blocks, **props)` and the four scope methods. `TableClient.table(node)` and `TableClient.write(node)` call `set_data`, then `merge` for each spanning cell, then `style` with the blocks of `ranges` for each style field that is not at its default.
- Fallback as built: a refused row, column or level scope goes to `style_cells` with exactly its cells; there is no step from rows to columns.
- `mplbridge.write`: `write_table(table, target)` and `write_figure(figure, target)`, both returning the problems; problems of a table start with "table <key>: ".
- Not built yet: `TableClient.table_spec()` and `table_data()` for the selection engine's mixin, the config bookkeeping and REST verbs of option C.
- What no scope takes goes to `TableClient.problem(blocks, name, value, error)`. By default it returns the problem text; a client overrides it to word the problem or to count what it leaves out, and returns None to add no problem.
- `style_cells` may set a property on some blocks only: it raises `Unsupported(..., blocks=left_out)`, and only those blocks go to `problem`. An empty `blocks` means it took all.
- `format` is dispatched like a style field, with the same scopes and fallback. A field at its default (no background, not bold, `align` None, no format) gives no blocks, so a plain table gives no style calls.
- Rules of `scopes`, after review: a merged cell is styled whole or not at all. Positions of a merged cell that the selection holds only in part form the scope "partial"; no style method gets them, and each property on them is a problem ("part of a merged cell"), through `problem`. So `labels` (rows) and `header` (columns) are True only if the spanning label or head cells lie wholly inside the selection, and no part of a merged cell reaches `style_cells`. Selected title cells of a covered column go on to cells. Positions on spacer rows and columns are dropped without a problem: a spacer holds nothing to style. Every other selected position is in exactly one scope; a property test over random selections checks this, and that every selected position reaches a style method or a problem.
- `Scope` has `labels` (rows) and `header` (columns) as two fields; `Scope.kind` and `Track.region` are `Literal` types. `write_table` keeps the problems in a `TableClient`'s `problems`, as `TableClient.table` does.
- The reader makes a table's values and keys JSON values (section 2.1): numpy scalars, NaN, NaT, `pandas.NA`, `Timestamp`, `datetime64` and `Period` keys.
- Known limit, for the default: styles are resolved per cell, so a whole column of one colour that a whole row of another colour crosses comes as two blocks of that column, not as one column. A client that sets colours by whole rows or columns only loses that column to `style_cells`. Section 4.4 lifts this for clients that declare painter's order.

### 4.4 Painter's order

Owner's decision, 2026-12-18. A client may declare `layered = True` (a class attribute of `TableClient`): a later style overwrites an earlier one on the same cell. For such a client, `write` splits each style field with `mplbridge.table.layers(table, ranges(table, field))` instead of one `scopes` call per value:
- Each value's selection is split as `scopes` does, except that a data column counts as whole if each of its data cells is in the selection or in a whole data row of any value. Those rows are painted later, so the column can go whole.
- Order: the columns of all values, then the rows, then the head rows, then single cells, so the finer scope paints last.
- A column's blocks hold the crossed cells; every other scope holds cells of its own value only. Two values never claim the same column: a cell outside every row scope belongs to one value only.
- A refused column falls back to `style_cells` with the cells of its own value only, not the crossed cells.
- Known limit: if a crossing row is refused and `style_cells` refuses its cells too, those cells keep the column's value; the problem names them.

The default stays `layered = False`: no call covers a cell outside its value's selection. Tests: the crossing case both ways, a refused layered column, and a property test over random backgrounds on three tables that paints the calls in order and finds every styled cell with its own value, in both modes.


## 5. Export formats (question 4)

| Format | Where | Dependencies | What it keeps | Effort |
|---|---|---|---|---|
| HTML | mplbridge (`mplbridge.clients.html`) | none (stdlib) | all: spans, inline CSS for styles, inlines as `<strong>`, `<em>`, `<sup>`, `<sub>`, `<br>` | small |
| Pandoc JSON | mplbridge (`mplbridge.clients.pandoc`) | none; `pandoc` on PATH only for a conversion helper | structure, spans, alignment, widths, inlines, notes; styles go to attributes (classes), most formats drop them | medium |
| Markdown | through Pandoc JSON (`pandoc -f json -t gfm`) | pandoc | what the Markdown flavour keeps (no spans in pipe tables) | none |
| Word, LaTeX, ODT, more | through Pandoc JSON | pandoc | as Pandoc's writers | none |
| CSV | mplbridge (`mplbridge.clients.csv`) | none (stdlib) | values (or texts, by option); header levels as rows or joined labels; spans repeated | small |
| Excel | optional extra `mplbridge[excel]` (openpyxl) in mplbridge, or a Python successor of excel_export_utils | openpyxl | values with number formats (from `Cell.format`), merges, fills, fonts, indent, outline levels | medium |
| matplotlib (round trip) | mplbridge, as the chart round trip | matplotlib | texts and cell styles; no spans (matplotlib's table has none) | small |
| mpltablelayers (round trip with spans) | mpltablelayers, mplbridge optional | mpltablelayers | all it draws | medium, in mpltablelayers |
| Plotly `go.Table` | mplbridge, next to `PlotlyChart` | plotly | texts, fills, fonts, alignment; no spans | small |
| Chart service | the in-house library | its own | what the service shows; reports the rest | moved from its current export |

As built: `mplbridge.clients.html_table` (`to_html`, `HtmlWriter`, `css`), `mplbridge.clients.csv_table` (`to_csv`, `CsvWriter`) and `mplbridge.clients.pandoc_table` (`to_pandoc`, `to_pandoc_document`, `PandocWriter`; pandoc-types 1.23). CSV: a head cell that spans columns repeats its text in each, so each column carries its whole header; elsewhere a spanning cell writes its text once. Pandoc: bold and italic cells become `Strong` and `Emph`, the other styles go to the cell's `style` attribute, a note to a paragraph after the table. HTML refuses a colour that is not "#rrggbbaa" and quotes a font name with the characters that could end the declaration removed. Pandoc writes a newline in a cell text as `LineBreak`. CSV quotes as the `csv` module does; it does not guard texts that a spreadsheet reads as formulas (e.g. "=1+2"): the CSV holds the data as drawn, and a guard would change it. The Pandoc JSON is checked against a hand-written AST only; it has not been run through `pandoc` (ROADMAP).

Writers that report problems (2026-12-18, owner's task): each is a `TableClient` on the base `CellWriter` (`mplbridge.clients._cells`). `set_data` keeps the grid, `merge` keeps a span if the format has spans, `style_cells` keeps each property the format shows per position; the rest reaches `problem` through the usual dispatch. A writer may refuse a property on some blocks (`CellWriter.refuse`) and note what it changes in the structure (`check_structure`, `note`). Each has a function `to_<format>(table, strict=False)` and keeps one table, the last written.
- Excel (`excel_table`, `mplbridge[excel]`): data cells keep their values, with an Excel number format from `Cell.format` (`number_format`: fixed, grouped, percent, integer, text around, strftime dates; others are problems); merged cells, fills, fonts, alignment (a cell without its own takes its column's), indents rounded to whole levels, borders by width (thin, medium, thick), notes as cell comments. Excel has no alpha, so a transparent colour is a problem.
- LaTeX (`latex_table`), booktabs: head rows end with `\midrule`, foot rows start after one; spans as `\multicolumn` and `\multirow`; a cell alignment other than its column's as `\multicolumn{1}`; colours through colortbl (`\usepackage[table]{xcolor}`); bottom borders as `\cmidrule` with their width, black only; line breaks as a nested tabular. The first output line is a comment with the packages used. Not compiled where it was built (no TeX).
- Typst (`typst_table`): shows every style field; colours keep their alpha. Markup characters are escaped with a backslash, and a text that starts with "." or "(" too, so it cannot continue a call before it. Not compiled where it was built (no Typst).
- great_tables (`gt_table`, `mplbridge[gt]`): the first label column is the stub; a title row starts a row group named by its first cell's text (groups with the same text merge, as in great_tables); the last head row gives the column labels, each head row above it a spanner level. Texts go in as HTML through an identity `fmt`, so rich text and note marks stay. Styles map to `loc.body`, `loc.stub`, `loc.column_labels`, `loc.stubhead`, `loc.spanner_labels` and `loc.row_groups`; a cell with no such place is refused. Checked against `as_raw_html()` fragments.
- Markdown (`markdown_table`): one head row, so head rows are joined per column (a problem); no spans; bold and italic; alignment of whole columns only; notes as GFM footnotes.

Recommendations:
- **In mplbridge, no dependencies**: HTML, Pandoc JSON, CSV. Pandoc JSON is the lever: one writer gives Word, LaTeX, Markdown and more, and Pandoc's table model is the node's model.
- **In mplbridge, optional**: Plotly (the extra exists), Excel behind `mplbridge[excel]`, imported inside the client. Excel is where values and number formats pay off; `Cell.format` → an Excel number format needs a small translator ("{x:,.1f}" → "#,##0.0"), as the Plotly client already translates axis formats.
- **Elsewhere**: the chart service client (in-house), the mpltablelayers target (mpltablelayers). excel_export_utils is R and its future is open; a Python port would rather depend on mplbridge than the other way round (ROADMAP question).
- **Not now**: a pandas Styler writer; Ideas. (great_tables: built on the owner's request, 2026-12-18, see above.)

Checks, as for charts:
- Golden JSON fixtures of the node; each writer: expected output for the same tables (HTML text, Pandoc JSON, CSV text, Excel cells read back with openpyxl).
- Round trip: an mpltablelayers table → read → write to mpltablelayers → read gives the same node; a plain matplotlib table → read → write → same pixels.
- Style scopes (section 4.2): a whole-row block reaches `style_rows`; a whole-column block split by a title row still reaches `style_columns`; a partial block on a client without `style_cells` gives a problem; a refused coarse scope falls back to `style_cells` with the same cells.
- The in-house table export tests pass on mplbridge (run there, by the owner).

## 6. What mpltablelayers should expose (question 5)

Proposals for mpltablelayers' own roadmap; nothing is changed there now. The aim: its `__crawl__` builds the node from its own records, never from reading its artists back.

Scope set by the owner in mpltablelayers (its ROADMAP item "Table outputs design", after its release 0.2): an export covers structure and cell styling (multi-level headers with spans, title rows, row indents, notes, footnotes, and the cell and text properties set with `Selection.set`: fill, edges, font, alignment, heights). Layers (brackets, connection lines, charts in cells, data bars, icons) may be rudimentary or left out. Its internal description (`TableSpec`, `HeaderLayout`, `RowLayout`, what `set` records, and from 0.2 one size record per table in points and em) is what the export reads. The in-house exporter comes first; HTML, Excel and dashboard tables are candidates. The list below fits that scope: M1–M10 and M13 are in it, M11 is out of it, M12 is optional.

| # | Proposal | Why |
|---|---|---|
| M1 | A `Container` per table that holds the table artist and every layer artist it adds (shades, span texts, footnote marks, shapes, cell axes), with `__crawl__` returning an `ir.Table`; mplbridge imported inside `__crawl__` only, as an optional dependency | the reader then reads the table once and its layers not as chart marks, even the layers the export leaves out; no hard dependency |
| M2 | Keep the drawn text and, where known, the format string of each body cell (from `formats` and from a Styler's format), next to `Table.data` | N1, N2: values and decimals as drawn; a callable format gives text only |
| M3 | Keep the resolved style of each drawn cell (fill, edges, text colour, font size and family, weight, style, alignment, indent) as data, updated by `Selection.set`, the Styler and the presets; one record that the presets and the Styler write into, not a second path next to the artists | the node holds resolved styles; reading them from `Cell` patches misses span texts and shades |
| M4 | Record spans as data: the header spans (`HeaderLayout`) and every span cell (`SpanCell`) with its drawn rectangle | N5; span cells are artists today |
| M5 | Keep the regions (`TableSpec` tracks) public or documented as stable: header → head, title → intermediate head, empty → spacer, label → row-head column, body → body | the map to Pandoc's parts is then one loop |
| M6 | Expose the row level of each body row (from `RowLayout`) and the indent unit (em) | N7 |
| M7 | Keep the column keys as given (Periods, Timestamps) apart from the expanded header texts (already so: `data.columns` vs `HeaderLayout.texts`) | N4 |
| M8 | Keep footnotes as data: mark, text and the cells that refer to it | N15 |
| M9 | Keep the markup runs of each text (bold, italic, scripts, breaks) that the Styler reader parses | N14 |
| M10 | Give the table artist a gid, or take one (`table(..., gid=)`) | `Table.key`, problems keyed by table |
| M11 | Out of scope for now: mark axes over cells (sparklines) with the cell they belong to, and shapes with their selection; until then `__crawl__` names each left-out layer in `unread` | later `Cell.chart`; today they are reported, not lost |
| M12 | Optional: a target `to_mpltablelayers(table: ir.Table, ax) -> Table` (a `TableTarget`), in mpltablelayers | round trip with spans; drawing chartir tables |
| M13 | The size record of 0.2: per drawn row its height and per drawn column its width in points, the font size in points, the indent unit in em, the table's box in figure fractions; taken at the last draw | `Row.height`, `ColSpec.width`, `CellStyle.fontsize`, `Table.bbox` (N18) |

## 7. Order of work

1. Owner answers the ROADMAP questions.
2. The node in `ir.py`, its classes in `ir.CLASSES`, `Figure.tables` (chartir 0.3), golden JSON fixtures.
3. Reader: routing of `__crawl__` results, Axes roles, filters on tables; a test library with a `Container` (as `tests/boxlib.py` does for boxes).
4. `TableTarget`, `write_figure` dispatch, helpers `grid`, `ranges`, `uniform`.
5. Writers: HTML, CSV, Pandoc JSON; then Plotly and Excel.
6. Fallback reader for matplotlib's `Table`; matplotlib round trip.
7. mpltablelayers: M1–M10 and M12 in its own session; the in-house table client on the node (owner).
