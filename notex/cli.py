"""The notex application: the argument parser, the commands new / ls / go, and main().

Main reads the environment (root, templates, placeholder values) and asks for anything an
argument left out; a program that makes note folders wants `notex` instead.

NO_COLOR and TERM belong to `terminal`.
"""

import argparse
import datetime
import os
import re
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

from notex import __version__, scaffold, sessions, terminal

__all__ = ['main']

_DEFAULT_ROOT = '~/uni'

# The picker entry that means "no template"; also accepted by -t.
_NO_TEMPLATE = 'none'

# The picker entry that means "the subject folder itself", as opposed to a kind folder.
_NO_KIND = '.'

# How the date of the newest session is shown in the overview, e.g. 14 Nov 2026.
_OVERVIEW_DATE_FORMAT = '%d %b %Y'


def _root_dir() -> Path:
    """Return the notes root: $NOTEX_ROOT, or ~/uni."""
    return Path(os.environ.get('NOTEX_ROOT', _DEFAULT_ROOT)).expanduser()


def _templates_dir() -> Path:
    """Return the folder holding the templates: $NOTEX_TEMPLATES, or the one bundled."""
    configured = os.environ.get('NOTEX_TEMPLATES')
    if configured:
        return Path(configured)
    return Path(__file__).resolve().parent / 'templates'


def _author_name() -> str:
    """Return the name for the template's author line.

    $NOTEX_AUTHOR if set, else git's user.name, else the login name.
    """
    configured = os.environ.get('NOTEX_AUTHOR')
    if configured:
        return configured
    return _git_user_name() or os.environ.get('USER', '')


def _git_user_name() -> str:
    """Return git's user.name, or an empty string if there is none or git is missing."""
    try:
        result = subprocess.run(
            ['git', 'config', 'user.name'],
            capture_output=True,
            text=True,
            encoding='utf-8',
            check=False,
        )
    except OSError:
        return ''

    return result.stdout.strip()


def _build_parser() -> argparse.ArgumentParser:
    """Build the argument parser with its three subcommands."""
    epilog = (
        'Without a command notex runs new. NOTEX_ROOT, NOTEX_TEMPLATES, NOTEX_AUTHOR and '
        'NOTEX_AFFILIATION configure the folders and the values; the README describes them.'
    )
    parser = argparse.ArgumentParser(
        prog='notex', description='Dated LaTeX note folders.', epilog=epilog
    )
    parser.add_argument('--version', action='version', version=f'%(prog)s {__version__}')

    # the destination is called cmd because argparse names it in its error messages
    commands = parser.add_subparsers(dest='cmd', required=True)

    help_text = 'create a session folder (prints its path)'
    new = commands.add_parser('new', help=help_text, description=help_text)
    new.add_argument(
        'subject',
        nargs='?',
        help='subject folder, used as typed and created if missing; omit it to be asked',
    )
    new.add_argument(
        '-T',
        '--term',
        help='term dir relative to ROOT (created if missing); default: the term with '
        'the newest session',
    )
    new.add_argument(
        '-t',
        '--template',
        help='template to start from, a folder in the templates directory; '
        f'{_NO_TEMPLATE!r} for an empty folder',
    )
    new.add_argument(
        '-k',
        '--kind',
        help='folder inside the subject to put the session in, e.g. lecture; '
        f'{_NO_KIND!r} for the subject itself',
    )

    help_text = 'list subjects, or sessions of matching subjects'
    ls = commands.add_parser('ls', help=help_text, description=help_text)
    ls.add_argument(
        '-T',
        '--term',
        help='term dir relative to ROOT; default: the term with the newest session',
    )
    ls.add_argument(
        'subject',
        nargs='?',
        help='list the sessions of subjects whose name contains this text',
    )

    help_text = 'pick a session or subject dir (prints its path)'
    go = commands.add_parser('go', help=help_text, description=help_text)
    go.add_argument(
        'query',
        nargs='?',
        help='start the picker with this text; fzf takes a single match without asking',
    )

    return parser


def _command_new(arguments: argparse.Namespace, root: Path, templates: Path) -> None:
    """Create the next session folder for a subject and print its path.

    Without a subject argument the subject, the kind folder and the template are picked
    interactively (unless -k or -t already gave them). With one, nothing is asked.
    """
    term = _resolve_term(root, arguments.term)
    interactive = arguments.subject is None
    subject = _choose_subject(arguments.subject, term)
    subject_folder = term / subject
    messages = _new_folder_messages(root, term, subject_folder, arguments.term)

    kind = _choose_kind(arguments.kind, subject_folder, interactive=interactive)
    template = _choose_template(arguments.template, templates, interactive=interactive)
    # pathlib drops '.', so _NO_KIND means the subject folder itself
    session_folder = _next_session_folder(subject_folder / kind, template)
    template_folder = None if template is None else templates / template

    _create_session_folder(root, session_folder, template_folder, subject)
    _report_created(root, session_folder, messages)


def _command_ls(arguments: argparse.Namespace, root: Path) -> None:
    """List the subjects of a term with their sessions, or the sessions of matching subjects."""
    term = _resolve_term(root, arguments.term)
    if not term.is_dir():
        terminal.die(f'no such term: {term.relative_to(root)}')
    if arguments.subject:
        _print_session_list(root, term, arguments.subject)
    else:
        _print_overview_table(root, term)


def _command_go(arguments: argparse.Namespace, root: Path) -> None:
    """Let the user pick any session or subject folder and print its path."""
    terms = sessions.term_folders(root)
    choices = _sessions_newest_first(root, terms) + _subjects(root, terms)
    if not choices:
        terminal.die(f'no sessions or subjects under {root}')
    chosen = terminal.pick('go> ', choices, arguments.query or '')
    path = root / chosen
    if not path.is_dir():
        terminal.die(f'not a directory: {path}')
    if not _inside_root(root, path):
        terminal.die(f'not inside {root}: {path}')

    print(path.absolute())


def main(argv: Sequence[str] | None = None) -> None:
    """Run notex with `argv`, or with the command line arguments; no arguments means `new`."""
    if argv is None:
        argv = sys.argv[1:] or ['new']

    arguments = _build_parser().parse_args(argv)
    root = _root_dir()

    if arguments.cmd == 'new':
        _command_new(arguments, root, _templates_dir())
    elif arguments.cmd == 'ls':
        _command_ls(arguments, root)
    elif arguments.cmd == 'go':
        _command_go(arguments, root)
    else:  # the parser offers exactly the three commands above
        raise AssertionError(f'unhandled command {arguments.cmd!r}')


def _resolve_term(root: Path, requested: str | None) -> Path:
    """Return the term named by -T, or else the term with the newest session."""
    if requested:
        return _term_inside_root(root, requested)
    term = sessions.newest_term(root)
    if term is None:
        terminal.die(f'no */*_term dirs under {root}')
    return term


def _term_inside_root(root: Path, requested: str) -> Path:
    """Return ROOT/<requested>, refusing a path that leads out of the root."""
    term = root / requested
    if not _inside_root(root, term):
        terminal.die(f'term {requested!r} is outside {root}')
    return term


def _inside_root(root: Path, path: Path) -> bool:
    """Tell whether `path` is a strict descendant of `root`, links resolved."""
    return root.resolve() in path.resolve().parents


def _choose_subject(requested: str | None, term: Path) -> str:
    """Return the subject from the command line, or ask for one among those in the term."""
    if requested is None:
        subject_names = [folder.name for folder in sessions.visible_subdirectories(term)]
        requested = terminal.pick('subject> ', subject_names)
    return _require_folder_name(requested, 'subject')


def _choose_kind(requested: str | None, subject_folder: Path, *, interactive: bool) -> str:
    """Return the kind folder (lecture, labs, ...) to put the session in.

    Only a subject that already has kind folders is worth asking about.
    """
    if requested is None:
        kinds = sessions.kind_names(subject_folder)
        if not (interactive and kinds):
            return _NO_KIND
        requested = terminal.pick('where> ', [_NO_KIND, *kinds])

    if requested == _NO_KIND:
        return _NO_KIND
    return _require_folder_name(requested, 'kind')


def _choose_template(requested: str | None, templates: Path, *, interactive: bool) -> str | None:
    """Return the name of the template to use, or None for an empty folder."""
    available = [folder.name for folder in sessions.visible_subdirectories(templates)]
    if requested is None and interactive:
        requested = terminal.pick('template> ', [_NO_TEMPLATE, *available])

    if not requested or requested == _NO_TEMPLATE:  # no -t, -t '' or -t none
        return None
    if requested not in available:
        listed = ', '.join(available) or '(none)'
        terminal.die(f'unknown template {requested!r}; available: {listed}')
    return requested


def _next_session_folder(parent: Path, template: str | None) -> Path:
    """Return the path of the next session folder in `parent`, which must not exist yet."""
    name = sessions.next_session_name(parent, template, datetime.date.today())
    session_folder = parent / name
    if session_folder.exists():
        terminal.die(f'{session_folder} already exists')
    return session_folder


def _create_session_folder(
    root: Path, session_folder: Path, template_folder: Path | None, subject: str
) -> None:
    """Create the session folder, turning a filesystem failure into a clean error."""
    try:
        values: dict[str, str] = {}
        if template_folder is not None:
            # inside the try: git's user.name may not decode as UTF-8 (UnicodeError)
            values = _placeholder_values(subject)

        scaffold.create_session(session_folder, template_folder, values)
    except (OSError, UnicodeError) as error:
        terminal.die(f'cannot create {session_folder.relative_to(root)}: {error}')


def _new_folder_messages(
    root: Path, term: Path, subject_folder: Path, requested_term: str | None
) -> list[str]:
    """Return the messages telling that a term or subject is about to be created.

    Asked before the session is created, while the folders do not exist yet. A term only
    counts as new when -T asked for it: the term found by itself always exists.
    """
    messages = []
    if requested_term and not term.is_dir():
        messages.append(f'new term {term.relative_to(root)}')
    if not subject_folder.is_dir():
        messages.append(f'new subject {subject_folder.relative_to(root)}')
    return messages


def _report_created(root: Path, session_folder: Path, messages: Sequence[str]) -> None:
    """Tell what was created on stderr and print the session folder's path on stdout."""
    for message in messages:
        terminal.info(message)
    parent = session_folder.parent.relative_to(root)
    terminal.ok(f'created {parent}/{terminal.emphasise(session_folder.name)}')
    print(session_folder.absolute())


def _placeholder_values(subject: str) -> dict[str, str]:
    """Return what the template placeholders are filled with."""
    return {
        'title': re.sub(r'[-_]', ' ', subject),
        'name': _author_name(),
        # spelled like this in the templates themselves
        'afilliation': os.environ.get('NOTEX_AFFILIATION', ''),
    }


def _require_folder_name(value: str, what: str) -> str:
    """Return `value` if it is a single folder name, else exit with an error.

    Names come from the command line and the picker, and end up in paths, so nothing that
    could lead out of the folder they are meant for gets through.
    """
    # os.sep is a backslash on Windows, where a slash is not the only separator
    if not value or value in ('.', '..') or '/' in value or os.sep in value:
        terminal.die(f'invalid {what} {value!r}: must be a single folder name')
    return value


def _print_session_list(root: Path, term: Path, subject_text: str) -> None:
    """Print the sessions of every subject in the term whose name contains `subject_text`."""
    found: list[sessions.Session] = []
    for subject in sessions.visible_subdirectories(term):
        if subject_text in subject.name:
            found.extend(sessions.find_sessions(subject))

    if not found:
        terminal.warn(
            f'no sessions in subjects matching {subject_text!r} in {term.relative_to(root)}'
        )

    for session in sorted(found):
        terminal.print_path(str(session.path.relative_to(root)))


def _print_overview_table(root: Path, term: Path) -> None:
    """Print the term's name, then a table of its subjects: sessions and last session."""
    terminal.print_heading(str(term.relative_to(root)))

    subjects = sessions.visible_subdirectories(term)
    sessions_by_subject = [list(sessions.find_sessions(subject)) for subject in subjects]
    newest_in_term = max(
        (session.date for found in sessions_by_subject for session in found), default=None
    )

    rows = [[terminal.Cell(title, terminal.BOLD) for title in ('SUBJECT', 'SESSIONS', 'LAST')]]
    for subject, found in zip(subjects, sessions_by_subject, strict=True):
        rows.append(_overview_row(subject.name, found, newest_in_term))

    terminal.print_table(rows, right_aligned_column=1)  # SESSIONS


def _overview_row(
    subject_name: str, found: list[sessions.Session], newest: datetime.date | None
) -> list[terminal.Cell]:
    """Return the overview row of one subject.

    A subject without sessions is dimmed. The date is green on the subject whose last
    session is the newest in the term, dim on the others.
    """
    if not found:
        return [
            terminal.Cell(subject_name, terminal.DIM),
            terminal.Cell('0', terminal.DIM),
            terminal.Cell('-', terminal.DIM),
        ]

    last = max(session.date for session in found)
    date_colour = terminal.GREEN if last == newest else terminal.DIM
    return [
        terminal.Cell(subject_name),
        terminal.Cell(str(len(found))),
        terminal.Cell(last.strftime(_OVERVIEW_DATE_FORMAT), date_colour),
    ]


def _sessions_newest_first(root: Path, terms: Sequence[Path]) -> list[str]:
    """Return the paths, relative to the root, of every session in the terms, newest first."""
    found: list[sessions.Session] = []
    for term in terms:
        found.extend(sessions.find_sessions(term, sessions.TERM_DEPTH))
    found.sort(reverse=True)
    return [str(session.path.relative_to(root)) for session in found]


def _subjects(root: Path, terms: Sequence[Path]) -> list[str]:
    """Return the paths, relative to the root, of every subject in the terms."""
    paths: list[str] = []
    for term in terms:
        subjects = sessions.visible_subdirectories(term)
        paths.extend(str(subject.relative_to(root)) for subject in subjects)
    return paths


if __name__ == '__main__':
    main()
