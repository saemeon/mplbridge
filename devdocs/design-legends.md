# Design: legends and colour classes in chartir

Status: built in chartir 0.3, 2026-12-18. The owner approved it with the recommended answers to section 4. Departures from the proposal: `Legend` has `x`, `y` (top-left corner at the last draw) and `frame`; a corner `orient` is kept only when the legend stands at the default pad from two sides.

## 1. Problem

chartir 0.2 keeps a legend as `Chart.legend: bool` and `Chart.legend_order: tuple[str]`. A client draws the legend from the labels of the marks. This loses:

- legend entries that no mark carries. Seaborn labels only its legend handles (empty lines, zero-size rectangles) and leaves its series unlabelled. The reader leaves the handles out, so the names are lost.
- colour classes inside one mark. A seaborn scatter with `hue` is one collection with one colour per point; which colour means which class lives only in the legend.
- points coloured by value with a colourbar (`scatter(c=values)` plus `colorbar`).
- the legend title, its place, its number of columns.
- legends on twin axes, and figure legends (today a note in `Figure.unread`).

What seaborn leaves on the Axes (checked with seaborn on matplotlib 3.11):

| plot | series | legend handles |
|---|---|---|
| `scatterplot(hue=g)` | one PathCollection, colour per point, no value array | one empty Line2D per class, labelled with the class |
| `lineplot(hue=g)` | one unlabelled Line2D (and band) per class | one empty Line2D per class |
| `barplot(hue=g)` | unlabelled bars | one zero-size Rectangle per class |
| `scatterplot(hue=v)`, numbers | as for classes, one entry per binned value | one empty Line2D per value |

The handles and the series share their colours.

## 2. Proposal

### 2.1 The `Legend` node

```python
@dataclass(frozen=True)
class LegendEntry:
    label: str
    symbol: Literal["line", "bar", "area", "point", "rule", "rect"]
    color: str  # "#rrggbbaa"
    dash: Dash | None = None  # for "line" and "rule"
    shape: str | None = None  # for "point", and for a line with markers
    group: str | None = None  # title of the entry's group; None if ungrouped


@dataclass(frozen=True)
class Legend:
    entries: tuple[LegendEntry, ...] = ()
    title: str | None = None
    orient: str = "top-right"  # Vega-Lite's legend orient names
    columns: int = 1
    scale: Scale | None = None  # a colourbar: the colours of values
```

- `Chart.legend` and `Chart.legend_order` go. `Chart.legends: tuple[Legend, ...]` takes their place: one per matplotlib legend on the Axes or on its twins, in drawing order.
- `Figure.legends: tuple[Legend, ...]` holds figure legends. They leave `Figure.unread`.
- An entry names the marks with the same `label`, as a Plotly trace's `name` and Vega-Lite's legend do. The entries are the legend as drawn, in its order; the symbol, colour, dash and shape come from the handle.
- Groups (owner's request): an entry may belong to a group, named by its title, as Plotly's `legendgroup` and `legendgrouptitle`. Groups show in the order of their first entry. seaborn draws a grouped legend for `hue` plus `style`: each subtitle is a handle with no artist behind it and no symbol, and the reader turns it into the group title of the entries below it, not into an entry.
- `orient` uses Vega-Lite's names: "top-right", "top-left", "bottom-right", "bottom-left", "top", "bottom", "left", "right", and "none" for a legend placed by coordinates (`bbox_to_anchor` outside the plot). matplotlib's "best" becomes the place matplotlib chose at the last draw.

### 2.2 Names and classes from the legend

The reader matches legend entries to marks after it reads the marks:

1. A mark with the entry's label: nothing to do.
2. Else, unlabelled series marks of the entry's colour and of a kind its symbol can name get the entry's label. This names seaborn's lines, bars and boxes.

   | symbol | names |
   |---|---|
   | "line" | Line (not the unlabelled band of the same colour) |
   | "point" | Point, and Line with markers and no line |
   | "bar", "rect" | Bar, Area, Box |
   | "area" | Area |
   | "rule" | Rule |

   The first match per mark kind takes the name. When several unlabelled marks of the colour match, all take it, with an unread note.
3. Else, one Point mark whose point colours include the entry's colour gets `Point.classes`: per point, the label of the entry of its colour. This keeps seaborn's scatter classes.

```python
Point.classes: tuple[str, ...] = ()  # per point, the class label; empty if none
```

An entry that matches no mark stays in the legend only. A client draws it as a legend item without data.

### 2.3 Colours by value

```python
Point.values: tuple[float, ...] = ()  # per point, the value its colour shows
Point.scale: Scale | None = None  # how values map to colours, as Heatmap.scale
```

- `scatter(c=values, cmap=...)` keeps the values and the scale, not only the resolved colours (`Point.colors` stays, so a client without scales still draws).
- A colourbar becomes a `Legend` with `scale` and no entries, on the chart of its mappable. The colourbar's own Axes is not read as a chart.
- Classes from a colourbar use the `Scale` that heatmaps use: a `BoundaryNorm` or a `ListedColormap` gives type "threshold", the class edges as `domain`, the class colours as `range`, and the class names ("0 to 5") as `names`. A continuous colourmap gives type "linear". So `Point.scale` carries classes exactly as `Heatmap.scale` does.

### 2.4 Protocol

- `Target.legend(legend: ir.Legend, figure: bool = False)` replaces `legend(labels)`. `write` calls it once per legend, after the marks.
- `Target.point` gets the classes, values and scale in the mark; a client that cannot show them uses `colors`.
- Matplotlib target: `ax.legend` with handles built from the entries, `title`, `loc` from `orient`, `ncols`. Plotly: `name`, `legendgroup` and `showlegend` per trace, `legend.title`, a colour scale on the marker. dygraphs: labels and colours; classes, values and scales are problems.

### 2.5 Version

Removing `Chart.legend` and `Chart.legend_order` is a breaking change: chartir 0.3. The tables design also plans 0.3 for `Figure.tables`; both land in one 0.3 if the owner approves both.

## 3. Rejected options

- **Entries that point to marks by index or key.** Indices break when a filter removes a mark; most marks have no key. A label match is what Plotly and Vega-Lite do.
- **Classes as separate Point marks per class.** It would draw the same, but loses the one-collection drawing order and changes what the reader returns for plain matplotlib.
- **A single `Chart.legend`.** matplotlib draws a legend per Axes, so a twin axes chart can show two. A tuple is lossless; a client that shows one legend merges them.

## 3a. Review by the in-house port

The port session checked this design against its 5 seaborn failures and the old legend fields. It asked for the symbol table in 2.2 (a rectangle handle names Box marks; a line handle does not name the band) and for classes on `Point.scale`; both are in. It agrees with the orient names and one 0.3.

## 4. Questions for the owner

1. Is `orient` with Vega-Lite's names the right vocabulary for the legend's place?
2. Rule 2 names an unlabelled series by its colour. Two series of the same colour would both get the name. Acceptable, with an unread note when more than one series matches?
3. Colourbars (2.3) now, or later as their own step?
4. One chartir 0.3 for legends and tables together?

## 5. Checks when built

- Round trip pixel-identical on Agg for: labelled lines; a legend with title, `ncols` and `loc`; a twin axes chart with two legends; a figure legend.
- Seaborn's four cases in section 1 read with names and classes, tested with seaborn as a test dependency (skipped with a reason when it is missing).
- Each rule in 2.2 seen failing once under mutation.
- Golden JSON fixture for 0.3; a 0.2 file still reads, with `legend` and `legend_order` mapped to one `Legend`.
