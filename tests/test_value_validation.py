import pytest

from rowbinder import RecordLoader, FieldParseError

from .mocks import Person, PersonDatePatternDecorator, PersonWithTaxCode


def test_should_raise_error_str_to_int_prop(make_csv):
    csv_file = make_csv({'full_name': 'Person1', 'years': 'wrong type'})

    with csv_file.open() as f:
        with pytest.raises(FieldParseError):
            loader = RecordLoader(f, Person)
            list(loader)


def test_should_raise_error_with_incorrect_date_pattern(make_csv):
    csv_file = make_csv({'full_name': 'Person1', 'registered_at': '2018-12-07 10:00'})

    with csv_file.open() as f:
        with pytest.raises(FieldParseError):
            loader = RecordLoader(f, PersonDatePatternDecorator)
            list(loader)


def test_should_raise_error_when_required_value_is_missing(make_csv):
    csv_file = make_csv({'full_name': 'Person1', 'years': None})

    with csv_file.open() as f:
        with pytest.raises(FieldParseError):
            loader = RecordLoader(f, Person)
            list(loader)


def test_should_raise_error_when_required_column_is_missing(make_csv):
    csv_file = make_csv({'full_name': 'Person1'})

    with csv_file.open() as f:
        with pytest.raises(KeyError):
            loader = RecordLoader(f, Person)
            list(loader)


def test_should_raise_error_when_required_value_is_emptyspaces(make_csv):
    csv_file = make_csv({'full_name': '     ', 'years': 40})

    with csv_file.open() as f:
        with pytest.raises(FieldParseError):
            loader = RecordLoader(f, Person)
            list(loader)


def test_csv_header_items_with_spaces_with_missing_props_raises_keyerror(make_csv):
    csv_file = make_csv({'  full_name': 'Person1'})

    with csv_file.open() as f:
        with pytest.raises(KeyError):
            loader = RecordLoader(f, Person)
            items = list(loader)


def test_csv_header_items_with_spaces_with_missing_value(make_csv):
    csv_file = make_csv({'  full_name': 'Person1', 'years   ': None})

    with csv_file.open() as f:
        with pytest.raises(FieldParseError):
            loader = RecordLoader(f, Person)
            items = list(loader)


def test_csv_header_items_with_spaces_with_prop_with_wrong_type(make_csv):
    csv_file = make_csv({'  full_name': 'Person1', 'years   ': 'this should be an int'})

    with csv_file.open() as f:
        with pytest.raises(FieldParseError):
            loader = RecordLoader(f, Person)
            items = list(loader)


def test_passes_through_exceptions_from_user_defined_types(make_csv):
    csv_file = make_csv({'full_name': 'Person1', 'tax_code': '123-45-678'})

    with csv_file.open() as f:
        with pytest.raises(FieldParseError) as exc_info:
            loader = RecordLoader(f, PersonWithTaxCode)
            items = list(loader)
        cause = exc_info.value.__cause__
        assert isinstance(cause, ValueError)
        assert "Invalid tax code" in str(cause)
