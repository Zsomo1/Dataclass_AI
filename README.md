# rowbinder

`rowbinder` is a small, dependency-free Python library that reads CSV files and
turns every row into an instance of a Python `dataclass`. It uses the type
annotations of the dataclass fields to validate and convert the raw string
values coming from the CSV file.

This document is a **complete specification**. Everything needed to implement
the library from scratch is described below. An implementation is considered
correct when every test in the `tests/` folder passes.

---

## 1. Requirements

- Python 3.8 or newer.
- Only the Python standard library may be used (`csv`, `dataclasses`,
  `datetime`, `typing`). Do **not** use `distutils` (it was removed in
  Python 3.12) – boolean parsing must be implemented by hand (see 5.6).
- Tests are written with `pytest`.

## 2. Project layout

```text
rowbinder/
    __init__.py        # public API
    record_loader.py   # the RecordLoader class
    column_link.py     # helper object returned by RecordLoader.link()
    decorators.py      # date_pattern and allow_blank decorators
    errors.py          # FieldParseError exception
tests/
    __init__.py
    conftest.py
    mocks.py
    test_record_loader.py
    test_value_validation.py
    test_decorators.py
```

`rowbinder/__init__.py` must export exactly these names (also listed in
`__all__`):

```python
from rowbinder import RecordLoader, date_pattern, allow_blank, FieldParseError
```

The tests import from the package `rowbinder` and from the sibling module
`tests/mocks.py` with a relative import (`from .mocks import ...`), so they
must be run from the project root:

```shell
python -m pytest
```

---

## 3. Quick example

CSV file `people.csv`:

```text
full_name,email,years
Anna,anna@example.com, 31
Bence,bence@example.com, 27
```

```python
from dataclasses import dataclass
from rowbinder import RecordLoader


@dataclass
class Person:
    full_name: str
    email: str
    years: int


with open('people.csv') as f:
    loader = RecordLoader(f, Person)
    for person in loader:
        print(person)
```

Output:

```text
Person(full_name='Anna', email='anna@example.com', years=31)
Person(full_name='Bence', email='bence@example.com', years=27)
```

Note that `' 31'` (with a leading space) is converted to the integer `31`,
because `int(' 31')` works in Python.

---

## 4. Public API

### 4.1 `RecordLoader`

```python
rowbinder.RecordLoader(
    source,
    model,
    fieldnames=None,
    restkey=None,
    restval=None,
    dialect='excel',
    *args,
    **kwds
)
```

- `source` – an open text file (or any iterable of lines).
- `model` – a **dataclass class** (not an instance). Every row becomes one
  instance of it.
- All remaining arguments are passed unchanged to
  `csv.DictReader(source, fieldnames, restkey, restval, dialect, *args, **kwds)`,
  which is used internally to read the file. So e.g.
  `RecordLoader(f, Person, skipinitialspace=True)` must work.

Constructor validation (performed immediately, before reading anything):

| Situation                                      | Raised exception |
|------------------------------------------------|------------------|
| `source` is falsy (e.g. `None`)                | `ValueError`     |
| `model` is `None`                              | `ValueError`     |
| `model` is not a dataclass                     | `ValueError`     |

`RecordLoader` is an **iterator**: `__iter__` returns `self`, and `__next__`
reads the next CSV row from the internal `DictReader` and returns the
converted dataclass instance. When the file is exhausted, `StopIteration`
propagates naturally. `list(loader)` must therefore return a list of
dataclass instances.

### 4.2 `RecordLoader.link(column).into(field)`

Used when a CSV header name differs from the dataclass field name.

```python
loader = RecordLoader(f, Person)
loader.link('Full Name').into('full_name')
```

- `link(column)` takes the name of the CSV column and returns a small helper
  object (defined in `column_link.py`).
- The helper object has a method `into(field_name)`. Calling it registers
  that the dataclass field `field_name` must take its value from the CSV
  column `column`.
- The mapping is stored inside the loader (e.g. a dict
  `{field_name: column}`) and is used for all rows read afterwards.

### 4.3 `FieldParseError`

```python
class FieldParseError(Exception):
    def __init__(self, error, line_number): ...
```

- Stores `error` (a message string or another exception) in `self.error` and
  the CSV line number in `self.line_number`.
- `str(exc)` returns exactly: `f'{self.error} [Line: {self.line_number}]'`
- The line number is the value of `DictReader.line_num` at the moment the
  error happened.

### 4.4 Decorator `date_pattern(pattern)`

```python
@date_pattern('%Y-%m-%d')
@dataclass
class Person:
    full_name: str
    registered_at: datetime
```

- Sets the class attribute `__date_pattern__ = pattern` on the decorated class
  and returns the class.
- If `pattern` is empty or not a `str`, raises `ValueError` immediately.
- The pattern is used (with `datetime.strptime`) for every `datetime` field of
  the class that does not define its own pattern in its field metadata.

### 4.5 Decorator `allow_blank`

```python
@allow_blank
@dataclass
class Person:
    full_name: str
```

- Sets the class attribute `__allow_blank__ = True` on the class and returns
  the class.
- Must work both without parentheses (`@allow_blank`) and with them
  (`@allow_blank()`).
- Effect: all `str` fields of the class accept values that contain only
  whitespace (see 5.3).

### 4.6 Field metadata

Per-field options are given through `dataclasses.field(metadata=...)`. The
field metadata always has **priority** over the class-level decorator.

| Metadata key     | Meaning                                                  | Class-level fallback attribute |
|------------------|----------------------------------------------------------|--------------------------------|
| `'date_pattern'` | `strptime` format for this `datetime` field              | `__date_pattern__`             |
| `'allow_blank'`  | `True` → this `str` field accepts whitespace-only values | `__allow_blank__`              |

Lookup rule for an option `key`:
`field.metadata.get(key, getattr(model, f'__{key}__', None))`

Example – the decorator applies to `born_on`, the metadata to `registered_at`:

```python
@date_pattern('%Y-%m-%d')
@dataclass
class Person:
    full_name: str
    born_on: datetime
    registered_at: datetime = field(metadata={'date_pattern': '%Y-%m-%d %H:%M'})
```

---

## 5. Row processing algorithm (exact behaviour)

For every row (a `dict` produced by `csv.DictReader`), iterate over
`dataclasses.fields(model)` in declaration order and compute one value per
field. Finally create the instance with
`model(**{field_name: value, ...})`.

### 5.0 Fields with `init=False`

Fields declared with `field(init=False)` are **skipped completely**: they are
not read from the CSV and are not passed to the constructor. (If such a field
has no default, accessing it on the instance raises `AttributeError` – this is
normal dataclass behaviour, nothing to implement.)

### 5.1 "Optional" fields

A field counts as *optional* if it has a `default` or a `default_factory`
(i.e. one of them is not `dataclasses.MISSING`). The *default value* of such a
field is `field.default` if set, otherwise `field.default_factory()`.

### 5.2 Finding the raw value

1. Determine the key:
   - if the field was linked with `link(column).into(field.name)`, the key is
     that `column` (remember that the field is *linked*);
   - otherwise the key is `field.name`.
2. If the key is a header of the row, the raw value is `row[key]`.
3. Otherwise, look for a header which, after `.strip()`, equals `field.name`
   (this makes headers like `'  full_name'` or `'years   '` work). If one is
   found, use it.
4. If nothing was found:
   - optional field → use its default value (go to 5.4);
   - otherwise raise `KeyError` with one of these exact messages:
     - field not linked:
       ``f'Column `{field.name}` was not found in the input.'``
     - field linked:
       ``f'Mapped column `{column}` was not found in the input'``
       (here `column` is the linked CSV column name, there is **no** trailing
       period)

   `KeyError` is **not** wrapped into `FieldParseError`.

### 5.3 Checking the raw value

Let `value` be the raw string found in 5.2.

1. If `value` is empty (`''` or `None`):
   - optional field → use the default value;
   - otherwise → required-value error: raise
     `FieldParseError(f'The field `{field.name}` is required.', line_number)`.
2. If the field type is exactly `str`, `value` is non-empty but
   `value.strip()` is empty (whitespace only), and the `allow_blank` option
   (metadata or class attribute, see 4.6) is not truthy → raise
   `FieldParseError` with a message explaining that the value contains only
   whitespace and that `@allow_blank` or
   `field(metadata={'allow_blank': True})` can be used.
3. Otherwise keep `value`.

The errors of this step are raised with `raise ... from None`.

### 5.4 Converting the value

Let `value` be the result of 5.2/5.3 (either a raw string or a default value).

1. **None shortcut:** if `value` is falsy and `field.default is None`, the
   result is `None` (no conversion).
2. **Optional[...] unwrap:** if the annotation is `typing.Optional[X]`
   (i.e. `typing.Union[X, None]`, `__origin__ is Union`), use `X` as the
   target type. Union types with more than one non-`None` member are left
   unchanged.
3. **`datetime`:**
   - if `value` is not a `str` (e.g. a default `datetime` object), return it
     unchanged;
   - get the pattern with the lookup rule of 4.6 (`'date_pattern'`);
   - if there is no pattern → raise **`AttributeError`** (not wrapped!) with a
     message explaining that `@date_pattern` or
     `field(metadata={'date_pattern': ...})` is needed;
   - otherwise return `datetime.strptime(value, pattern)`; a `ValueError`
     from `strptime` is converted to `FieldParseError(ex, line_number)`.
4. **`bool`:**
   - if `value` is already a `bool`, return it;
   - otherwise `s = str(value).strip().lower()`:
     - `s` in `{'y', 'yes', 't', 'true', 'on', '1'}` → `True`
     - `s` in `{'n', 'no', 'f', 'false', 'off', '0'}` → `False`
     - anything else → `FieldParseError` (a message like
       `invalid truth value 'xyz'`).
5. **Any other type** (`str`, `int`, `float`, `complex`, or a user-defined
   class): call `target_type(value)`.
   - If it raises `ValueError` (for example `int('abc')`, or a validation
     error raised by a user-defined class), raise
     ``FieldParseError(f'The field `{field.name}` is defined as {field.type} but received a value of type {type(value)}.', line_number)``
     **chained to the original exception** (`raise ... from e`), so that
     `exc.__cause__` is the original `ValueError` and its message is kept.

### 5.5 User-defined types

Any class whose constructor accepts a single string argument can be used as a
field type:

```python
class TaxCode:
    def __init__(self, val):
        if re.match(r"\d{9}", val):
            self.val = f"{val[0:3]}-{val[3:5]}-{val[5:9]}"
        elif re.match(r"\d{3}-\d{2}-\d{4}", val):
            self.val = val
        else:
            raise ValueError(f"Invalid tax code: {val!r}")


@dataclass
class PersonWithTaxCode:
    full_name: str
    tax_code: TaxCode
```

If the constructor raises `ValueError`, the loader raises `FieldParseError`
whose `__cause__` is that `ValueError` (see 5.4/5).

### 5.6 Summary of exceptions

| Situation                                              | Exception          |
|--------------------------------------------------------|--------------------|
| `source` falsy / `model` None / `model` not dataclass  | `ValueError`       |
| required column missing from the CSV header            | `KeyError`         |
| linked column missing from the CSV header              | `KeyError`         |
| required value is empty                                | `FieldParseError`  |
| `str` value is whitespace-only and blanks not allowed  | `FieldParseError`  |
| value cannot be converted to the annotated type        | `FieldParseError`  |
| invalid boolean text                                   | `FieldParseError`  |
| date string does not match the pattern                 | `FieldParseError`  |
| `datetime` field without any date pattern              | `AttributeError`   |

---

## 6. More examples

### Default values

```python
@dataclass
class Person:
    full_name: str
    years: int
    email: str = 'Not specified'
```

A row with an empty `email` cell (or a CSV without an `email` column) gives
`email='Not specified'`. `field(default=...)` and `field(default_factory=...)`
work the same way.

### Error message with line number

If the `years` cell of the 3rd line contains `abc`:

```text
rowbinder.errors.FieldParseError: The field `years` is defined as <class 'int'>
but received a value of type <class 'str'>. [Line: 3]
```

### Whitespace-only values

```python
@dataclass
class Person:
    full_name: str = field(metadata={'allow_blank': True})
```

With this definition a cell containing `'     '` is accepted and stored
unchanged (`'     '`).

### Booleans

```python
@dataclass
class Flag:
    is_active: bool          # 'yes', 'TRUE', ' 1 ' ... → True; 'no', 'f', '0' ... → False


@dataclass
class FlagNoneDefault:
    is_active: bool = None   # empty cell → None
```

## 7. License

BSD 3-clause.
