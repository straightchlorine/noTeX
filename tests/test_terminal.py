import io
import os
import re
import sys
from unittest.mock import Mock

import pytest

from notex import terminal


def strip_colours(text):
    return re.sub(r'\x1b\[[0-9;]*m', '', text)


@pytest.mark.parametrize(
    ('is_terminal', 'environment', 'expect_colour'),
    [
        (True, {}, True),
        (False, {}, False),
        (True, {'NO_COLOR': '1'}, False),
        (True, {'TERM': 'dumb'}, False),
    ],
)
def test_paint_colours_only_on_a_terminal_that_allows_it(
    monkeypatch, terminal_stream, is_terminal, environment, expect_colour
):
    monkeypatch.delenv('NO_COLOR', raising=False)
    monkeypatch.setenv('TERM', 'xterm')
    for variable, value in environment.items():
        monkeypatch.setenv(variable, value)

    stream = terminal_stream if is_terminal else io.StringIO()
    painted = terminal.paint(stream, terminal.RED, 'hi')

    assert painted == ('\x1b[31mhi\x1b[0m' if expect_colour else 'hi')


def test_status_lines_go_to_stderr_with_their_tags(capsys):
    terminal.info('one')
    terminal.ok('two')
    terminal.warn('three')

    captured = capsys.readouterr()

    assert captured.out == ''
    assert captured.err == '[ INFO ] one\n[  OK  ] two\n[ WARN ] three\n'


def test_die_prints_the_error_and_exits_with_status_one(capsys):
    with pytest.raises(SystemExit) as raised:
        terminal.die('broken')

    captured = capsys.readouterr()
    assert raised.value.code == 1
    assert captured.err == 'Error: broken\n'


def test_print_table_pads_before_painting_and_right_aligns_one_column(
    monkeypatch, terminal_stream
):
    monkeypatch.delenv('NO_COLOR', raising=False)
    monkeypatch.setenv('TERM', 'xterm')
    monkeypatch.setattr(sys, 'stdout', terminal_stream)
    rows = [
        [terminal.Cell('NAME', terminal.BOLD), terminal.Cell('N', terminal.BOLD)],
        [terminal.Cell('ab', terminal.DIM), terminal.Cell('10')],
        [terminal.Cell('abcd'), terminal.Cell('7', terminal.GREEN)],
    ]

    terminal.print_table(rows, right_aligned_column=1)

    output = terminal_stream.getvalue()
    assert output.splitlines()[1] == '\x1b[2mab  \x1b[0m  10'
    assert output.splitlines()[2] == 'abcd  \x1b[32m 7\x1b[0m'
    assert strip_colours(output).splitlines()[0] == 'NAME   N'


def test_print_table_does_not_pad_the_last_column(capsys):
    rows = [[terminal.Cell('A'), terminal.Cell('B')], [terminal.Cell('long'), terminal.Cell('x')]]

    # no column is right-aligned unless one is named
    terminal.print_table(rows)

    assert capsys.readouterr().out == 'A     B\nlong  x\n'


def test_print_table_of_no_rows_prints_nothing(capsys):
    terminal.print_table([])

    assert capsys.readouterr().out == ''


def test_print_path_dims_the_folder_part(monkeypatch, terminal_stream):
    monkeypatch.delenv('NO_COLOR', raising=False)
    monkeypatch.setenv('TERM', 'xterm')
    monkeypatch.setattr(sys, 'stdout', terminal_stream)

    terminal.print_path('m/1_term/a/01-Sun-11-Oct-2026')

    assert terminal_stream.getvalue() == '\x1b[2mm/1_term/a/\x1b[0m01-Sun-11-Oct-2026\n'


def test_print_path_of_a_bare_name_leaves_out_the_slash(monkeypatch, terminal_stream):
    monkeypatch.delenv('NO_COLOR', raising=False)
    monkeypatch.setenv('TERM', 'xterm')
    monkeypatch.setattr(sys, 'stdout', terminal_stream)

    terminal.print_path('nlp')

    assert terminal_stream.getvalue() == 'nlp\n'


@pytest.fixture
def fake_fzf(tmp_path, monkeypatch, tty_stdin):
    """Put a stub `fzf` first on PATH; it records its arguments and prints a canned answer."""
    assert tty_stdin.isatty()  # the stub stands in for fzf, which needs a terminal

    def install(output, exit_status):
        bin_dir = tmp_path / 'bin'
        bin_dir.mkdir(exist_ok=True)
        (tmp_path / 'output').write_text(output)

        stub = bin_dir / 'fzf'
        stub.write_text(
            f'#!/bin/sh\necho "$@" > {tmp_path}/arguments\n'
            f'cat {tmp_path}/output\nexit {exit_status}\n'
        )
        stub.chmod(0o755)

        monkeypatch.setenv('PATH', f'{bin_dir}:{os.environ["PATH"]}')
        return lambda: (tmp_path / 'arguments').read_text().split()

    return install


def test_pick_with_fzf_returns_the_selected_line(fake_fzf):
    arguments_given = fake_fzf('que\nselected-item\n', 0)

    chosen = terminal.pick('p> ', ['a'], 'que')

    assert chosen == 'selected-item'
    assert '--select-1' in arguments_given()


def test_pick_with_fzf_selects_a_single_match_only_when_there_is_a_query(fake_fzf):
    arguments_given = fake_fzf('\nitem\n', 0)

    terminal.pick('p> ', ['a'])

    assert '--select-1' not in arguments_given()


def test_pick_with_fzf_passes_the_prompt_and_the_query(fake_fzf):
    arguments_given = fake_fzf('que\nitem\n', 0)

    terminal.pick('go> ', ['a'], 'que')

    assert arguments_given()[:6] == ['--prompt', 'go>', '--print-query', '-q', 'que', '--select-1']


def test_pick_with_fzf_returns_a_typed_name_when_nothing_matches(fake_fzf):
    fake_fzf('brand-new\n', 1)

    chosen = terminal.pick('p> ', ['a'])

    assert chosen == 'brand-new'


def test_pick_with_fzf_exits_with_130_when_cancelled(fake_fzf):
    fake_fzf('', 130)

    with pytest.raises(SystemExit) as raised:
        terminal.pick('p> ', ['a'])

    assert raised.value.code == terminal.EXIT_CANCELLED == 130


def test_pick_falls_back_to_numbers_when_there_is_no_terminal(monkeypatch, capsys):
    monkeypatch.setattr(terminal.shutil, 'which', lambda _name: '/usr/bin/fzf')
    monkeypatch.setattr(sys, 'stdin', io.StringIO('1\n'))

    chosen = terminal.pick('p> ', ['only'])

    assert chosen == 'only'
    assert capsys.readouterr().err == '  1 only\np> '


@pytest.mark.usefixtures('tty_stdin')
def test_pick_falls_back_to_numbers_when_fzf_cannot_run(monkeypatch):
    monkeypatch.setattr(terminal.shutil, 'which', lambda _name: '/usr/bin/fzf')
    monkeypatch.setattr(terminal, '_pick_with_fzf', Mock(side_effect=OSError('no fzf')))
    monkeypatch.setattr(terminal, '_pick_by_number', Mock(return_value='typed'))

    assert terminal.pick('p> ', ['only']) == 'typed'


@pytest.fixture
def without_fzf(monkeypatch):
    monkeypatch.setenv('PATH', '/nonexistent')


def answer_with(monkeypatch, text):
    monkeypatch.setattr(sys, 'stdin', io.StringIO(text))


@pytest.mark.usefixtures('without_fzf')
def test_pick_by_number_lists_the_options_and_returns_the_numbered_one(monkeypatch, capsys):
    answer_with(monkeypatch, '2\n')

    chosen = terminal.pick('go> ', ['first', 'second'])

    assert chosen == 'second'
    assert capsys.readouterr().err == '  1 first\n  2 second\ngo> '


@pytest.mark.usefixtures('without_fzf')
def test_pick_by_number_returns_a_typed_name_as_it_is(monkeypatch):
    answer_with(monkeypatch, 'brand-new\n')

    chosen = terminal.pick('p> ', ['first'])

    assert chosen == 'brand-new'


@pytest.mark.usefixtures('without_fzf')
def test_pick_by_number_returns_an_odd_digit_as_typed(monkeypatch):
    answer_with(monkeypatch, '\u00b2\n')

    chosen = terminal.pick('p> ', ['first'])

    assert chosen == '\u00b2'


@pytest.mark.usefixtures('without_fzf')
def test_pick_by_number_returns_a_number_out_of_range_as_typed(monkeypatch):
    answer_with(monkeypatch, '99999\n')

    chosen = terminal.pick('p> ', ['first'])

    assert chosen == '99999'


@pytest.mark.usefixtures('without_fzf')
def test_pick_by_number_filters_by_the_query_ignoring_case(monkeypatch, capsys):
    answer_with(monkeypatch, '1\n')

    chosen = terminal.pick('p> ', ['Alpha', 'beta', 'ALPHABET'], 'alpha')

    assert chosen == 'Alpha'
    assert capsys.readouterr().err == '  1 Alpha\n  2 ALPHABET\np> '


@pytest.mark.parametrize('typed', ['\n', ''])
@pytest.mark.usefixtures('without_fzf')
def test_pick_by_number_exits_with_130_on_an_empty_or_missing_answer(monkeypatch, typed):
    answer_with(monkeypatch, typed)

    with pytest.raises(SystemExit) as raised:
        terminal.pick('p> ', ['first'])

    assert raised.value.code == terminal.EXIT_CANCELLED
