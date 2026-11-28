"""Everything that talks to the terminal: colours, status lines, tables and the picker.

Status lines and prompts go to stderr, so stdout carries only paths and listings for a shell
wrapper to capture. The picker uses fzf when installed, the numbered prompt otherwise.
"""

import os
import shutil
import subprocess
import sys
from collections.abc import Sequence
from contextlib import suppress
from typing import NamedTuple, NoReturn, TextIO

__all__ = [
    'BOLD',
    'BOLD_CYAN',
    'CYAN',
    'DIM',
    'EXIT_CANCELLED',
    'EXIT_ERROR',
    'GREEN',
    'RED',
    'YELLOW',
    'Cell',
    'die',
    'emphasise',
    'info',
    'ok',
    'paint',
    'pick',
    'print_heading',
    'print_path',
    'print_table',
    'warn',
]

# ANSI colour codes, the number in ESC[<number>m. Joined with a semicolon they combine.
BOLD = '1'
DIM = '2'
RED = '31'
GREEN = '32'
YELLOW = '33'
CYAN = '36'
BOLD_CYAN = f'{BOLD};{CYAN}'
_ANSI_RESET = '\x1b[0m'

# Exit status when the user cancels a prompt: 128 + SIGINT, the same as fzf itself uses.
EXIT_CANCELLED = 130
EXIT_ERROR = 1

_TABLE_COLUMN_GAP = '  '


class Cell(NamedTuple):
    """One table cell: its text and the colour it is painted in ('' for no colour)."""

    text: str
    colour: str = ''


def paint(stream: TextIO, colour: str, text: str) -> str:
    """Return `text` in an ANSI colour, but only if `stream` is a terminal that shows it.

    NO_COLOR (when not empty) and TERM=dumb switch colours off, and empty text has nothing
    to colour.
    """
    if not text:
        return text
    if not stream.isatty() or os.environ.get('NO_COLOR') or os.environ.get('TERM') == 'dumb':
        return text
    return f'\x1b[{colour}m{text}{_ANSI_RESET}'


def emphasise(text: str) -> str:
    """Return `text` in bold for use inside a status line."""
    return paint(sys.stderr, BOLD, text)


def info(message: str) -> None:
    """Print an informational status line to stderr."""
    _print_status('[ INFO ]', CYAN, message)


def ok(message: str) -> None:
    """Print a success status line to stderr."""
    _print_status('[  OK  ]', GREEN, message)


def warn(message: str) -> None:
    """Print a warning status line to stderr."""
    _print_status('[ WARN ]', YELLOW, message)


def die(message: str) -> NoReturn:
    """Print an error to stderr and exit with status 1."""
    print(paint(sys.stderr, RED, 'Error:'), message, file=sys.stderr)
    sys.exit(EXIT_ERROR)


def print_heading(text: str) -> None:
    """Print a heading line to stdout."""
    print(paint(sys.stdout, BOLD_CYAN, text))


def print_path(relative_path: str) -> None:
    """Print a path to stdout with its folder part dimmed, so the last name stands out."""
    folder, _, name = relative_path.rpartition('/')
    prefix = f'{folder}/' if folder else ''
    print(paint(sys.stdout, DIM, prefix) + name)


def print_table(
    rows: Sequence[Sequence[Cell]], *, right_aligned_column: int | None = None
) -> None:
    """Print rows of cells to stdout as aligned columns; the first row is the header.

    Text is padded to the column width before it is painted, because the invisible colour
    codes would otherwise count towards the width. A column named in `right_aligned_column`
    is padded on the left, and the last column is not padded at all. Every row has to hold as
    many cells as the first, and no rows print nothing.
    """
    if not rows:
        return

    column_count = len(rows[0])
    widths = [max(len(row[index].text) for row in rows) for index in range(column_count)]

    for row in rows:
        rendered = []
        for index, cell in enumerate(row):
            if index == right_aligned_column:
                text = cell.text.rjust(widths[index])
            elif index == column_count - 1:
                text = cell.text
            else:
                text = cell.text.ljust(widths[index])
            rendered.append(paint(sys.stdout, cell.colour, text) if cell.colour else text)

        print(_TABLE_COLUMN_GAP.join(rendered))


def pick(prompt: str, options: Sequence[str], query: str = '') -> str:
    """Let the user choose one of `options`, or type a name that is not among them.

    `query` pre-filters the choices. A cancelled prompt exits with EXIT_CANCELLED. fzf is
    used only when it is installed and a terminal is there to draw on, so a caller without
    one gets the numbered prompt instead of fzf's own error.
    """
    if shutil.which('fzf') and sys.stdin.isatty():
        with suppress(OSError):
            return _pick_with_fzf(prompt, options, query)
    return _pick_by_number(prompt, options, query)


def _print_status(tag: str, colour: str, message: str) -> None:
    """Print a coloured tag followed by a message to stderr."""
    print(paint(sys.stderr, colour, tag), message, file=sys.stderr)


def _pick_with_fzf(prompt: str, options: Sequence[str], query: str) -> str:
    """Run fzf over the options and return what the user chose or typed."""
    command = ['fzf', '--prompt', prompt, '--print-query', '-q', query]
    if query:
        # a single match is taken without asking
        command.append('--select-1')

    result = subprocess.run(
        command, input='\n'.join(options), stdout=subprocess.PIPE, text=True, check=False
    )

    # With --print-query fzf prints the typed query on the first line and the selected
    # option on the second. With nothing selected only the query line is there, and that
    # is how a brand-new name gets through.
    lines = result.stdout.split('\n')
    chosen = lines[1] if len(lines) > 1 and lines[1] else lines[0]
    if result.returncode == EXIT_CANCELLED or not chosen:
        sys.exit(EXIT_CANCELLED)
    return chosen


def _pick_by_number(prompt: str, options: Sequence[str], query: str) -> str:
    """List the options numbered on stderr and read the answer from stdin.

    The answer is an option number or a name typed out in full.
    """
    shown = list(options)
    if query:
        shown = [option for option in shown if query.lower() in option.lower()]

    for number, option in enumerate(shown, start=1):
        numbered = paint(sys.stderr, DIM, f'{number:3}')
        print(numbered, option, file=sys.stderr)

    print(paint(sys.stderr, BOLD, prompt), end='', file=sys.stderr, flush=True)
    answer = sys.stdin.readline().strip()
    if not answer:
        sys.exit(EXIT_CANCELLED)

    # isdecimal, not isdigit: a superscript digit is not one int() can read
    if answer.isdecimal():
        number = int(answer)
        if 0 < number <= len(shown):
            return shown[number - 1]

    return answer
