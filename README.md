<h1 align="center">noTeX</h1>

<div align="center">

[PyPI](https://pypi.org/project/notex-cli/) &middot;
[Codeberg](https://codeberg.org/piotrkrzysztof/noTeX) &middot;
[GitHub mirror](https://github.com/straightchlorine/noTeX)

Dated note folders for university terms, optionally started from LaTeX templates.

</div>

<p align="center">
  <img src="https://codeberg.org/piotrkrzysztof/noTeX/raw/branch/master/docs/notex.png"
       alt="Terminal: notex ls lists four subjects of a term with their session counts, notex new nlp -t note creates session 06 for 22 December 2026, and notex ls nlp lists all six nlp sessions."
       width="600">
</p>

<p align="center"><sub>Made-up data.</sub></p>

`notex` keeps a notes tree with one dated folder per session, creates the next one for a
subject (empty or from a LaTeX template) and finds the older ones again. `notex new` prints
just the path, so a shell function can `cd` straight into the answer.

Standard library only, Python 3.11 or newer. fzf is optional; when it is missing, or there
is no terminal to draw on, the same questions are asked as a numbered prompt.

Codeberg is where releases are cut; the GitHub mirror only carries the copied release.

## Features

- Creates the next session folder for a subject, numbered `NN-%a-%d-%b-%Y`, with the
  template's name appended when one is used (`04-Sun-15-Nov-2026-note`)
- Numbers it one above the sessions already there and above the highest number written in
  their names, so a deleted session in the middle keeps its gap and the newest one's number
  comes back if it is deleted
- Recognises the older shapes of a hand-made tree: `21-Mar-Sat-2026`,
  `1-Thu-09-Mar-2023-note`, `01-25-Oct-Sun-2026`
- Finds the current term by itself: the `*_term` folder holding the newest session; a term
  without sessions ranks below every other, so a brand-new one is named with `-T` once
- Copies a template, renames `template.tex` to `<name>.tex` and fills `<nTeX>[title]`,
  `<nTeX>[name]` and `<nTeX>[afilliation]` (spelled like that in the templates), escaping
  LaTeX
- Bundles the [latex-template](https://github.com/straightchlorine/latex-template)
  submodule; `NOTEX_TEMPLATES` points at your own tree instead
- Picks subject, template and kind with fzf, or with a numbered prompt when fzf is missing
  or there is no terminal to draw on
- Lists a term as a table (`notex ls`) and a subject's sessions as paths
- Skips hidden folders and never descends into a symlinked one, so a link cannot pull
  another tree into a scan
- Prints paths and listings on stdout, status on stderr, colours only on a terminal

## Getting started

```bash
uv tool install notex-cli          # or: pipx install notex-cli

mkdir -p ~/uni/masters/1_term      # root, degree and term are yours to name
notex new nlp -t note              # today's session for nlp, from the note template
notex ls                           # the term, then subject / sessions / last session
notex go nlp                       # pick a session and print its path
```

The `mkdir` is needed once: a term has to exist before `notex` can find it.
`notex new -T masters/1_term nlp -t note` creates the term and the subject as well. Without
any `*_term` folder there is nothing to fall back on, and `notex new` and `notex ls` stop
with an error saying where they looked.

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
notex                                  # without a command this is `new`
notex new nlp -t note                  # subject used or created exactly as typed, no prompts
notex new -T masters/3_term algebra    # in another term; created if missing
notex new                              # fzf: subject, template, and kind if the subject has one
notex ls                               # term, then a table: subject / sessions / last session
notex ls -T masters/1_term nlp         # sessions of subjects whose name contains "nlp"
notex go                               # pick any session or subject dir; prints its path
notex go oct                           # the same, with the picker pre-filtered by "oct"
```

`-T/--term NAME` (relative to ROOT) works for `new` and `ls`. `new` also takes
`-t/--template` (`-t none` for an empty folder) and `-k/--kind` (`-k .` for the subject
itself); names are single folder names, no `..`, no separators. With a subject argument
nothing is asked, without one the picker fills in subject, template and kind.

`notex ls` prints the term, then one row per subject with the number of sessions and the date
of the last one.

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

root = Path('~/uni').expanduser()
term = notex.newest_term(root)  # None when there is no */*_term folder yet
if term is not None:
    name = notex.next_session_name(term / 'nlp', None, datetime.date.today())
    notex.create_session(term / 'nlp' / name, None, {})
```

`notex.__version__` comes from the installed distribution and is `0+unknown` when the
package is imported from a plain checkout.

---

<div align="center">

To the only God, be honour and glory for ever and ever.

</div>
