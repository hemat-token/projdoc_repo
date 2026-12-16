# Contributing to projdoc

Thanks for helping! projdoc is pure standard-library Python (3.8+) — please keep it dependency-free.

## Setup

```bash
git clone <your-fork> && cd projdoc_repo
python -m unittest discover -s tests -t .     # run all tests
python -m pyflakes projdoc tests              # optional lint (pip install pyflakes)
python -m projdoc . --lang en                 # run it on itself
```

## Adding a language (≈30 minutes)

Most languages need no new analyzer module:

1. **Comments/strings** — add an entry to `projdoc/parsing/masking.py::CFG` (line/block comment markers, quotes,
   triple quotes, raw strings…).
2. **Rules** — add a `Spec` to `SPECS` in `projdoc/analyzers/generic.py`: a list of `Rule(kind, regex)` where the
   regex has a named group `n` (the name) and an end style (`line | brace | indent | until | paren`). Optional:
   `package`, `imports`, `routes`, `entry_names`, `post` hook.
3. **Wire-up** — map extensions in `config.LANG_BY_EXT` (or file names in `LANG_BY_NAME`), add a label in
   `LANG_LABEL`, and append the key to `CODE_LANGS` (and `NO_CALL_LANGS` if `name(` calls are meaningless).
4. **Test** — add a short sample + expectations to `tests/generic_samples.py`. That is all `test_generic_languages.py` needs.

Languages with richer syntax (like Go or Rust) have a dedicated module in `projdoc/analyzers/`; use `go.py` as a template.

## Output text

All user-visible text lives in `projdoc/messages.py` as `key: (Indonesian, English)`. Add both. Plurals: use
`{n_s}` / `{n_ies}` suffix placeholders for English.

## Snapshots

`tests/golden/*.md` are snapshots of the sample project in both languages. If your change intentionally alters the
output: `UPDATE_GOLDEN=1 python -m unittest tests.test_cli.Golden`, then review the diff.

## Pull requests

- One focused change per PR; include tests; keep `python -m unittest` green.
- Mention the language/framework and a minimal code sample when fixing a parsing bug.
- Be kind — see `CODE_OF_CONDUCT.md`.
