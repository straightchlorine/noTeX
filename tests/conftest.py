"""Fixtures shared by the test modules.

Every test runs against a throw-away notes root, a fake template tree and a fixed author, all
configured through the environment as a user would configure notex.
"""

import datetime
import io
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

from notex import sessions

FolderMaker = Callable[..., None]


class TerminalStream(io.StringIO):
    """A text stream that claims to be a terminal, so colours are switched on."""

    def isatty(self) -> bool:
        return True


@pytest.fixture(autouse=True)
def root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point NOTEX_ROOT at an empty temporary root, so no test can touch the real notes."""
    notes_root = tmp_path / 'uni'
    notes_root.mkdir()
    monkeypatch.setenv('NOTEX_ROOT', str(notes_root))
    return notes_root


@pytest.fixture(autouse=True)
def templates(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Provide a fake template tree with one template called `note` and point notex at it."""
    templates_root = tmp_path / 'templates'
    note_template = templates_root / 'note'
    (note_template / 'sub').mkdir(parents=True)
    (note_template / 'sub' / 'macros.tex').write_text('macros')

    (note_template / 'template.tex').write_text(
        '<nTeX>[title]|<nTeX>[name]|<nTeX>[afilliation]|<nTeX>[other]'
    )

    monkeypatch.setenv('NOTEX_TEMPLATES', str(templates_root))
    return templates_root


@pytest.fixture(autouse=True)
def author(monkeypatch: pytest.MonkeyPatch) -> str:
    """Fix the author and leave the affiliation unset."""
    monkeypatch.setenv('NOTEX_AUTHOR', 'Ada')
    monkeypatch.delenv('NOTEX_AFFILIATION', raising=False)
    return 'Ada'


@pytest.fixture
def make_folders() -> FolderMaker:
    """Return a function creating folders, given a base path and paths relative to it."""

    def make(base: Path, *relative_paths: str) -> None:
        for relative_path in relative_paths:
            (base / relative_path).mkdir(parents=True)

    return make


@pytest.fixture
def today_stamp() -> str:
    """Today's date the way new session folders spell it."""
    return datetime.date.today().strftime(sessions.SESSION_DATE_FORMAT)


@pytest.fixture
def terminal_stream() -> TerminalStream:
    """Return a stream that behaves like a terminal."""
    return TerminalStream()


@pytest.fixture
def tty_stdin(monkeypatch: pytest.MonkeyPatch) -> TerminalStream:
    """Give the test a terminal on stdin, so the picker may reach for fzf."""
    stream = TerminalStream()
    monkeypatch.setattr(sys, 'stdin', stream)
    return stream


@pytest.fixture
def no_picker(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make any attempt to ask the user a question fail the test."""

    def refuse(*_arguments: object, **_keywords: object) -> str:
        pytest.fail('the picker was called')

    monkeypatch.setattr('notex.terminal.pick', refuse)


@pytest.fixture
def pick_first_option(monkeypatch: pytest.MonkeyPatch) -> None:
    """Answer every question with its first option."""

    def choose_first(_prompt: str, options: list[str], _query: str = '') -> str:
        return options[0]

    monkeypatch.setattr('notex.terminal.pick', choose_first)
