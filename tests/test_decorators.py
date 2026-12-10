import pytest

from rowbinder import RecordLoader, FieldParseError

from .mocks import (
    PersonNoDatePattern,
    PersonDatePatternDecorator,
    PersonDatePatternMetadata,
    PersonDatePatternDecoratorAndMetadata,
    PersonBlankNotAllowed,
    PersonBlankAllowedByDecorator,
    PersonBlankAllowedByMetadata,
)


def test_should_raise_error_without_date_pattern(make_csv):
    csv_file = make_csv({'full_name': 'Test', 'registered_at': '2018-12-09'})

    with csv_file.open('r') as f:
        with pytest.raises(AttributeError):
            loader = RecordLoader(f, PersonNoDatePattern)
            list(loader)


def test_should_not_raise_error_when_using_date_pattern_decorator(make_csv):
    csv_file = make_csv({'full_name': 'Test', 'registered_at': '2018-12-09'})

    with csv_file.open('r') as f:
        loader = RecordLoader(f, PersonDatePatternDecorator)
        list(loader)


def test_should_not_raise_error_when_date_pattern_metadata(make_csv):
    csv_file = make_csv({'full_name': 'Test', 'registered_at': '2018-12-09'})

    with csv_file.open('r') as f:
        loader = RecordLoader(f, PersonDatePatternMetadata)
        list(loader)


def test_use_decorator_when_metadata_is_not_defined(make_csv):
    csv_file = make_csv(
        {
            'full_name': 'Test',
            'born_on': '1977-08-26',
            'registered_at': '2018-12-09 11:11',
        }
    )

    with csv_file.open('r') as f:
        loader = RecordLoader(f, PersonDatePatternDecoratorAndMetadata)
        list(loader)


def test_should_raise_error_when_value_is_whitespaces(make_csv):
    csv_file = make_csv({'full_name': '     '})

    with csv_file.open('r') as f:
        with pytest.raises(FieldParseError):
            loader = RecordLoader(f, PersonBlankNotAllowed)
            list(loader)


def test_should_not_raise_error_when_value_is_whitespaces(make_csv):
    csv_file = make_csv({'full_name': '     '})

    with csv_file.open('r') as f:
        loader = RecordLoader(f, PersonBlankAllowedByDecorator)
        data = list(loader)

        person = data[0]
        assert person.full_name == '     '


def test_should_not_raise_error_when_using_meta_allow_blank(make_csv):
    csv_file = make_csv({'full_name': '     '})

    with csv_file.open('r') as f:
        loader = RecordLoader(f, PersonBlankAllowedByMetadata)
        data = list(loader)

        person = data[0]
        assert person.full_name == '     '
