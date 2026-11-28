<h1 align="center">noTeX</h1>

<div align="center">

[PyPI](https://pypi.org/project/notex-cli/) &middot; [GitHub](https://github.com/straightchlorine/noTeX)

Dated note folders for university terms, optionally started from LaTeX templates.

</div>

<br>

`notex` keeps a notes tree with one dated folder per session, creates the next one for a
subject (empty or from a LaTeX template) and finds the older ones again. `notex new` prints
just the path, so a shell function can `cd` straight into the answer.

Standard library only, Python 3.11 or newer. fzf is optional; without it you get a plain
numbered prompt.

## Features

- Creates the next session folder for a subject, numbered `NN-%a-%d-%b-%Y`, from an empty
  directory or a LaTeX template
- Never reuses a number a deleted session left behind, and recognises the older shapes
  (`21-Mar-Sat-2026`, `1-Thu-09-Mar-2023-note`, `01-25-Oct-Sun-2026`) of a hand-made tree
- Finds the current term by itself: the `*_term` folder holding the newest session
- Copies a template, renames `template.tex` to `<name>.tex` and fills `<nTeX>[title]`,
  `<nTeX>[name]` and `<nTeX>[afilliation]`, escaping LaTeX
- Bundles the [latex-template](https://github.com/straightchlorine/latex-template)
  submodule; `NOTEX_TEMPLATES` points at your own tree instead
- Picks subject, template and kind with fzf, or with a numbered prompt when fzf is missing
- Lists a term as a table (`notex ls`) and a subject's sessions as paths
- Prints paths and listings on stdout, status on stderr, colours only on a terminal

## Getting started

```bash
uv tool install notex-cli          # or: pipx install notex-cli

notex new nlp -t note              # today's session for nlp, from the note template
notex ls                           # the term, then subject / sessions / last session
notex go nlp                       # pick a session and print its path
```

Sessions live under ROOT, `~/uni` unless `$NOTEX_ROOT` says otherwise:

```
ROOT/<degree>/<N>_term/<subject>/[<kind>/]<session>
~/uni/masters/2_term/nlp/03-Sun-15-Nov-2026
```

To land in the folder instead of printing it, a zsh function:

```zsh
uni() { local d; d=$(notex "$@") || return; [[ -d $d ]] && cd "$d" || print -r -- "$d" }
```

## Commands

```sh
notex new nlp -t note                  # subject used or created exactly as typed, no prompts
notex new -T masters/3_term algebra    # in another term; created if missing
notex new                              # fzf: subject, template, and kind if the subject has one
notex ls                               # term, then a table: subject / sessions / last session
notex ls -T masters/1_term nlp         # sessions of subjects whose name contains "nlp"
notex go                               # pick any session or subject dir; prints its path
```

`-T/--term NAME` (relative to ROOT) works for `new` and `ls`. `new` also takes
`-t/--template` (`-t none` for an empty folder) and `-k/--kind` (`-k .` for the subject
itself); names are single folder names, no `..`, no separators. With a subject argument
nothing is asked, without one the picker fills in subject, template and kind.

## Configuration

- `NOTEX_ROOT`: the notes root, `~/uni` by default
- `NOTEX_TEMPLATES`: one subdirectory per template; the bundled ones by default
- `NOTEX_AUTHOR`: the author line, `git config user.name` then `$USER` by default
- `NOTEX_AFFILIATION`: the affiliation line, empty by default

Colours are off with `NO_COLOR` or `TERM=dumb`.

## Programmatic API

`import notex` is the library half: `notex.sessions` names and scans, `notex.scaffold`
creates, and `__all__` lists what is public. `notex.cli` and `notex.terminal` are the
application: they ask, print and may exit.

```python
import datetime
from pathlib import Path

import notex

term = notex.newest_term(Path('~/uni').expanduser())
name = notex.next_session_name(term / 'nlp', None, datetime.date.today())
notex.create_session(term / 'nlp' / name, None, {})
```

## Development

`uv sync`, then `just check` (format, lint, types, YAML, tests) and `just fmt` (needs
`yamlfmt` on `PATH`). A `vX.Y.Z` tag matching `version` in `pyproject.toml` makes Woodpecker
publish the wheel and sdist to PyPI, so the repository needs a `pypi_token` secret. Push the
same tag to the GitHub mirror and `.github/workflows/release.yml` waits for the files on
PyPI, downloads them, checks their sha256 and creates the GitHub release.

---

<div align="center">

To the only God, be honour and glory for ever and ever.

</div>
