"""Session folders: how they are named, how to recognise them, how to scan a notes tree.

Read-only: paths in, sessions out. Nothing prints, exits or reads the environment.
"""

import datetime
import re
from collections.abc import Iterator
from pathlib import Path
from typing import NamedTuple

__all__ = [
    'SESSION_DATE_FORMAT',
    'SUBJECT_DEPTH',
    'TERM_DEPTH',
    'Session',
    'explicit_counter',
    'find_sessions',
    'kind_names',
    'newest_term',
    'next_session_name',
    'session_date',
    'term_folders',
    'visible_subdirectories',
]

# Weekday, day, month and year as they appear in a new folder name, e.g. Sun-11-Oct-2026.
SESSION_DATE_FORMAT = '%a-%d-%b-%Y'

# How many folder levels find_sessions may descend (depth=1 is the sessions directly inside
# one folder). The tree is ROOT/<degree>/<N>_term/<subject>/[<kind>/]<session>.
SUBJECT_DEPTH = 2  # a subject, with or without kind folders
TERM_DEPTH = 3  # a whole term

# Folder names that count as a session, old and new shapes alike:
#   1-Thu-09-Mar-2023-note
#   01-Sun-11-Oct-2026
#   21-Mar-Sat-2026
#   01-25-Oct-Sun-2026
#   03-15-Nov-2026
#   2-Tue-03-October-2023-grand
# Only the date part matters; any counter or suffix around it is ignored.
_SESSION_PATTERN = re.compile(
    r"""
    (?:^|-)                                      # the date starts the name or follows a dash
    (?P<day>\d{1,2})-                            # day of the month, 9 or 09
    (?P<month>Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)  # month, first three letters
    [a-z]*-                                      # rest of a spelled-out month (October)
    (?:(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)-)?        # weekday, when the name has one here
    (?P<year>\d{4})                              # four digit year
    (?:-|$)                                      # the date ends the name or precedes a dash
    """,
    re.VERBOSE,
)

# A counter written at the very start of a name: the 01 in 01-Sun-11-Oct-2026.
_LEADING_COUNTER_PATTERN = re.compile(r'(\d+)-')

# What strptime needs to read the three date groups of _SESSION_PATTERN.
_PARSED_DATE_FORMAT = '%d %b %Y'


class Session(NamedTuple):
    """A session folder together with the date written in its name."""

    date: datetime.date
    path: Path


def session_date(name: str) -> datetime.date | None:
    """Return the date in a session folder name, or None if the name is not a session.

    A name that looks like a session but is not a real day (31 Feb) is not one either.
    """
    match = _SESSION_PATTERN.search(name)
    if match is None:
        return None

    text = f'{match["day"]} {match["month"]} {match["year"]}'
    try:
        return datetime.datetime.strptime(text, _PARSED_DATE_FORMAT).date()
    except ValueError:
        return None


def explicit_counter(name: str) -> int:
    """Return the counter a session name starts with, or 0 if it has none.

    Digits at the start of the name only count when they come before the date. In
    21-Mar-Sat-2026 the 21 is the day of the month, not a counter.
    """
    match = _SESSION_PATTERN.search(name)
    if match is None or match.start() == 0:
        return 0
    leading = _LEADING_COUNTER_PATTERN.match(name)
    if leading is None:
        return 0
    return int(leading[1])


def find_sessions(folder: Path, depth: int = SUBJECT_DEPTH) -> Iterator[Session]:
    """Yield the sessions in `folder`, descending at most `depth` levels.

    Each folder is walked in name order: its sessions come out in that order, and a folder
    that is not a session is searched the same way one level down. Hidden folders are
    skipped. A session is never searched for further sessions, and a symlink that is not
    itself a session is not followed, so a link cannot pull another tree into the scan.
    """
    for child in visible_subdirectories(folder):
        found_date = session_date(child.name)
        if found_date is not None:
            yield Session(found_date, child)
        elif depth > 1 and not child.is_symlink():
            yield from find_sessions(child, depth - 1)


def visible_subdirectories(folder: Path) -> list[Path]:
    """Return the sub-folders of `folder` whose names do not start with a dot, sorted.

    A folder that cannot be listed (missing, not a folder, no permission) has none.
    """
    try:
        children = sorted(folder.iterdir())
    except OSError:
        return []
    return [child for child in children if child.is_dir() and not child.name.startswith('.')]


def kind_names(subject_folder: Path) -> list[str]:
    """Return the names of the folders inside a subject that hold sessions (lecture, labs)."""
    return [
        folder.name
        for folder in visible_subdirectories(subject_folder)
        if _contains_sessions(folder)
    ]


def term_folders(root: Path) -> list[Path]:
    """Return every ROOT/<degree>/<N>_term folder, sorted."""
    return sorted(path for path in root.glob('*/*_term') if path.is_dir())


def newest_term(root: Path) -> Path | None:
    """Return the term holding the newest session, or None if the root has no terms.

    Terms with equally new sessions are ordered by path, so the answer does not depend on
    the order the filesystem lists them in.
    """
    terms = term_folders(root)
    if not terms:
        return None
    # A term without sessions ranks below every other term, so a brand-new empty term has to
    # be named with -T once before it can become the current one.
    return max(terms, key=_term_rank)


def next_session_name(parent: Path, template: str | None, today: datetime.date) -> str:
    """Return the folder name for the next session in `parent`, e.g. 04-Sun-15-Nov-2026-note.

    The number is one more than the larger of the number of sessions in `parent` and the
    highest counter written in their names, so a gap left by a deleted session below that
    highest number stays empty, while the number of a deleted last session comes back.
    """
    existing = [session.path.name for session in find_sessions(parent, depth=1)]
    counters = [explicit_counter(name) for name in existing]
    last_number = max([len(existing), *counters])
    suffix = f'-{template}' if template else ''
    return f'{last_number + 1:02d}-{today.strftime(SESSION_DATE_FORMAT)}{suffix}'


def _contains_sessions(folder: Path) -> bool:
    """Tell whether `folder` has at least one session directly inside it."""
    return next(find_sessions(folder, depth=1), None) is not None


def _term_rank(term: Path) -> tuple[datetime.date, str]:
    """Order terms by their newest session, then by path."""
    session_dates = [session.date for session in find_sessions(term, TERM_DEPTH)]
    return max(session_dates, default=datetime.date.min), str(term)
