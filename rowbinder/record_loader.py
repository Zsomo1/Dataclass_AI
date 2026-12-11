import csv
import dataclasses
from datetime import datetime
from typing import Union

from .column_link import ColumnLink
from .errors import FieldParseError

_TRUE_VALUES = {'y', 'yes', 't', 'true', 'on', '1'}
_FALSE_VALUES = {'n', 'no', 'f', 'false', 'off', '0'}

_EXTRA = object()
_MISSING = object()

def recognize_column_name_(name):
    return name.replace(' ', '').lower()


def _alias_names(field, aliases):
    names = set()
    names.add(recognize_column_name_(field.name))
    for alias in aliases:
        names.add(recognize_column_name_(alias))
    return names


def _matching_headers(row, names):
    matches = []
    for header in row:
        if not isinstance(header, str):
            continue
        if recognize_column_name_(header) in names:
            matches.append(header)
    return matches


class RecordLoader:
    """Reads CSV rows and converts each of them into a dataclass instance."""

    def __init__(
        self,
        source,
        model,
        fieldnames=None,
        restkey=None,
        restval=None,
        dialect='excel',
        *args,
        **kwds
    ):
        if not source:
            raise ValueError('The source must be a valid file or iterable of lines.')
        if model is None:
            raise ValueError('The model must be a dataclass, not None.')
        if not (isinstance(model, type) and dataclasses.is_dataclass(model)):
            raise ValueError('The model must be a dataclass class.')

        for f in dataclasses.fields(model):
            if 'on_empty' in f.metadata:
                opcio = f.metadata['on_empty']
                if opcio != 'default' and opcio != 'none' and opcio != 'error':
                    raise ValueError('Hibas on_empty ertek a ' + f.name + ' mezonel: ' + str(opcio))

        self._model = model
        self._reader = csv.DictReader(
            source, fieldnames, _EXTRA, _MISSING, dialect, *args, **kwds
        )
        self._column_map = {}

    # ------------------------------------------------------------------ API

    def link(self, column):
        return ColumnLink(column, self._column_map)

    def __iter__(self):
        return self

    # ------------------------------------------------------------ internals

    @property
    def _line_number(self):
        return self._reader.line_num

    def _option(self, field, key):
        return field.metadata.get(key, getattr(self._model, f'__{key}__', None))

    @staticmethod
    def _is_optional(field):
        return (
            field.default is not dataclasses.MISSING
            or field.default_factory is not dataclasses.MISSING
        )

    @staticmethod
    def _default_value(field):
        if field.default is not dataclasses.MISSING:
            return field.default
        return field.default_factory()


    def _process_row(self, row):
        values = {}
        for field in dataclasses.fields(self._model):
            if not field.init:
                continue
            values[field.name] = self._process_field(field, row)
        return self._model(**values)

    def _process_field(self, field, row):
        linked = field.name in self._column_map
        key = self._column_map[field.name] if linked else field.name

        found = False
        raw = None
        if 'aliases' in field.metadata and not linked:
            aliases = field.metadata['aliases']
            if isinstance(aliases, str):
                aliases = [aliases]

            names = _alias_names(field, aliases)
            matches = _matching_headers(row, names)

            if len(matches) > 1:
                raise FieldParseError('A ' + field.name + ' mezohoz tobb oszlop is illik: ' + ', '.join(matches), self._line_number)
            if len(matches) == 1:
                raw = row[matches[0]]
                found = True
        elif key in row:
            raw = row[key]
            found = True
        else:
            for header in row:
                if isinstance(header, str) and header.strip() == field.name:
                    raw = row[header]
                    found = True
                    break

        if not found:
            if self._is_optional(field):
                return self._convert(field, self._default_value(field))
            if linked:
                raise KeyError(f'Mapped column `{key}` was not found in the input')
            raise KeyError(f'Column `{field.name}` was not found in the input.')

        if raw == '' and 'on_empty' in field.metadata:
            opcio = field.metadata['on_empty']

            if opcio == 'none':
                return None

            if opcio == 'default':
                if self._is_optional(field):
                    return self._convert(field, self._default_value(field))
                raise FieldParseError('A ' + field.name + ' mezo ures es nincs alapertelmezett erteke', self._line_number)

            raise FieldParseError('A ' + field.name + ' mezo nem lehet ures', self._line_number)

        value = self._check(field, raw)
        value = self._convert(field, value)

        if value is not None:
            if 'min' in field.metadata and value < field.metadata['min']:
                raise FieldParseError('A ' + field.name + ' mezo erteke (' + str(value) + ') kisebb mint a minimum: ' + str(field.metadata['min']), self._line_number)
            if 'max' in field.metadata and value > field.metadata['max']:
                raise FieldParseError('A ' + field.name + ' mezo erteke (' + str(value) + ') nagyobb mint a maximum: ' + str(field.metadata['max']), self._line_number)
        return value

    def _check(self, field, value):
        if value is None or value == '':
            if self._is_optional(field):
                return self._default_value(field)
            raise FieldParseError(
                f'The field `{field.name}` is required.', self._line_number
            ) from None

        if (
            field.type is str
            and isinstance(value, str)
            and not value.strip()
            and not self._option(field, 'allow_blank')
        ):
            raise FieldParseError(
                f'The field `{field.name}` contains only whitespace. To allow '
                'whitespace-only values use the @allow_blank decorator or '
                "field(metadata={'allow_blank': True}).",
                self._line_number,
            ) from None

        return value

    def _convert(self, field, value):
        if not value and field.default is None:
            return None

        target = field.type
        if getattr(target, '__origin__', None) is Union:
            members = [t for t in target.__args__ if t is not type(None)]
            if len(members) == 1:
                target = members[0]

        if target is datetime:
            return self._parse_datetime(field, value)
        if target is bool:
            return self._parse_bool(value)

        try:
            return target(value)
        except ValueError as e:
            raise FieldParseError(
                f'The field `{field.name}` is defined as {field.type} '
                f'but received a value of type {type(value)}.',
                self._line_number,
            ) from e

    def _parse_datetime(self, field, value):
        if not isinstance(value, str):
            return value

        pattern = self._option(field, 'date_pattern')
        if not pattern:
            raise AttributeError(
                f'The field `{field.name}` is a datetime but no date pattern was '
                'given. Use the @date_pattern decorator or '
                "field(metadata={'date_pattern': ...})."
            )

        try:
            return datetime.strptime(value, pattern)
        except ValueError as ex:
            raise FieldParseError(ex, self._line_number) from ex

    def _parse_bool(self, value):
        if isinstance(value, bool):
            return value
        s = str(value).strip().lower()
        if s in _TRUE_VALUES:
            return True
        if s in _FALSE_VALUES:
            return False
        raise FieldParseError(f'invalid truth value {s!r}', self._line_number)

    def __next__(self):
        row = next(self._reader)
        self._check_row_length(row)
        return self._process_row(row)

    def _check_row_length(self, row):
        oszlopok_szama = len(self._reader.fieldnames)

        if _EXTRA in row:
            ertekek_szama = oszlopok_szama + len(row[_EXTRA])
            raise FieldParseError('Tul sok ertek a sorban: ' + str(ertekek_szama) + ', de ' + str(oszlopok_szama) + ' kellene', self._line_number)

        hianyzo = 0
        for v in row.values():
            if v is _MISSING:
                hianyzo = hianyzo + 1

        if hianyzo > 0:
            ertekek_szama = oszlopok_szama - hianyzo
            raise FieldParseError('Tul keves ertek a sorban: ' + str(ertekek_szama) + ', de ' + str(oszlopok_szama) + ' kellene', self._line_number)
