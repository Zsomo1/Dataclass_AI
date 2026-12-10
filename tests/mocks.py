import dataclasses
import re

from datetime import datetime

from rowbinder import date_pattern, allow_blank

from typing import Optional


@dataclasses.dataclass
class Person:
    full_name: str
    years: int

@dataclasses.dataclass
class PersonBlankNotAllowed:
    full_name: str


@allow_blank
@dataclasses.dataclass
class PersonBlankAllowedByDecorator:
    full_name: str


@dataclasses.dataclass
class PersonBlankAllowedByMetadata:
    full_name: str = dataclasses.field(metadata={'allow_blank': True})


@dataclasses.dataclass
class PersonNoDatePattern:
    full_name: str
    registered_at: datetime


@date_pattern('%Y-%m-%d')
@dataclasses.dataclass
class PersonDatePatternDecorator:
    full_name: str
    registered_at: datetime


@dataclasses.dataclass
class PersonDatePatternMetadata:
    full_name: str
    registered_at: datetime = dataclasses.field(
        metadata={'date_pattern': '%Y-%m-%d'}
    )


@date_pattern('%Y-%m-%d')
@dataclasses.dataclass
class PersonDatePatternDecoratorAndMetadata:
    full_name: str
    born_on: datetime
    registered_at: datetime = dataclasses.field(
        metadata={'date_pattern': '%Y-%m-%d %H:%M'}
    )


@dataclasses.dataclass
class FlagRecord:
    is_active: bool


@dataclasses.dataclass
class FlagRecordNoneDefault:
    is_active: bool = None


@dataclasses.dataclass
class PersonWithInitFalse:
    first_name: str
    last_name: str
    years: int = dataclasses.field(init=False)


@dataclasses.dataclass
class PersonWithInitFalseAndDefault:
    first_name: str
    last_name: str
    years: int = dataclasses.field(init=False, default=0)

@dataclasses.dataclass
class PersonWithOptionalYears:
    full_name: str
    years: Optional[int]

@dataclasses.dataclass
class PersonWithDefaultDatetime:
    full_name: str
    born_on: datetime = datetime.now()


class TaxCode:
    def __init__(self, val):
        if re.match(r"\d{9}", val):
            self.val = f"{val[0:3]}-{val[3:5]}-{val[5:9]}"
        elif re.match(r"\d{3}-\d{2}-\d{4}", val):
            self.val = val
        else:
            raise ValueError(f"Invalid tax code: {val!r}")


@dataclasses.dataclass
class PersonWithTaxCode:
    full_name: str
    tax_code: TaxCode


@dataclasses.dataclass
class PersonWithContact:
    full_name: str
    contact: str

