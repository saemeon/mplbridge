# Contributing

Bug reports, feature requests, and pull requests are welcome on [GitHub](https://github.com/saemeon/mplbridge/issues).

## Development setup

```bash
git clone https://github.com/saemeon/mplbridge
cd mplbridge
uv sync --group dev
```

Pre-commit hooks are managed with [prek](https://github.com/saemeon/prek). They run automatically on `git commit` once you have installed the dev dependencies.

## Running checks

```bash
uv run ruff check .
uv run ruff format --check .
uv run ty check
uv run pytest
```

## Building docs

```bash
uv sync --group doc
uv run mkdocs serve
```

## Releasing

The version comes from the git tag (setuptools-scm). A tag `v*` on main starts
the publish workflow (`.github/workflows/publish.yml`), which builds the package
and uploads it to PyPI through trusted publishing; the docs workflow deploys the
docs of that version.

1. In `CHANGELOG.md`, move the entries under "Unreleased" to a new section
   `## [X.Y.Z] - YYYY-MM-DD`, and commit on main.
2. Check the build: `uv build`, then `uvx twine check dist/*`.
3. Tag main and push the tag, e.g. for 0.1.0a1:

```bash
git tag v0.1.0a1
git push origin v0.1.0a1
```

Trusted publishing needs, once, a publisher on PyPI for the project mplbridge
with the workflow `publish.yml` and the environment `pypi`.

## Keeping up with the template

This package was generated from [pytemplate](https://github.com/saemeon/pytemplate).
When the template changes, `copier update` brings the changes here, keeping
what this package has edited since.
