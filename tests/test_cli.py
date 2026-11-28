import re
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from notex import cli


def run_failing(arguments):
    """Run notex expecting it to exit; return the exit status."""
    with pytest.raises(SystemExit) as raised:
        cli.main(arguments)
    return raised.value.code


def printed_path(capsys):
    return Path(capsys.readouterr().out.strip())


def make_overview_tree(root, make_folders):
    make_folders(
        root,
        'm/1_term/ai-usage/01-Sun-11-Oct-2026',
        'm/1_term/ai-usage/02-Sat-14-Nov-2026',
        'm/1_term/java',
        'm/1_term/nlp/01-Sun-11-Oct-2026',
    )


OVERVIEW_WITHOUT_COLOURS = [
    'm/1_term',
    'SUBJECT   SESSIONS  LAST',
    'ai-usage         2  14 Nov 2026',
    'java             0  -',
    'nlp              1  11 Oct 2026',
]


# new: what gets created


def test_new_with_a_template_names_the_folder_and_fills_the_template(
    root, make_folders, today_stamp, author, capsys
):
    make_folders(root, 'm/2_term/nlp/1-Thu-09-Mar-2023-note', 'm/2_term/nlp/21-Mar-Sat-2026')
    make_folders(root, 'm/2_term/nlp/01-25-Oct-Sun-2026')

    cli.main(['new', '-T', 'm/2_term', 'nlp', '-t', 'note'])

    stdout = capsys.readouterr().out
    created = Path(stdout.strip())
    assert stdout == f'{created}\n'
    assert created.name == f'04-{today_stamp}-note'
    assert (created / 'sub/macros.tex').read_text() == 'macros'
    assert not (created / 'template.tex').exists()
    assert (created / 'note.tex').read_text() == f'nlp|{author}||<nTeX>[other]'


def test_new_without_a_template_makes_an_empty_folder(root, make_folders, today_stamp, capsys):
    make_folders(root, 'm/2_term/bare')

    cli.main(['new', '-T', 'm/2_term', 'bare'])

    created = printed_path(capsys)
    assert created.name == f'01-{today_stamp}'
    assert list(created.iterdir()) == []


def test_new_treats_the_template_none_as_no_template(root, make_folders, today_stamp, capsys):
    make_folders(root, 'm/2_term/bare')

    cli.main(['new', '-T', 'm/2_term', 'bare', '-t', 'none'])

    assert printed_path(capsys).name == f'01-{today_stamp}'


def test_new_continues_the_counter_past_existing_sessions(root, make_folders, capsys):
    make_folders(root, 'm/1_term/s/01-Sun-11-Oct-2026', 'm/1_term/s/03-Mon-12-Oct-2026')

    cli.main(['new', '-T', 'm/1_term', 's'])

    assert printed_path(capsys).name.startswith('04-')


def test_new_puts_the_session_in_the_kind_folder(root, make_folders, today_stamp, capsys):
    make_folders(root, 'm/1_term/s/lecture/01-Sun-11-Oct-2026')

    cli.main(['new', '-T', 'm/1_term', 's', '-k', 'lecture'])

    assert printed_path(capsys) == root / f'm/1_term/s/lecture/02-{today_stamp}'


def test_new_treats_the_kind_dot_as_the_subject_itself(root, make_folders, today_stamp, capsys):
    make_folders(root, 'm/1_term/s/lecture/01-Sun-11-Oct-2026')

    cli.main(['new', '-T', 'm/1_term', 's', '-k', '.'])

    assert printed_path(capsys) == root / f'm/1_term/s/01-{today_stamp}'


def test_new_asks_for_the_kind_folder_when_the_subject_has_one(
    root, make_folders, today_stamp, monkeypatch, capsys
):
    make_folders(root, 'm/1_term/s/lecture/01-Sun-11-Oct-2026')
    answers = {'subject> ': 's', 'where> ': 'lecture', 'template> ': 'none'}
    monkeypatch.setattr('notex.terminal.pick', lambda prompt, _options, _query='': answers[prompt])

    cli.main(['new', '-T', 'm/1_term'])

    assert printed_path(capsys) == root / f'm/1_term/s/lecture/02-{today_stamp}'


def test_new_fills_the_affiliation_from_the_environment(
    root, make_folders, author, monkeypatch, capsys
):
    make_folders(root, 'm/1_term/s')
    monkeypatch.setenv('NOTEX_AFFILIATION', 'WSB & Co')

    cli.main(['new', '-T', 'm/1_term', 's', '-t', 'note'])

    created = printed_path(capsys)
    assert (created / 'note.tex').read_text() == rf's|{author}|WSB \& Co|<nTeX>[other]'


def test_new_escapes_the_author_for_latex(root, make_folders, monkeypatch, capsys):
    make_folders(root, 'm/1_term/s')
    monkeypatch.setenv('NOTEX_AUTHOR', 'Ada & Co_1')

    cli.main(['new', '-T', 'm/1_term', 's', '-t', 'note'])

    created = printed_path(capsys)
    assert (created / 'note.tex').read_text().split('|')[1] == r'Ada \& Co\_1'


def test_author_falls_back_to_git_when_notex_author_is_unset(
    root, make_folders, monkeypatch, capsys
):
    make_folders(root, 'm/1_term/s')
    monkeypatch.delenv('NOTEX_AUTHOR')
    monkeypatch.setattr(cli, '_git_user_name', lambda: 'Grace Hopper')

    cli.main(['new', '-T', 'm/1_term', 's', '-t', 'note'])

    assert (printed_path(capsys) / 'note.tex').read_text().split('|')[1] == 'Grace Hopper'


def test_author_falls_back_to_the_login_name_when_git_has_no_user_name(
    root, make_folders, monkeypatch, capsys
):
    make_folders(root, 'm/1_term/s')
    monkeypatch.delenv('NOTEX_AUTHOR')
    monkeypatch.setenv('USER', 'ada')
    monkeypatch.setattr(cli, '_git_user_name', lambda: '')

    cli.main(['new', '-T', 'm/1_term', 's', '-t', 'note'])

    assert (printed_path(capsys) / 'note.tex').read_text().split('|')[1] == 'ada'


def test_git_user_name_strips_the_answer_of_git(monkeypatch):
    monkeypatch.setattr(
        cli.subprocess, 'run', Mock(return_value=SimpleNamespace(stdout=' Ada \n'))
    )

    assert cli._git_user_name() == 'Ada'


def test_git_user_name_is_empty_when_git_is_missing(monkeypatch):
    monkeypatch.setattr(cli.subprocess, 'run', Mock(side_effect=OSError('no git')))

    assert cli._git_user_name() == ''


def test_new_turns_dashes_and_underscores_of_the_subject_into_spaces_in_the_title(
    root, make_folders, capsys
):
    make_folders(root, 'm/1_term')

    cli.main(['new', '-T', 'm/1_term', 'signals_and-systems', '-t', 'note'])

    created = printed_path(capsys)
    assert (created / 'note.tex').read_text().split('|')[0] == 'signals and systems'


def test_new_works_with_the_bundled_templates(root, make_folders, monkeypatch, capsys):
    monkeypatch.delenv('NOTEX_TEMPLATES')
    bundled = cli._templates_dir()
    if not (bundled / 'note/template.tex').exists():
        pytest.skip('templates submodule not checked out')
    make_folders(root, 'm/1_term')

    cli.main(['new', '-T', 'm/1_term', 'x', '-t', 'note'])

    created = printed_path(capsys)
    assert '<nTeX>[' not in (created / 'note.tex').read_text(encoding='utf-8')


@pytest.mark.usefixtures('pick_first_option')
def test_new_does_not_resolve_a_symlinked_root(make_folders, tmp_path, monkeypatch, capsys):
    real_root = tmp_path / 'real'
    link = tmp_path / 'link'
    make_folders(real_root, 'm/1_term/s')
    link.symlink_to(real_root)
    monkeypatch.setenv('NOTEX_ROOT', str(link))

    cli.main(['new', '-T', 'm/1_term', 's'])
    created = capsys.readouterr().out.strip()

    cli.main(['go'])
    chosen = capsys.readouterr().out.strip()

    assert created.startswith(f'{link}/')
    assert Path(created).is_dir()
    assert chosen.startswith(f'{link}/')
    assert Path(chosen).is_dir()


# new: subjects and terms that do not exist yet


@pytest.mark.usefixtures('no_picker')
def test_new_creates_an_unknown_subject_without_asking(root, make_folders, today_stamp, capsys):
    make_folders(root, 'm/2_term/a')

    cli.main(['new', '-T', 'm/2_term', 'fresh'])

    captured = capsys.readouterr()
    assert (root / 'm/2_term/fresh' / f'01-{today_stamp}').is_dir()
    assert '[ INFO ] new subject m/2_term/fresh' in captured.err


def test_new_creates_a_missing_term(root, today_stamp, capsys):
    cli.main(['new', '-T', 'm/3_term', 'x'])

    captured = capsys.readouterr()
    assert '[ INFO ] new term m/3_term' in captured.err
    assert (root / 'm/3_term/x' / f'01-{today_stamp}').is_dir()


def test_new_reports_term_then_subject_then_the_created_folder(capsys):
    cli.main(['new', '-T', 'm/3_term', 'x'])

    stderr = capsys.readouterr().err

    assert stderr.index('new term') < stderr.index('new subject') < stderr.index('created')


def test_new_says_created_with_the_path_on_stderr_and_only_the_path_on_stdout(
    root, make_folders, today_stamp, capsys
):
    make_folders(root, 'm/1_term/s')

    cli.main(['new', '-T', 'm/1_term', 's'])

    captured = capsys.readouterr()
    assert f'[  OK  ] created m/1_term/s/01-{today_stamp}' in captured.err
    assert captured.out == f'{root}/m/1_term/s/01-{today_stamp}\n'


def test_new_without_a_term_option_uses_the_term_with_the_newest_session(
    root, make_folders, today_stamp, capsys
):
    make_folders(root, 'm/1_term/s/01-Sun-11-Oct-2026', 'm/2_term/s/1-Thu-09-Mar-2023-note')

    cli.main(['new', 's'])

    assert printed_path(capsys) == root / f'm/1_term/s/02-{today_stamp}'


def test_new_without_any_term_says_where_it_looked(root, capsys):
    status = run_failing(['new', 'x'])

    assert status == 1
    assert capsys.readouterr().err == f'Error: no */*_term dirs under {root}\n'


# new: refused input


@pytest.mark.parametrize(
    'arguments',
    [
        pytest.param(['new', '-T', 'm/1_term', '../x'], id='subject-with-dotdot'),
        pytest.param(['new', '-T', 'm/1_term', 'a/b'], id='subject-with-slash'),
        pytest.param(['new', '-T', 'm/1_term', 's', '-k', '../k'], id='kind-with-dotdot'),
        pytest.param(['new', '-T', '../../out', 'x'], id='term-outside-root'),
    ],
)
def test_new_rejects_names_that_lead_out_of_the_root(
    root, make_folders, tmp_path, arguments, capsys
):
    make_folders(root, 'm/1_term/s')

    status = run_failing(arguments)

    assert status == 1
    assert capsys.readouterr().err.startswith('Error: ')
    assert not (tmp_path / 'out').exists()
    assert not (root / 'm/1_term/x').exists()
    assert list((root / 'm/1_term/s').iterdir()) == []
    assert not (root.parent / 'x').exists()


def test_new_names_the_offending_value_when_it_rejects_a_subject(root, make_folders, capsys):
    make_folders(root, 'm/1_term')

    run_failing(['new', '-T', 'm/1_term', 'a/b'])

    expected = "Error: invalid subject 'a/b': must be a single folder name\n"
    assert capsys.readouterr().err == expected


def test_new_refuses_a_session_path_that_is_already_taken(root, make_folders, today_stamp, capsys):
    make_folders(root, 'm/1_term/s')
    # a stray file is not a session, so the next name is 01 and the file already has it
    (root / 'm/1_term/s' / f'01-{today_stamp}').write_text('not a session')

    status = run_failing(['new', '-T', 'm/1_term', 's'])

    assert status == 1
    assert capsys.readouterr().err == f'Error: {root}/m/1_term/s/01-{today_stamp} already exists\n'


def test_new_rejects_a_term_outside_the_root_by_name(root, capsys):
    run_failing(['new', '-T', '../../out', 'x'])

    assert capsys.readouterr().err == f"Error: term '../../out' is outside {root}\n"


def test_new_validates_names_picked_from_the_prompt(root, make_folders, monkeypatch):
    make_folders(root, 'm/1_term/s')
    monkeypatch.setattr('notex.terminal.pick', lambda *_arguments, **_keywords: '../evil')

    with pytest.raises(SystemExit):
        cli.main(['new', '-T', 'm/1_term'])

    assert not (root / 'm/evil').exists()


def test_new_rejects_an_unknown_template_and_creates_nothing(root, make_folders, capsys):
    make_folders(root, 'm/1_term/s')

    status = run_failing(['new', '-T', 'm/1_term', 's', '-t', 'nope'])

    assert status == 1
    assert capsys.readouterr().err == "Error: unknown template 'nope'; available: note\n"
    assert list((root / 'm/1_term/s').iterdir()) == []


def test_new_prints_no_info_line_when_it_fails_before_creating_anything(
    root, make_folders, capsys
):
    make_folders(root, 'm/2_term/a')

    status = run_failing(['new', '-T', 'm/2_term', 'nlp2', '-t', 'nope'])

    stderr = capsys.readouterr().err
    assert status == 1
    assert 'Error:' in stderr
    assert '[ INFO ]' not in stderr
    assert not (root / 'm/2_term/nlp2').exists()


# new: filesystem failures while creating the folder


def test_new_reports_a_failed_plain_mkdir_cleanly(
    root, make_folders, today_stamp, monkeypatch, capsys
):
    make_folders(root, 'm/1_term/s')

    monkeypatch.setattr(Path, 'mkdir', Mock(side_effect=PermissionError('read-only file system')))

    status = run_failing(['new', '-T', 'm/1_term', 's'])

    captured = capsys.readouterr()
    assert status == 1
    expected = f'Error: cannot create m/1_term/s/01-{today_stamp}: read-only file system\n'
    assert captured.err == expected
    assert captured.out == ''
    assert list((root / 'm/1_term/s').iterdir()) == []


def test_new_reports_a_failed_template_copy_cleanly(
    root, make_folders, today_stamp, monkeypatch, capsys
):
    make_folders(root, 'm/1_term/s')

    monkeypatch.setattr('shutil.copytree', Mock(side_effect=OSError('disk full')))

    status = run_failing(['new', '-T', 'm/1_term', 's', '-t', 'note'])

    captured = capsys.readouterr()
    assert status == 1
    assert captured.err == f'Error: cannot create m/1_term/s/01-{today_stamp}-note: disk full\n'
    assert list((root / 'm/1_term/s').iterdir()) == []


def test_new_removes_the_partial_copy_when_the_rename_fails(
    root, make_folders, monkeypatch, capsys
):
    make_folders(root, 'm/1_term/s')

    monkeypatch.setattr(Path, 'rename', Mock(side_effect=OSError('nope')))

    status = run_failing(['new', '-T', 'm/1_term', 's', '-t', 'note'])

    assert status == 1
    assert capsys.readouterr().err.startswith('Error: cannot create m/1_term/s/')
    assert list((root / 'm/1_term/s').iterdir()) == []


def test_new_prints_no_info_line_when_creating_the_folder_fails(monkeypatch, capsys):
    monkeypatch.setattr(Path, 'mkdir', Mock(side_effect=OSError('nope')))

    run_failing(['new', '-T', 'm/3_term', 'x'])

    assert '[ INFO ]' not in capsys.readouterr().err


# ls


def test_ls_lists_the_sessions_of_matching_subjects_with_their_paths(root, make_folders, capsys):
    make_folders(
        root, 'm/1_term/a/01-Sun-11-Oct-2026', 'm/1_term/a/02-Mon-12-Oct-2026', 'm/1_term/b'
    )

    cli.main(['ls', '-T', 'm/1_term', 'a'])

    assert capsys.readouterr().out.splitlines() == [
        'm/1_term/a/01-Sun-11-Oct-2026',
        'm/1_term/a/02-Mon-12-Oct-2026',
    ]


def test_ls_matches_the_subject_text_anywhere_in_the_name(root, make_folders, capsys):
    make_folders(root, 'm/1_term/nlp/01-Sun-11-Oct-2026', 'm/1_term/java/01-Sun-11-Oct-2026')

    cli.main(['ls', '-T', 'm/1_term', 'l'])

    assert capsys.readouterr().out.splitlines() == ['m/1_term/nlp/01-Sun-11-Oct-2026']


def test_ls_orders_sessions_by_date_across_subjects(root, make_folders, capsys):
    make_folders(root, 'm/1_term/a1/01-Sun-11-Oct-2026', 'm/1_term/a2/01-Sat-10-Oct-2026')

    cli.main(['ls', '-T', 'm/1_term', 'a'])

    assert capsys.readouterr().out.splitlines() == [
        'm/1_term/a2/01-Sat-10-Oct-2026',
        'm/1_term/a1/01-Sun-11-Oct-2026',
    ]


def test_ls_warns_when_no_subject_matches(root, make_folders, capsys):
    make_overview_tree(root, make_folders)

    cli.main(['ls', '-T', 'm/1_term', 'zzz'])

    captured = capsys.readouterr()
    assert captured.out == ''
    assert "[ WARN ] no sessions in subjects matching 'zzz' in m/1_term" in captured.err


def test_ls_fails_for_a_missing_term(capsys):
    status = run_failing(['ls', '-T', 'm/9_term'])

    assert status == 1
    assert 'Error: no such term' in capsys.readouterr().err


def test_ls_overview_is_a_plain_table_when_not_on_a_terminal(root, make_folders, capsys):
    make_overview_tree(root, make_folders)

    cli.main(['ls', '-T', 'm/1_term'])

    captured = capsys.readouterr()
    assert captured.out.splitlines() == OVERVIEW_WITHOUT_COLOURS
    assert '\x1b' not in captured.out + captured.err


def test_ls_overview_colours_the_table_on_a_terminal(
    root, make_folders, monkeypatch, terminal_stream
):
    make_overview_tree(root, make_folders)
    monkeypatch.delenv('NO_COLOR', raising=False)
    monkeypatch.setenv('TERM', 'xterm')
    monkeypatch.setattr(sys, 'stdout', terminal_stream)

    cli.main(['ls', '-T', 'm/1_term'])

    output = terminal_stream.getvalue()
    assert re.sub(r'\x1b\[[0-9;]*m', '', output).splitlines() == OVERVIEW_WITHOUT_COLOURS
    assert '\x1b[1;36mm/1_term\x1b[0m' in output
    assert '\x1b[1mSUBJECT ' in output
    assert '\x1b[32m14 Nov 2026\x1b[0m' in output
    assert '\x1b[2m11 Oct 2026\x1b[0m' in output
    assert '\x1b[2mjava    ' in output


def test_ls_overview_of_the_term_with_the_newest_session_needs_no_option(
    root, make_folders, capsys
):
    make_overview_tree(root, make_folders)

    cli.main(['ls'])

    assert capsys.readouterr().out.splitlines() == OVERVIEW_WITHOUT_COLOURS


# go


@pytest.mark.usefixtures('no_picker')
def test_go_says_so_when_there_is_nothing_to_pick(root, capsys):
    status = run_failing(['go'])

    assert status == 1
    assert capsys.readouterr().err == f'Error: no sessions or subjects under {root}\n'


@pytest.mark.usefixtures('pick_first_option')
def test_go_prints_the_path_of_the_picked_session(root, make_folders, capsys):
    make_folders(root, 'm/1_term/a/01-Sun-11-Oct-2026')

    cli.main(['go'])

    assert capsys.readouterr().out == f'{root}/m/1_term/a/01-Sun-11-Oct-2026\n'


def test_go_offers_sessions_newest_first_then_subjects(root, make_folders, monkeypatch):
    make_folders(
        root,
        'm/1_term/a/01-Sun-11-Oct-2026',
        'm/1_term/a/02-Sat-14-Nov-2026',
        'b/1_term/c/01-Mon-12-Oct-2026',
    )
    offered = {}

    def record_and_choose_first(prompt, options, query=''):
        offered.update(prompt=prompt, options=options, query=query)
        return options[0]

    monkeypatch.setattr('notex.terminal.pick', record_and_choose_first)

    cli.main(['go', 'oct'])

    assert offered['prompt'] == 'go> '
    assert offered['query'] == 'oct'
    assert offered['options'] == [
        'm/1_term/a/02-Sat-14-Nov-2026',
        'b/1_term/c/01-Mon-12-Oct-2026',
        'm/1_term/a/01-Sun-11-Oct-2026',
        'b/1_term/c',
        'm/1_term/a',
    ]


def test_go_refuses_an_answer_that_is_not_a_folder(root, make_folders, monkeypatch, capsys):
    make_folders(root, 'm/1_term/a')
    monkeypatch.setattr('notex.terminal.pick', lambda *_arguments, **_keywords: 'typo')

    status = run_failing(['go'])

    assert status == 1
    assert capsys.readouterr().err == f'Error: not a directory: {root}/typo\n'


def test_go_refuses_a_folder_outside_the_root(root, make_folders, tmp_path, monkeypatch, capsys):
    make_folders(root, 'm/1_term/a')
    (tmp_path / 'outside').mkdir()
    monkeypatch.setattr('notex.terminal.pick', lambda *_arguments, **_keywords: '../outside')

    status = run_failing(['go'])

    assert status == 1
    assert capsys.readouterr().err == f'Error: not inside {root}: {root}/../outside\n'


# parser


def test_the_help_explains_the_default_command_and_the_environment_settings():
    help_text = cli._build_parser().format_help()

    assert 'without a command' in help_text.lower()
    assert 'NOTEX_ROOT' in help_text


def test_every_argument_and_subcommand_has_a_help_text():
    parser = cli._build_parser()
    subcommands = next(action for action in parser._actions if action.dest == 'cmd').choices

    for name, subparser in subcommands.items():
        assert subparser.description, name
        for action in subparser._actions:
            assert action.help, (name, action.dest)


@pytest.mark.usefixtures('pick_first_option')
def test_main_runs_new_when_called_without_arguments(
    root, make_folders, monkeypatch, today_stamp, capsys
):
    make_folders(root, 'm/1_term/s/01-Sun-11-Oct-2026')
    monkeypatch.setattr(sys, 'argv', ['notex'])

    cli.main()

    assert capsys.readouterr().out.strip().endswith('/m/1_term/s/02-' + today_stamp)


def test_version_flag_prints_the_name_and_a_version(capsys):
    status = run_failing(['--version'])

    assert status == 0
    assert capsys.readouterr().out.startswith('notex ')
