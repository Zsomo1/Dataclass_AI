import dataclasses

import pytest

from rowbinder import RecordLoader, FieldParseError


@dataclasses.dataclass
class PersonWithAliases:
    full_name: str = dataclasses.field(metadata={'aliases': ['Full Name', 'Nev']})
    years: int = dataclasses.field(metadata={'aliases': ['Kor']})


@dataclasses.dataclass
class PersonWithAliasAndDefault:
    full_name: str
    years: int = dataclasses.field(default=18, metadata={'aliases': ['Kor']})


@dataclasses.dataclass
class PersonWithoutAliases:
    full_name: str
    years: int


def write_csv(tmp_path, text):
    path = tmp_path / 'people.csv'
    path.write_text(text, encoding='utf-8')
    return path


def read_all(path, cls, **kwargs):
    with open(path, newline='', encoding='utf-8') as f:
        return list(RecordLoader(f, cls, **kwargs))


def test_alias_exact_match(tmp_path):
    path = write_csv(tmp_path, 'Full Name,Kor\nAnna,31\n')

    items = read_all(path, PersonWithAliases)

    assert len(items) == 1
    assert items[0].full_name == 'Anna'
    assert items[0].years == 31


def test_alias_is_case_insensitive(tmp_path):
    path = write_csv(tmp_path, 'FULL NAME,kor\nAnna,31\n')

    items = read_all(path, PersonWithAliases)

    assert items[0].full_name == 'Anna'
    assert items[0].years == 31


def test_alias_ignores_surrounding_and_repeated_spaces(tmp_path):
    path = write_csv(tmp_path, '  full   name  , KOR \nAnna,31\n')

    items = read_all(path, PersonWithAliases)

    assert items[0].full_name == 'Anna'
    assert items[0].years == 31


def test_alias_ignores_missing_spaces(tmp_path):
    path = write_csv(tmp_path, 'FullName,Kor\nAnna,31\n')

    items = read_all(path, PersonWithAliases)

    assert items[0].full_name == 'Anna'


def test_second_alias_is_recognized(tmp_path):
    path = write_csv(tmp_path, 'nev,Kor\nAnna,31\n')

    items = read_all(path, PersonWithAliases)

    assert items[0].full_name == 'Anna'


def test_field_name_is_still_accepted(tmp_path):
    path = write_csv(tmp_path, 'full_name,years\nAnna,31\n')

    items = read_all(path, PersonWithAliases)

    assert items[0].full_name == 'Anna'
    assert items[0].years == 31


def test_field_name_is_case_insensitive_when_aliases_given(tmp_path):
    path = write_csv(tmp_path, 'FULL_NAME,YEARS\nAnna,31\n')

    items = read_all(path, PersonWithAliases)

    assert items[0].full_name == 'Anna'
    assert items[0].years == 31


def test_aliases_with_multiple_rows(tmp_path):
    path = write_csv(tmp_path, 'Full Name,Kor\nAnna,31\nBela,27\n')

    items = read_all(path, PersonWithAliases)

    assert [(p.full_name, p.years) for p in items] == [('Anna', 31), ('Bela', 27)]


def test_field_name_and_alias_both_present_raises(tmp_path):
    path = write_csv(tmp_path, 'full_name,Full Name,Kor\nAnna,Anna,31\n')

    with pytest.raises(FieldParseError) as exc_info:
        read_all(path, PersonWithAliases)

    assert 'full_name' in str(exc_info.value)


def test_two_aliases_both_present_raises(tmp_path):
    path = write_csv(tmp_path, 'Full Name,Nev,Kor\nAnna,Anna,31\n')

    with pytest.raises(FieldParseError) as exc_info:
        read_all(path, PersonWithAliases)

    assert 'full_name' in str(exc_info.value)


def test_same_alias_in_different_case_twice_raises(tmp_path):
    path = write_csv(tmp_path, 'Full Name,full name,Kor\nAnna,Anna,31\n')

    with pytest.raises(FieldParseError):
        read_all(path, PersonWithAliases)


def test_no_matching_column_for_required_field_raises_keyerror(tmp_path):
    path = write_csv(tmp_path, 'Something,Kor\nAnna,31\n')

    with pytest.raises(KeyError):
        read_all(path, PersonWithAliases)


def test_no_matching_column_uses_default_value(tmp_path):
    path = write_csv(tmp_path, 'full_name\nAnna\n')

    items = read_all(path, PersonWithAliasAndDefault)

    assert items[0].years == 18


def test_alias_value_overrides_default_value(tmp_path):
    path = write_csv(tmp_path, 'full_name,KOR\nAnna,40\n')

    items = read_all(path, PersonWithAliasAndDefault)

    assert items[0].years == 40


def test_fields_without_aliases_are_unchanged(tmp_path):
    path = write_csv(tmp_path, 'FULL_NAME,YEARS\nAnna,31\n')

    with pytest.raises(KeyError):
        read_all(path, PersonWithoutAliases)


def test_link_has_priority_over_aliases(tmp_path):
    path = write_csv(tmp_path, 'Full Name,Other,Kor\nAnna,Bela,31\n')

    with open(path, newline='', encoding='utf-8') as f:
        loader = RecordLoader(f, PersonWithAliases)
        loader.link('Other').into('full_name')
        items = list(loader)

    assert items[0].full_name == 'Bela'
