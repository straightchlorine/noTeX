"""Creating a session folder, empty or started from a LaTeX template.

Copies the template, renames its main file to `<template>.tex` and fills the placeholders.
Paths and values come in as arguments; nothing prints, exits or reads the environment.
"""

import re
import shutil
from collections.abc import Mapping
from pathlib import Path

__all__ = ['TEMPLATE_MAIN_FILE', 'create_session', 'latex_escape']

# The file in every template that holds the document and its placeholders.
TEMPLATE_MAIN_FILE = 'template.tex'

# Placeholders in the main file look like <nTeX>[title]; the word between the brackets is
# the key into the values passed to create_session.
_PLACEHOLDER_PATTERN = re.compile(r'<nTeX>\[(\w+)\]')

# Characters LaTeX treats as commands. Those in _LATEX_NAMED_ESCAPES have no `\x` form and
# need a command; the rest are escaped with a backslash.
_LATEX_SPECIAL_CHARACTERS = re.compile(r'[\\&%$#_{}~^]')
_LATEX_NAMED_ESCAPES = {
    '\\': r'\textbackslash{}',
    '~': r'\textasciitilde{}',
    '^': r'\textasciicircum{}',
}


def create_session(folder: Path, template: Path | None, values: Mapping[str, str]) -> None:
    """Create the session `folder`: empty, or copied from the `template` directory.

    The values fill the placeholders of the template's main file. An existing folder is
    refused rather than emptied, and a failed attempt leaves nothing behind, so the caller
    sees what went wrong and keeps whatever was already on disk.
    """
    # mkdir is the claim on the folder: an existing one fails here, before anything is
    # written, and a folder made by this call is the only one the cleanup below may remove
    folder.mkdir(parents=True)

    try:
        if template is not None:
            _copy_template(template, folder, values)
    except (OSError, UnicodeError):
        shutil.rmtree(folder, ignore_errors=True)
        raise


def latex_escape(text: str) -> str:
    """Escape the characters LaTeX treats as commands, so `text` is typeset as written."""
    return _LATEX_SPECIAL_CHARACTERS.sub(_escape_character, text)


def _copy_template(template: Path, folder: Path, values: Mapping[str, str]) -> None:
    """Copy the template into the empty `folder`, name its main file after it, fill it in."""
    # a copied template must not drag its own .git along; the folder is already there
    shutil.copytree(template, folder, dirs_exist_ok=True, ignore=shutil.ignore_patterns('.git'))

    unnamed_main_file = folder / TEMPLATE_MAIN_FILE
    main_file = folder / f'{template.name}.tex'
    if unnamed_main_file.exists() and unnamed_main_file != main_file:
        unnamed_main_file.rename(main_file)
    if main_file.exists():
        _fill_placeholders(main_file, values)


def _fill_placeholders(main_file: Path, values: Mapping[str, str]) -> None:
    """Replace the known placeholders in a file, escaped for LaTeX; others stay as they are."""
    text = main_file.read_text(encoding='utf-8')
    filled = _PLACEHOLDER_PATTERN.sub(lambda match: _value_for(match, values), text)
    main_file.write_text(filled, encoding='utf-8')


def _value_for(placeholder: re.Match[str], values: Mapping[str, str]) -> str:
    """Return the escaped value for a placeholder, or the placeholder itself if unknown."""
    key = placeholder[1]
    if key not in values:
        return placeholder[0]
    return latex_escape(values[key])


def _escape_character(match: re.Match[str]) -> str:
    """Return the LaTeX spelling of one special character."""
    character = match[0]
    return _LATEX_NAMED_ESCAPES.get(character, '\\' + character)
