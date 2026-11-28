import datetime

import pytest

from notex import sessions


@pytest.mark.parametrize(
    ('name', 'expected'),
    [
        ('1-Thu-09-Mar-2023-note', datetime.date(2023, 3, 9)),
        ('01-Sun-11-Oct-2026', datetime.date(2026, 10, 11)),
        ('21-Mar-Sat-2026', datetime.date(2026, 3, 21)),
        ('01-25-Oct-Sun-2026', datetime.date(2026, 10, 25)),
        ('03-15-Nov-2026', datetime.date(2026, 11, 15)),
        ('2-Tue-03-October-2023-grand', datetime.date(2023, 10, 3)),
    ],
)
def test_session_date_reads_every_supported_folder_shape(name, expected):
    found = sessions.session_date(name)

    assert found == expected


@pytest.mark.parametrize('name', ['materials', 'jan2026', '01-Sun-31-Feb-2026'])
def test_session_date_is_none_for_names_that_are_not_sessions(name):
    found = sessions.session_date(name)

    assert found is None


@pytest.mark.parametrize(
    ('name', 'expected'),
    [
        ('01-Sun-11-Oct-2026', 1),
        ('1-Thu-09-Mar-2023-note', 1),
        ('01-25-Oct-Sun-2026', 1),
        ('03-15-Nov-2026', 3),
        ('21-Mar-Sat-2026', 0),
        ('Sun-11-Oct-2026', 0),
        ('materials', 0),
    ],
)
def test_explicit_counter_ignores_digits_that_are_the_day_of_the_month(name, expected):
    counter = sessions.explicit_counter(name)

    assert counter == expected


def test_find_sessions_yields_sessions_in_name_order(root, make_folders):
    make_folders(root, 'b/02-Mon-12-Oct-2026', 'b/01-Sun-11-Oct-2026')

    found = list(sessions.find_sessions(root / 'b'))

    assert [session.path.name for session in found] == [
        '01-Sun-11-Oct-2026',
        '02-Mon-12-Oct-2026',
    ]
    assert found[0].date == datetime.date(2026, 10, 11)


def test_find_sessions_skips_hidden_folders(root, make_folders):
    make_folders(root, 'a/.hidden/01-Sun-11-Oct-2026', 'a/.01-Sun-11-Oct-2026')

    found = list(sessions.find_sessions(root / 'a'))

    assert found == []


def test_find_sessions_stops_at_the_given_depth(root, make_folders):
    make_folders(root, 'a/labs/01-Sun-11-Oct-2026', 'a/02-Mon-12-Oct-2026')

    shallow = [session.path.name for session in sessions.find_sessions(root / 'a', depth=1)]
    deep = [session.path.name for session in sessions.find_sessions(root / 'a', depth=2)]

    assert shallow == ['02-Mon-12-Oct-2026']
    # children are visited in name order, and 02-... sorts before labs
    assert deep == ['02-Mon-12-Oct-2026', '01-Sun-11-Oct-2026']


def test_find_sessions_does_not_follow_symlinked_folders(root, make_folders, tmp_path):
    make_folders(tmp_path, 'elsewhere/01-Sun-11-Oct-2026')
    (root / 'a').mkdir()
    (root / 'a' / 'link').symlink_to(tmp_path / 'elsewhere')

    found = list(sessions.find_sessions(root / 'a'))

    assert found == []


def test_find_sessions_of_a_missing_folder_is_empty(root):
    found = list(sessions.find_sessions(root / 'missing'))

    assert found == []


def test_visible_subdirectories_skips_hidden_folders_and_files(root, make_folders):
    make_folders(root, 'term/b', 'term/a', 'term/.hidden')
    (root / 'term' / 'notes.txt').write_text('a file')

    listed = sessions.visible_subdirectories(root / 'term')

    assert [folder.name for folder in listed] == ['a', 'b']


def test_visible_subdirectories_of_a_missing_folder_is_empty(root):
    listed = sessions.visible_subdirectories(root / 'missing')

    assert listed == []


def test_kind_names_lists_only_folders_that_hold_sessions(root, make_folders):
    make_folders(root, 's/lecture/01-Sun-11-Oct-2026', 's/materials', 's/01-Sun-11-Oct-2026')

    kinds = sessions.kind_names(root / 's')

    assert kinds == ['lecture']


def test_term_folders_are_found_below_each_degree_and_sorted(root, make_folders):
    make_folders(root, 'm/2_term', 'm/1_term', 'b/1_term', 'm/other')
    (root / 'm' / '3_term').write_text('a file, not a term')

    terms = sessions.term_folders(root)

    assert terms == [root / 'b/1_term', root / 'm/1_term', root / 'm/2_term']


def test_newest_term_is_the_one_with_the_latest_session(root, make_folders):
    make_folders(
        root, 'm/1_term/a/01-Sun-11-Oct-2026', 'm/2_term/b/1-Thu-09-Mar-2023-note', 'm/3_term/c'
    )

    term = sessions.newest_term(root)

    assert term == root / 'm/1_term'


def test_newest_term_breaks_ties_by_path(root, make_folders):
    make_folders(root, 'm/2_term/a/01-Sun-11-Oct-2026', 'm/1_term/a/01-Sun-11-Oct-2026')

    term = sessions.newest_term(root)

    assert term == root / 'm/2_term'


def test_newest_term_is_none_without_terms(root):
    term = sessions.newest_term(root)

    assert term is None


TODAY = datetime.date(2026, 11, 15)


def test_next_session_name_starts_at_one_in_an_empty_folder(root):
    name = sessions.next_session_name(root / 'missing', None, TODAY)

    assert name == '01-Sun-15-Nov-2026'


def test_next_session_name_appends_the_template(root):
    name = sessions.next_session_name(root, 'note', TODAY)

    assert name == '01-Sun-15-Nov-2026-note'


def test_next_session_name_counts_the_sessions_present(root, make_folders):
    make_folders(
        root,
        'a/1-Thu-09-Mar-2023-note',
        'a/21-Mar-Sat-2026',
        'a/01-25-Oct-Sun-2026',
    )

    name = sessions.next_session_name(root / 'a', None, TODAY)

    assert name == '04-Sun-15-Nov-2026'


def test_next_session_name_continues_past_a_gap_in_the_counters(root, make_folders):
    make_folders(root, 'a/01-Sun-11-Oct-2026', 'a/03-Mon-12-Oct-2026')

    name = sessions.next_session_name(root / 'a', None, TODAY)

    assert name == '04-Sun-15-Nov-2026'


def test_next_session_name_ignores_folders_that_are_not_sessions(root, make_folders):
    make_folders(root, 'a/materials', 'a/.hidden')

    name = sessions.next_session_name(root / 'a', None, TODAY)

    assert name == '01-Sun-15-Nov-2026'
