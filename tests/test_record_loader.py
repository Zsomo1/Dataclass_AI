import pytest
import dataclasses

from datetime import datetime
from rowbinder import RecordLoader, FieldParseError

from .mocks import (
    Person,
    PersonWithOptionalYears,
    FlagRecord,
    FlagRecordNoneDefault,
    PersonWithInitFalse,
    PersonWithInitFalseAndDefault,
    PersonWithDefaultDatetime,
    PersonWithTaxCode,
    TaxCode,
    PersonWithContact,
)


def test_loader_with_non_dataclass(make_csv):
    csv_file = make_csv({'full_name': 'Person1', 'years': 40})

    class DummyPerson:
        pass

    with csv_file.open() as f:
        with pytest.raises(ValueError):
            RecordLoader(f, DummyPerson)


def test_loader_with_none_class(make_csv):
    csv_file = make_csv({'full_name': 'Person1', 'years': 40})

    with csv_file.open() as f:
        with pytest.raises(ValueError):
            RecordLoader(f, None)


def test_loader_with_none_file():
    with pytest.raises(ValueError):
        RecordLoader(None, Person)


def test_loader_with_correct_values(make_csv):
    csv_file = make_csv({'full_name': 'Person', 'years': 40})

    with csv_file.open() as f:
        loader = RecordLoader(f, Person)
        list(loader)


def test_loader_values(make_csv):
    csv_file = make_csv(
        [{'full_name': 'Person1', 'years': 40}, {'full_name': 'Person2', 'years': 30}]
    )

    with csv_file.open() as f:
        loader = RecordLoader(f, Person)
        items = list(loader)

        assert items and len(items) == 2

        for item in items:
            assert dataclasses.is_dataclass(item)

        person1, person2 = items[0], items[1]

        assert person1.full_name == 'Person1'
        assert person1.years == 40

        assert person2.full_name == 'Person2'
        assert person2.years == 30


def test_csv_header_items_with_spaces(make_csv):
    csv_file = make_csv({'  full_name': 'Person1', 'years   ': 40})

    with csv_file.open() as f:
        loader = RecordLoader(f, Person)
        items = list(loader)

        assert items and len(items) > 0

        person = items[0]

        assert person.full_name == 'Person1'
        assert person.years == 40


def test_csv_header_items_with_spaces_together_with_skipinitialspaces(make_csv):
    csv_file = make_csv({'  full_name': 'Person1', 'years   ': 40})

    with csv_file.open() as f:
        loader = RecordLoader(f, Person, skipinitialspace=True)
        items = list(loader)

        assert items and len(items) > 0

        person = items[0]

        assert person.full_name == 'Person1'
        assert person.years == 40


def test_parse_bool_value_true(make_csv):
    for true_value in ['yes', 'true', 't', 'y', '1']:
        csv_file = make_csv({'is_active': f'{true_value}'})
        with csv_file.open() as f:
            loader = RecordLoader(f, FlagRecord)
            items = list(loader)
            record = items[0]
            assert record.is_active is True


def test_parse_bool_value_false(make_csv):
    for false_value in ['no', 'false', 'f', 'n', '0']:
        csv_file = make_csv({'is_active': f'{false_value}'})
        with csv_file.open() as f:
            loader = RecordLoader(f, FlagRecord)
            items = list(loader)
            record = items[0]
            assert record.is_active is False


def test_parse_bool_value_invalid(make_csv):
    csv_file = make_csv({'is_active': 'notValidBoolean'})
    with csv_file.open() as f:
        with pytest.raises(FieldParseError):
            loader = RecordLoader(f, FlagRecord)
            list(loader)


def test_parse_bool_value_none_default(make_csv):
    csv_file = make_csv({'is_active': ''})
    with csv_file.open() as f:
        loader = RecordLoader(f, FlagRecordNoneDefault)
        items = list(loader)
        record = items[0]
        assert record.is_active is None


def test_skip_dataclass_field_when_init_is_false(make_csv):
    csv_file = make_csv({'first_name': 'Person1', 'last_name': 'TestPerson'})
    with csv_file.open() as f:
        loader = RecordLoader(f, PersonWithInitFalse)
        items = list(loader)


def test_try_to_access_not_initialized_prop_raise_attr_error(make_csv):
    csv_file = make_csv({'first_name': 'Person1', 'last_name': 'TestPerson'})
    with csv_file.open() as f:
        loader = RecordLoader(f, PersonWithInitFalse)
        items = list(loader)
        with pytest.raises(AttributeError):
            person = items[0]
            person_years = person.years


def test_try_to_access_not_initialized_prop_with_default_value(make_csv):
    csv_file = make_csv({'first_name': 'Person1', 'last_name': 'TestPerson'})
    with csv_file.open() as f:
        loader = RecordLoader(f, PersonWithInitFalseAndDefault)
        items = list(loader)
        person = items[0]
        assert person.years == 0


def test_loader_with_optional_types(make_csv):
    csv_file = make_csv({'full_name': 'Person', 'years': 40})

    with csv_file.open() as f:
        loader = RecordLoader(f, PersonWithOptionalYears)
        list(loader)

def test_loader_with_datetime_default_value(make_csv):
    csv_file = make_csv({'full_name': 'Person', 'born_on': ''})

    with csv_file.open() as f:
        loader = RecordLoader(f, PersonWithDefaultDatetime)
        items = list(loader)
        assert len(items) > 0
        assert isinstance(items[0].born_on, datetime)


def test_should_parse_user_defined_types(make_csv):
    csv_file = make_csv([
        {'full_name': 'Person1', 'tax_code': '123-45-6789'},
        {'full_name': 'Person1', 'tax_code': '123456789'},
    ])

    with csv_file.open() as f:
        loader = RecordLoader(f, PersonWithTaxCode)
        items = list(loader)
        assert len(items) == 2

        assert isinstance(items[0].tax_code, TaxCode)
        assert items[0].tax_code.val == '123-45-6789'

        assert isinstance(items[1].tax_code, TaxCode)
        assert items[1].tax_code.val == '123-45-6789'


def test_raise_error_when_linked_column_not_found(make_csv):
    csv_file = make_csv({'full_name': 'Person1', 'contact-mail': 'test@test.com'})

    with csv_file.open() as f:
        with pytest.raises(KeyError, match='Mapped column `contact_mail` was not found in the input'):
            loader = RecordLoader(f, PersonWithContact)
            loader.link('contact_mail').into('contact')
            list(loader)


def test_raise_error_when_field_not_found(make_csv):
    csv_file = make_csv({'full_name': 'Person1', 'contact-mail': 'test@test.com'})

    with csv_file.open() as f:
        with pytest.raises(KeyError, match='Column `contact` was not found in the input.'):
            loader = RecordLoader(f, PersonWithContact)
            list(loader)

