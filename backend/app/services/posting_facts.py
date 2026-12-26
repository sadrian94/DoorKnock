"""Explicit listing facts. Import timestamps and inferred pay defaults are not evidence."""
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..clock import local_today


class PostingFacts(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    published_on: str | None = None
    verified_open_on: str | None = None
    industry: str | None = Field(None, min_length=1, max_length=100)
    minimum_usd: float | None = Field(None, strict=True, ge=0.01, multiple_of=0.01, allow_inf_nan=False)
    period: Literal['hour', 'year'] | None = None

    @field_validator('published_on', 'verified_open_on')
    @classmethod
    def valid_day(cls, value):
        if value is not None:
            day = date.fromisoformat(value)
            if day.isoformat() != value or day.year < 2000:
                raise ValueError('Use a valid calendar date')
        return value

    @model_validator(mode='after')
    def consistent(self):
        if self.published_on and self.verified_open_on and self.published_on > self.verified_open_on:
            raise ValueError('Verification cannot precede publication')
        if (self.minimum_usd is None) != (self.period is None):
            raise ValueError('Minimum pay requires a matching pay period')
        return self

    def stored(self):
        return self.model_dump_json(exclude_none=True) if self.model_dump(exclude_none=True) else None


class PostingInput(PostingFacts):
    """Check the current local calendar on input only. Saved dates survive time zone changes."""

    @field_validator('published_on', 'verified_open_on')
    @classmethod
    def not_future(cls, value):
        if value and value > local_today().isoformat():
            raise ValueError('Use a date through today')
        return value


def read_facts(raw, *, strict=False):
    try:
        return PostingFacts.model_validate_json(raw).model_dump(exclude_none=True) if raw is not None else {}
    except ValueError:
        if strict:
            raise
        return {}
