import shutil
from pathlib import Path
from unittest.mock import Mock

import pytest

from notex import scaffold

VALUES = {'title': 'nlp', 'name': 'Ada', 'afilliation': ''}


def test_latex_escape_escapes_each_special_character_once():
    escaped = scaffold.latex_escape('a\\b~^')

    assert escaped == r'a\textbackslash{}b\textasciitilde{}\textasciicircum{}'


def test_latex_escape_puts_a_backslash_before_the_other_special_characters():
    escaped = scaffold.latex_escape('& % $ # _ { }')

    assert escaped == r'\& \% \$ \# \_ \{ \}'


def test_latex_escape_leaves_plain_text_alone():
    escaped = scaffold.latex_escape('Ada Lovelace')

    assert escaped == 'Ada Lovelace'


def test_create_session_without_a_template_makes_an_empty_folder(tmp_path):
    folder = tmp_path / 'subject' / '01-Sun-11-Oct-2026'

    scaffold.create_session(folder, None, {})

    assert folder.is_dir()
    assert list(folder.iterdir()) == []


def test_create_session_copies_the_template_and_renames_its_main_file(tmp_path, templates):
    folder = tmp_path / '01-Sun-11-Oct-2026-note'

    scaffold.create_session(folder, templates / 'note', VALUES)

    assert (folder / 'sub' / 'macros.tex').read_text() == 'macros'
    assert not (folder / 'template.tex').exists()
    assert (folder / 'note.tex').exists()


def test_create_session_fills_the_known_placeholders_and_keeps_the_others(tmp_path, templates):
    folder = tmp_path / 'session'

    scaffold.create_session(folder, templates / 'note', VALUES)

    assert (folder / 'note.tex').read_text() == 'nlp|Ada||<nTeX>[other]'


def test_create_session_escapes_values_for_latex(tmp_path, templates):
    folder = tmp_path / 'session'
    values = {**VALUES, 'name': 'Ada & Co_1'}

    scaffold.create_session(folder, templates / 'note', values)

    assert (folder / 'note.tex').read_text().split('|')[1] == r'Ada \& Co\_1'


def test_create_session_makes_the_missing_parents_for_a_template(tmp_path, templates):
    folder = tmp_path / 'degree' / 'term' / 'subject' / '01-Sun-11-Oct-2026-note'

    scaffold.create_session(folder, templates / 'note', VALUES)

    assert (folder / 'note.tex').read_text() == 'nlp|Ada||<nTeX>[other]'


def test_create_session_does_not_copy_git_metadata(tmp_path, templates):
    (templates / 'note' / '.git').write_text('gitdir: elsewhere')
    folder = tmp_path / 'session'

    scaffold.create_session(folder, templates / 'note', VALUES)

    assert not (folder / '.git').exists()


def test_create_session_leaves_a_template_without_a_main_file_unfilled(tmp_path, templates):
    (templates / 'bare').mkdir()
    (templates / 'bare' / 'other.tex').write_text('<nTeX>[title] stays')
    folder = tmp_path / 'session'

    scaffold.create_session(folder, templates / 'bare', VALUES)

    assert (folder / 'other.tex').read_text() == '<nTeX>[title] stays'


def test_create_session_removes_the_folder_when_the_copy_fails(tmp_path, templates, monkeypatch):
    monkeypatch.setattr(shutil, 'copytree', Mock(side_effect=OSError('disk full')))
    folder = tmp_path / 'session'

    with pytest.raises(OSError, match='disk full'):
        scaffold.create_session(folder, templates / 'note', VALUES)

    assert not folder.exists()


def test_create_session_removes_the_partial_copy_when_the_rename_fails(
    tmp_path, templates, monkeypatch
):
    monkeypatch.setattr(Path, 'rename', Mock(side_effect=OSError('nope')))
    folder = tmp_path / 'session'

    with pytest.raises(OSError, match='nope'):
        scaffold.create_session(folder, templates / 'note', VALUES)

    assert not folder.exists()


def test_create_session_removes_the_partial_copy_when_the_main_file_is_not_utf8(
    tmp_path, templates
):
    (templates / 'note' / 'template.tex').write_bytes(b'\xff\xfe not utf-8')
    folder = tmp_path / 'session'

    with pytest.raises(UnicodeError):
        scaffold.create_session(folder, templates / 'note', VALUES)

    assert not folder.exists()


def test_create_session_raises_when_the_plain_folder_cannot_be_made(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, 'mkdir', Mock(side_effect=PermissionError('read-only')))
    folder = tmp_path / 'session'

    with pytest.raises(PermissionError):
        scaffold.create_session(folder, None, {})

    assert not folder.exists()


def test_create_session_refuses_an_existing_folder_and_keeps_its_contents(tmp_path):
    folder = tmp_path / 'session'
    folder.mkdir()
    (folder / 'notes.ipynb').write_text('work')

    with pytest.raises(FileExistsError):
        scaffold.create_session(folder, None, {})

    assert (folder / 'notes.ipynb').read_text() == 'work'


def test_create_session_refuses_an_existing_folder_before_copying_a_template(tmp_path, templates):
    folder = tmp_path / 'session'
    folder.mkdir()

    with pytest.raises(FileExistsError):
        scaffold.create_session(folder, templates / 'note', VALUES)

    assert list(folder.iterdir()) == []
