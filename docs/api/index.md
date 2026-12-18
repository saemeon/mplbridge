# API

mplbridge reads a matplotlib figure into chartir and writes chartir to clients.

| Module | What it holds |
| --- | --- |
| [`mplbridge.ir`](ir.md) | chartir: the nodes, their JSON form and the format version. |
| [`mplbridge.read`](read.md) | The reader: a matplotlib figure or Axes to chartir. |
| [`mplbridge.write`](write.md) | `write`, `write_figure` and `write_table`: chartir to a client, with one problems channel. |
| [`mplbridge.client`](client.md) | The base classes of chart and table clients. |
| [`mplbridge.table`](table.md) | Helpers for table clients: the cell grid, cell blocks and style scopes. |
| [Chart clients](chart_clients.md) | matplotlib (round trip) and Plotly. |
| [Table clients](table_clients.md) | HTML, CSV, Pandoc, Markdown, LaTeX, Typst, Excel and great_tables. |

`mplbridge.__version__` gives the installed version.
