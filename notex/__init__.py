"""Dated note folders for university terms, optionally started from LaTeX templates.

`__all__` is the API: scanning and naming session folders (`sessions`), creating one, empty or
from a template (`scaffold`). Both are pure: no printing, no exit, no environment.

`cli` and `terminal` are the application: they ask, print and may exit, so they stay out of
the API.
"""

from importlib import metadata as _metadata

from notex.scaffold import TEMPLATE_MAIN_FILE, create_session, latex_escape
from notex.sessions import (
    SESSION_DATE_FORMAT,
    SUBJECT_DEPTH,
    TERM_DEPTH,
    Session,
    explicit_counter,
    find_sessions,
    kind_names,
    newest_term,
    next_session_name,
    session_date,
    term_folders,
    visible_subdirectories,
)

__all__ = [
    'SESSION_DATE_FORMAT',
    'SUBJECT_DEPTH',
    'TEMPLATE_MAIN_FILE',
    'TERM_DEPTH',
    'Session',
    'create_session',
    'explicit_counter',
    'find_sessions',
    'kind_names',
    'latex_escape',
    'newest_term',
    'next_session_name',
    'session_date',
    'term_folders',
    'visible_subdirectories',
]

# This is what the version reads when used from a checkout that was not installed.
_UNKNOWN_VERSION = '0+unknown'

try:
    __version__ = _metadata.version('notex-cli')
except _metadata.PackageNotFoundError:
    __version__ = _UNKNOWN_VERSION
