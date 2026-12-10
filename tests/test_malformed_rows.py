import dataclasses

import pytest

from rowbinder import RecordLoader, FieldParseError


@dataclasses.dataclass
class Person:
    full_name: str
    years: int


@dataclasses.dataclass
class PersonWithEmail:
    full_name: str
    email: str = 'not given'


def write_csv(tmp_path, text):
    path = tmp_path / 'people.csv'
    path.write_text(text, encoding='utf-8')
    return path


def read_all(path, cls, **kwargs):
    with open(path, newline='', encoding='utf-8') as f:
        return list(RecordLoader(f, cls, **kwargs))


def test_well_formed_rows_are_read(tmp_path):
    path = write_csv(tmp_path, 'full_name,years\nAnna,31\nBela,27\n')

    items = read_all(path, Person)

    assert [(p.full_name, p.years) for p in items] == [('Anna', 31), ('Bela', 27)]


def test_row_with_more_values_raises(tmp_path):
    path = write_csv(tmp_path, 'full_name,years\nAnna,31,extra\n')

    with pytest.raises(FieldParseError) as exc_info:
        read_all(path, Person)

    assert exc_info.value.line_number == 2


def test_rows_before_the_malformed_row_are_returned(tmp_path):
    path = write_csv(tmp_path, 'full_name,years\nAnna,31\nBela,27,extra\n')

    with open(path, newline='', encoding='utf-8') as f:
        loader = RecordLoader(f, Person)
        first = next(loader)
        assert first.full_name == 'Anna'
        assert first.years == 31

        with pytest.raises(FieldParseError) as exc_info:
            next(loader)

    assert exc_info.value.line_number == 3
    assert '3' in str(exc_info.value)


def test_row_with_fewer_values_raises(tmp_path):
    path = write_csv(tmp_path, 'full_name,email\nAnna,anna@example.com\nBela\n')

    with open(path, newline='', encoding='utf-8') as f:
        loader = RecordLoader(f, PersonWithEmail)
        assert next(loader).email == 'anna@example.com'

        with pytest.raises(FieldParseError) as exc_info:
            next(loader)

    assert exc_info.value.line_number == 3


def test_fewer_values_raises_even_with_restval(tmp_path):
    path = write_csv(tmp_path, 'full_name,email\nBela\n')

    with pytest.raises(FieldParseError):
        read_all(path, PersonWithEmail, restval='x@example.com')


def test_more_values_raises_even_with_restkey(tmp_path):
    path = write_csv(tmp_path, 'full_name,years\nAnna,31,extra\n')

    with pytest.raises(FieldParseError):
        read_all(path, Person, restkey='rest')


def test_empty_last_value_is_not_malformed(tmp_path):
    path = write_csv(tmp_path, 'full_name,email\nAnna,\n')

    items = read_all(path, PersonWithEmail)

    assert items[0].full_name == 'Anna'
    assert items[0].email == 'not given'


def test_comma_inside_quotes_is_not_malformed(tmp_path):
    path = write_csv(tmp_path, 'full_name,years\n"Doe, John",31\n')

    items = read_all(path, Person)

    assert items[0].full_name == 'Doe, John'
    assert items[0].years == 31


def test_blank_lines_are_skipped(tmp_path):
    path = write_csv(tmp_path, 'full_name,years\nAnna,31\n\nBela,27\n')

    items = read_all(path, Person)

    assert len(items) == 2


def test_explicit_fieldnames_are_used_for_the_check(tmp_path):
    path = write_csv(tmp_path, 'Anna,31\nBela,27,extra\n')

    with open(path, newline='', encoding='utf-8') as f:
        loader = RecordLoader(f, Person, fieldnames=['full_name', 'years'])
        assert next(loader).full_name == 'Anna'

        with pytest.raises(FieldParseError) as exc_info:
            next(loader)

    assert exc_info.value.line_number == 2
