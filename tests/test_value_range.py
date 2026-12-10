import dataclasses

from typing import Optional

import pytest

from rowbinder import RecordLoader, FieldParseError


@dataclasses.dataclass
class PersonYearsRange:
    full_name: str
    years: int = dataclasses.field(metadata={'min': 0, 'max': 120})


@dataclasses.dataclass
class PersonMinOnly:
    full_name: str
    years: int = dataclasses.field(metadata={'min': 18})


@dataclasses.dataclass
class PersonMaxOnly:
    full_name: str
    years: int = dataclasses.field(metadata={'max': 99})


@dataclasses.dataclass
class PersonHeightRange:
    full_name: str
    height: float = dataclasses.field(metadata={'min': 0.5, 'max': 2.5})


@dataclasses.dataclass
class Measurement:
    temperature: int = dataclasses.field(metadata={'min': -50, 'max': 50})


@dataclasses.dataclass
class PersonOptionalYearsRange:
    full_name: str
    years: Optional[int] = dataclasses.field(
        default=None, metadata={'min': 0, 'max': 120}
    )


def write_csv(tmp_path, text):
    path = tmp_path / 'people.csv'
    path.write_text(text, encoding='utf-8')
    return path


def read_all(path, cls, **kwargs):
    with open(path, newline='', encoding='utf-8') as f:
        return list(RecordLoader(f, cls, **kwargs))


def test_value_inside_range(tmp_path):
    path = write_csv(tmp_path, 'full_name,years\nAnna,31\n')

    assert read_all(path, PersonYearsRange)[0].years == 31


def test_value_equal_to_min_is_accepted(tmp_path):
    path = write_csv(tmp_path, 'full_name,years\nAnna,0\n')

    assert read_all(path, PersonYearsRange)[0].years == 0


def test_value_equal_to_max_is_accepted(tmp_path):
    path = write_csv(tmp_path, 'full_name,years\nAnna,120\n')

    assert read_all(path, PersonYearsRange)[0].years == 120


def test_value_below_min_raises(tmp_path):
    path = write_csv(tmp_path, 'full_name,years\nAnna,-1\n')

    with pytest.raises(FieldParseError) as exc_info:
        read_all(path, PersonYearsRange)

    assert 'years' in str(exc_info.value)
    assert exc_info.value.line_number == 2


def test_value_above_max_raises(tmp_path):
    path = write_csv(tmp_path, 'full_name,years\nAnna,121\n')

    with pytest.raises(FieldParseError) as exc_info:
        read_all(path, PersonYearsRange)

    assert 'years' in str(exc_info.value)


def test_out_of_range_error_reports_line_number(tmp_path):
    path = write_csv(tmp_path, 'full_name,years\nAnna,31\nBela,200\n')

    with open(path, newline='', encoding='utf-8') as f:
        loader = RecordLoader(f, PersonYearsRange)
        assert next(loader).years == 31

        with pytest.raises(FieldParseError) as exc_info:
            next(loader)

    assert exc_info.value.line_number == 3
    assert 'years' in str(exc_info.value)


def test_min_only(tmp_path):
    ok = write_csv(tmp_path, 'full_name,years\nAnna,1000\n')
    assert read_all(ok, PersonMinOnly)[0].years == 1000

    bad = write_csv(tmp_path, 'full_name,years\nAnna,17\n')
    with pytest.raises(FieldParseError):
        read_all(bad, PersonMinOnly)


def test_max_only(tmp_path):
    ok = write_csv(tmp_path, 'full_name,years\nAnna,-5\n')
    assert read_all(ok, PersonMaxOnly)[0].years == -5

    bad = write_csv(tmp_path, 'full_name,years\nAnna,100\n')
    with pytest.raises(FieldParseError):
        read_all(bad, PersonMaxOnly)


def test_float_range(tmp_path):
    ok = write_csv(tmp_path, 'full_name,height\nAnna,1.75\nBela,0.5\nCili,2.5\n')
    assert [p.height for p in read_all(ok, PersonHeightRange)] == [1.75, 0.5, 2.5]

    bad = write_csv(tmp_path, 'full_name,height\nAnna,2.51\n')
    with pytest.raises(FieldParseError) as exc_info:
        read_all(bad, PersonHeightRange)

    assert 'height' in str(exc_info.value)


def test_negative_range(tmp_path):
    ok = write_csv(tmp_path, 'temperature\n-50\n0\n50\n')
    assert [m.temperature for m in read_all(ok, Measurement)] == [-50, 0, 50]

    bad = write_csv(tmp_path, 'temperature\n-51\n')
    with pytest.raises(FieldParseError):
        read_all(bad, Measurement)


def test_none_value_is_not_checked(tmp_path):
    path = write_csv(tmp_path, 'full_name,years\nAnna,\n')

    assert read_all(path, PersonOptionalYearsRange)[0].years is None


def test_optional_field_value_is_checked(tmp_path):
    ok = write_csv(tmp_path, 'full_name,years\nAnna,50\n')
    assert read_all(ok, PersonOptionalYearsRange)[0].years == 50

    bad = write_csv(tmp_path, 'full_name,years\nAnna,500\n')
    with pytest.raises(FieldParseError):
        read_all(bad, PersonOptionalYearsRange)
