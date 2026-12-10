import csv
import dataclasses
from datetime import datetime
from typing import Union

from .column_link import ColumnLink
from .errors import FieldParseError

_TRUE_VALUES = {'y', 'yes', 't', 'true', 'on', '1'}
_FALSE_VALUES = {'n', 'no', 'f', 'false', 'off', '0'}
_ON_EMPTY_OPTIONS = ('default', 'none', 'error')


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

        for field in dataclasses.fields(model):
            on_empty = field.metadata.get('on_empty')
            if on_empty is not None and on_empty not in _ON_EMPTY_OPTIONS:
                raise ValueError(
                    f'Invalid on_empty option {on_empty!r} for the field '
                    f'`{field.name}`. Allowed values: '
                    f"{', '.join(repr(o) for o in _ON_EMPTY_OPTIONS)}."
                )

        self._model = model
        self._reader = csv.DictReader(
            source, fieldnames, restkey, restval, dialect, *args, **kwds
        )
        self._raw_reader = _RowTracker(self._reader.reader)
        self._reader.reader = self._raw_reader
        self._column_map = {}

    # ------------------------------------------------------------------ API

    def link(self, column):
        return ColumnLink(column, self._column_map)

    def __iter__(self):
        return self

    def __next__(self):
        row = next(self._reader)
        self._check_row_length()
        return self._process_row(row)

    # ------------------------------------------------------------ internals

    @property
    def _line_number(self):
        return self._reader.line_num

    def _check_row_length(self):
        """Raise if the last row has more or fewer values than columns."""
        expected = len(self._reader.fieldnames)
        actual = len(self._raw_reader.last_row)
        if actual != expected:
            kind = 'more' if actual > expected else 'fewer'
            raise FieldParseError(
                f'The row has {kind} values ({actual}) than the number of '
                f'columns ({expected}).',
                self._line_number,
            )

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
        aliases = field.metadata.get('aliases')
        if aliases and not linked:
            header = self._find_alias_header(field, aliases, row)
            if header is not None:
                raw = row[header]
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

        on_empty = field.metadata.get('on_empty')
        if on_empty is not None and raw == '':
            return self._handle_empty(field, on_empty)

        value = self._check(field, raw)
        return self._check_range(field, self._convert(field, value))

    def _check_range(self, field, value):
        """Raise if a numeric value falls outside the field's `min`/`max`."""
        if value is None or isinstance(value, bool):
            return value
        if not isinstance(value, (int, float)):
            return value

        minimum = field.metadata.get('min')
        maximum = field.metadata.get('max')
        if minimum is not None and value < minimum:
            raise FieldParseError(
                f'The value {value} of the field `{field.name}` is less than '
                f'the allowed minimum ({minimum}).',
                self._line_number,
            )
        if maximum is not None and value > maximum:
            raise FieldParseError(
                f'The value {value} of the field `{field.name}` is greater than '
                f'the allowed maximum ({maximum}).',
                self._line_number,
            )
        return value

    def _handle_empty(self, field, on_empty):
        """Apply the field's `on_empty` option to an empty cell."""
        if on_empty == 'none':
            return None
        if on_empty == 'default' and self._is_optional(field):
            return self._convert(field, self._default_value(field))
        if on_empty == 'default':
            message = (
                f'The field `{field.name}` is empty and has no default value.'
            )
        else:
            message = f'The field `{field.name}` must not be empty.'
        raise FieldParseError(message, self._line_number)

    @staticmethod
    def _normalize(name):
        return ''.join(name.split()).lower()

    def _find_alias_header(self, field, aliases, row):
        """Return the single header matching the field name or one of its
        aliases (ignoring case and whitespace), or None if nothing matches."""
        if isinstance(aliases, str):
            aliases = [aliases]
        candidates = {self._normalize(field.name)}
        candidates.update(self._normalize(a) for a in aliases)

        matches = [
            header
            for header in row
            if isinstance(header, str) and self._normalize(header) in candidates
        ]

        if len(matches) > 1:
            listed = ', '.join(f'`{h}`' for h in matches)
            raise FieldParseError(
                f'Multiple columns match the field `{field.name}`: {listed}.',
                self._line_number,
            )
        return matches[0] if matches else None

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


class _RowTracker:
    """Wraps a csv.reader and remembers the last raw row it returned."""

    def __init__(self, reader):
        self._reader = reader
        self.last_row = None

    def __iter__(self):
        return self

    def __next__(self):
        self.last_row = next(self._reader)
        return self.last_row

    @property
    def line_num(self):
        return self._reader.line_num

    @property
    def dialect(self):
        return self._reader.dialect
