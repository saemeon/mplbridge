# Memory

Gotchas, quirks and "deliberate, not a bug". Curated: rewrite entries as things change. Under about 100 lines.

## Local word check
- `.git/info/forbidden-words` lists words (one per line, case ignored) that must never enter the repo. `.git/info/wordcheck.sh` checks the staged content and file names (`content`) and the commit message (`message`).
- It is registered as config-based git hooks (git 2.54 and later) in `.git/config`: `hook.wordcheck-content` on `pre-commit`, `hook.wordcheck-message` on `commit-msg`. prek registers itself the same way (`hook.prek-managed-pre-commit`), so the two do not overwrite each other.
- All of it is untracked, so a new clone has no check: copy the two files and the four `git config` lines from the owner's checkout. Test without committing: `git hook run pre-commit`, `git hook run commit-msg -- <file>`.

## Private matplotlib APIs
- `read._axis` reads category names from `UnitData._mapping` (no public getter). `tests/test_spike.py::test_guard_category_mapping_is_private_api` fails if it changes.
- `read._converter` uses `Axis.get_converter()` (matplotlib >= 3.10) and falls back to `Axis.converter`. A date axis is detected by the converter's module (`matplotlib.dates`), because the default date converter class is private.
- Hatch colours: matplotlib has `get_hatchcolor`/`set_hatchcolor` from 3.11. Before, `read._pattern` and `matplotlib_target._set_hatchcolor` use the private `_hatch_color`. The Python 3.10 job in CI tests this: matplotlib 3.11 needs Python 3.11.
- `read._area` reads `FillBetweenPolyCollection._step` (no getter) and the data from the polygons, because the collection has no data getter. Guard: `tests/test_areas.py::test_guard_fill_between_step_is_private_api`.

## chartir imports only the standard library
- `mplbridge.ir` and `mplbridge/__init__.py` import no matplotlib, numpy or pandas, so a library can use chartir without the plotting stack. `tests/test_ir_imports.py` checks this in a fresh interpreter. Put conversions from numpy or pandas values in `read`, not in `ir`.
