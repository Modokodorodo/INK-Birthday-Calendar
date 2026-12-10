"""Pydantic request/response schemas with user-facing (Dutch) validation messages."""

from __future__ import annotations

import datetime as dt
import re
import zoneinfo
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .calendar import validate_rule
from .models import EVENT_TYPES

EventType = Literal["birthday", "anniversary", "holiday", "vacation", "event", "reminder", "custom"]
assert set(EventType.__args__) == set(EVENT_TYPES)  # type: ignore[attr-defined]


def _valid_month_day(month: int, day: int) -> bool:
    try:
        dt.date(2000, month, day)  # leap year: allows 29 February
        return True
    except ValueError:
        return False


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --------------------------------------------------------------------------
# Persons


class PersonIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    birthday_month: int = Field(ge=1, le=12)
    birthday_day: int = Field(ge=1, le=31)
    birth_year: Optional[int] = Field(default=None, ge=1900, le=2100)
    category: Optional[str] = Field(default=None, max_length=60)
    show_age: bool = True
    notes: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("name")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("Vul een naam in")
        return v

    @field_validator("category", "notes")
    @classmethod
    def _empty_none(cls, v):
        return v.strip() or None if isinstance(v, str) else v

    @model_validator(mode="after")
    def _check_date(self):
        if not _valid_month_day(self.birthday_month, self.birthday_day):
            raise ValueError("Deze datum bestaat niet")
        if self.birth_year is not None:
            if self.birthday_month == 2 and self.birthday_day == 29:
                try:
                    dt.date(self.birth_year, 2, 29)
                except ValueError:
                    raise ValueError(f"{self.birth_year} is geen schrikkeljaar") from None
            if dt.date(self.birth_year, self.birthday_month, self.birthday_day) > dt.date.today():
                raise ValueError("De geboortedatum ligt in de toekomst")
        return self

    def to_model_fields(self) -> dict:
        return dict(
            name=self.name,
            birthday_month=self.birthday_month,
            birthday_day=self.birthday_day,
            date_of_birth=(
                dt.date(self.birth_year, self.birthday_month, self.birthday_day)
                if self.birth_year
                else None
            ),
            category=self.category,
            show_age=self.show_age,
            notes=self.notes,
        )


class PersonOut(ORM):
    id: int
    name: str
    birthday_month: int
    birthday_day: int
    birth_year: Optional[int]
    date_of_birth: Optional[dt.date]
    category: Optional[str]
    show_age: bool
    notes: Optional[str]
    created_at: dt.datetime
    updated_at: dt.datetime
    # Computed relative to "today" in the household timezone:
    next_birthday: Optional[dt.date] = None
    days_until: Optional[int] = None
    turns: Optional[int] = None


class PersonMatch(BaseModel):
    """Persons that look like the same person, with a Dutch reason."""

    reason: str
    persons: list[PersonOut]


# --------------------------------------------------------------------------
# Events

RECURRENCE_PRESETS = {
    "none": None,
    "yearly": "FREQ=YEARLY",
    "monthly": "FREQ=MONTHLY",
    "weekly": "FREQ=WEEKLY",
    "daily": "FREQ=DAILY",
}


class EventIn(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    description: Optional[str] = Field(default=None, max_length=2000)
    event_type: EventType = "event"
    start_date: dt.date
    end_date: Optional[dt.date] = None
    all_day: bool = True
    start_time: Optional[dt.time] = None
    recurrence_rule: Optional[str] = Field(default=None, max_length=255)
    related_person_id: Optional[int] = None
    show_anniversary_count: bool = False
    category: Optional[str] = Field(default=None, max_length=60)

    @field_validator("title")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("Vul een titel in")
        return v

    @field_validator("description", "category", "recurrence_rule")
    @classmethod
    def _empty_none(cls, v):
        return v.strip() or None if isinstance(v, str) else v

    @model_validator(mode="after")
    def _check(self):
        if self.end_date is not None:
            if self.end_date < self.start_date:
                raise ValueError("De einddatum ligt vóór de begindatum")
            if self.end_date == self.start_date:
                self.end_date = None
        if self.all_day:
            self.start_time = None
        elif self.start_time is None:
            raise ValueError("Kies een tijdstip of maak er een hele-dag-gebeurtenis van")
        if self.recurrence_rule:
            rule = self.recurrence_rule.upper().removeprefix("RRULE:")
            if not re.fullmatch(r"[A-Z0-9=;,+\-]+", rule):
                raise ValueError("Ongeldige herhaling")
            try:
                validate_rule(rule)
            except ValueError:
                raise ValueError("Ongeldige herhaling") from None
            self.recurrence_rule = rule
        return self


class EventOut(ORM):
    id: int
    title: str
    description: Optional[str]
    event_type: str
    start_date: dt.date
    end_date: Optional[dt.date]
    all_day: bool
    start_time: Optional[dt.time]
    recurrence_rule: Optional[str]
    related_person_id: Optional[int]
    show_anniversary_count: bool
    category: Optional[str]
    source: str
    external_id: Optional[str]
    created_at: dt.datetime
    updated_at: dt.datetime


class OccurrenceOut(BaseModel):
    key: str
    date: dt.date
    end_date: dt.date
    title: str
    event_type: str
    years: Optional[int]
    time: Optional[dt.time]
    person_id: Optional[int]
    event_id: Optional[int]
    category: Optional[str]
    source: str
    days_until: int


# --------------------------------------------------------------------------
# Settings

_TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


class SettingsBase(BaseModel):
    timezone: str = "Europe/Brussels"
    language: Literal["nl", "en"] = "nl"
    display_title: str = Field(default="INK Calendar", min_length=1, max_length=40)
    past_days: int = Field(default=5, ge=0, le=14)
    future_days: int = Field(default=31, ge=1, le=120)
    adaptive_window: bool = True
    max_future_days: int = Field(default=90, ge=1, le=366)
    display_theme: Literal["minimal", "timeline", "typographic"] = "minimal"
    display_orientation: Literal["landscape", "portrait"] = "landscape"
    display_flip: bool = False
    display_profile: str = "TRMNL_OG"
    color_mode: Literal["auto", "mono"] = "auto"
    font_scale: float = Field(default=1.0, ge=0.8, le=1.3)
    min_font_px: int = Field(default=15, ge=10, le=24)
    show_ages: bool = True
    leap_day_rule: Literal["feb28", "mar1"] = "feb28"
    holiday_region: Literal["none", "BE", "NL"] = "BE"
    daily_refresh_time: str = "04:00"
    refresh_interval_minutes: int = Field(default=1440, ge=15, le=1440)
    categories: list[str] = Field(default_factory=list, max_length=30)


class SettingsIn(SettingsBase):
    @field_validator("timezone")
    @classmethod
    def _tz(cls, v: str) -> str:
        try:
            zoneinfo.ZoneInfo(v)
        except Exception:
            raise ValueError("Onbekende tijdzone") from None
        return v

    @field_validator("daily_refresh_time")
    @classmethod
    def _time(cls, v: str) -> str:
        if not _TIME.match(v):
            raise ValueError("Gebruik het formaat UU:MM, bijvoorbeeld 04:00")
        return v

    @field_validator("display_profile")
    @classmethod
    def _profile(cls, v: str) -> str:
        from .rendering.profiles import PROFILES

        if v not in PROFILES:
            raise ValueError("Onbekend schermprofiel")
        return v

    @field_validator("categories")
    @classmethod
    def _cats(cls, v: list[str]) -> list[str]:
        seen, out = set(), []
        for c in v:
            c = " ".join(c.split())[:60]
            if c and c.lower() not in seen:
                seen.add(c.lower())
                out.append(c)
        return out

    @model_validator(mode="after")
    def _window(self):
        if self.max_future_days < self.future_days:
            self.max_future_days = self.future_days
        return self


class SettingsOut(SettingsBase, ORM):
    pass


# --------------------------------------------------------------------------
# Devices


class DeviceIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    display_model: str = "TRMNL_OG"


class DeviceUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=80)
    display_model: Optional[str] = None


class DeviceOut(ORM):
    id: int
    name: str
    display_model: str
    width: int
    height: int
    color_mode: str
    refresh_requested: bool
    last_image_version: Optional[str]
    last_seen: Optional[dt.datetime]
    last_refresh: Optional[dt.datetime]
    battery_level: Optional[int]
    battery_voltage: Optional[float]
    rssi: Optional[int]
    firmware_version: Optional[str]
    last_error: Optional[str]
    created_at: dt.datetime


class DeviceCreated(DeviceOut):
    token: str


class DeviceStatusIn(BaseModel):
    battery_level: Optional[int] = Field(default=None, ge=0, le=100)
    battery_voltage: Optional[float] = Field(default=None, ge=0, le=10)
    rssi: Optional[int] = Field(default=None, ge=-130, le=0)
    firmware_version: Optional[str] = Field(default=None, max_length=40)
    image_version: Optional[str] = Field(default=None, max_length=64)
    displayed: bool = False  # True when the panel was actually refreshed
    error: Optional[str] = Field(default=None, max_length=255)


# --------------------------------------------------------------------------
# Auth


class LoginIn(BaseModel):
    username: str = "admin"
    password: str = Field(min_length=1, max_length=200)


class PasswordChangeIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=200)
