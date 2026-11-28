import subprocess
import sys

import pytest

import notex
from notex import cli, scaffold, sessions, terminal

MODULES = [notex, cli, scaffold, sessions, terminal]


@pytest.mark.parametrize('module', MODULES, ids=lambda module: module.__name__)
def test_every_name_in_all_exists(module):
    missing = [name for name in module.__all__ if not hasattr(module, name)]

    assert missing == [], f'{module.__name__} promises names it does not define'


@pytest.mark.parametrize('module', MODULES, ids=lambda module: module.__name__)
def test_all_lists_no_private_names(module):
    """__all__ is the API; a name starting with an underscore is this module's business."""
    assert [name for name in module.__all__ if name.startswith('_')] == []


def test_the_package_exports_exactly_the_two_library_modules():
    library = [*sessions.__all__, *scaffold.__all__]

    assert sorted(notex.__all__) == sorted(library)


def test_the_application_module_exports_only_its_entry_point():
    assert cli.__all__ == ['main']


def test_importing_the_package_does_not_load_the_application():
    """`import notex` must not pull in argv parsing, the picker or anything that prints."""
    probe = 'import sys, notex; print(sorted(m for m in sys.modules if m.startswith("notex")))'

    loaded = subprocess.run(
        [sys.executable, '-c', probe], capture_output=True, text=True, check=True
    ).stdout

    assert 'notex.cli' not in loaded
    assert 'notex.terminal' not in loaded
