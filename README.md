[![PyPI](https://img.shields.io/pypi/v/mplbridge)](https://pypi.org/project/mplbridge/)
[![Python](https://img.shields.io/pypi/pyversions/mplbridge)](https://pypi.org/project/mplbridge/)
[![License](https://img.shields.io/badge/License-MIT-blue.svg)](https://opensource.org/licenses/MIT)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![uv](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/uv/main/assets/badge/v0.json)](https://github.com/astral-sh/uv)
[![ty](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ty/main/assets/badge/v0.json)](https://github.com/astral-sh/ty)
[![prek](https://img.shields.io/badge/prek-checked-blue)](https://github.com/saemeon/prek)

# mplbridge

mplbridge reads matplotlib figures into chartir, a neutral, versioned format for charts and tables, and writes them to other targets through clients.

matplotlib is the only reader. Chart clients: matplotlib (round trip) and Plotly. Table writers: HTML, CSV, Pandoc JSON, Markdown, LaTeX, Typst, Excel and great_tables.

**Full documentation at [saemeon.github.io/mplbridge](https://saemeon.github.io/mplbridge/)**

## Charts

Read a figure, then write its charts to a client. A client reports what it
cannot show as problems.

```python
import matplotlib.pyplot as plt

from mplbridge.clients.plotly_chart import PlotlyChart
from mplbridge.read import read_figure

fig, ax = plt.subplots()
ax.plot([2020, 2021, 2022], [1.0, 1.4, 1.2], label="CO2", linestyle="--")
ax.set_title("Emissions")
ax.legend()

figure = read_figure(fig)  # chartir: charts and tables
chart = PlotlyChart.from_chart(figure.charts[0])
chart.problems  # [] : Plotly shows all of it
chart.to_figure()  # a plotly.graph_objects.Figure
```

Chart clients: matplotlib (round trip) and Plotly; dygraphs in its own package.

## Tables

A table that a library draws reaches chartir through `__crawl__`, with values,
spans and resolved cell styles. The example `examples/plot_table_formats.py`
draws a styled table, reads it and writes it to each table format. Its table,
written to Markdown:

```python
from mplbridge.clients.markdown_table import MarkdownWriter

writer = MarkdownWriter.from_table(figure.tables[0])
print(writer.to_markdown())
print(writer.problems)
```

|  | **Q1** | **Q2** | **Q3** |
| :--- | ---: | ---: | ---: |
| CO2 | 1.25 | 2.50 | 2.10 |
| CH4 | 0.50 | 0.75 | 0.60 |
| N2O | 0.10 | 0.12 | 0.15 |

Problems: the fills of the head row and of one cell, and the centred head
row, which a pipe table cannot show.

Excel needs `mplbridge[excel]`, great_tables `mplbridge[gt]`.

## Installation

```bash
pip install mplbridge
pip install "mplbridge[plotly,excel,gt]"  # optional clients
```

## License

MIT
