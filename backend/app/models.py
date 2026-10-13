"""SQLAlchemy ORM models.

Dates are stored as calendar dates and times as local wall-clock times in the
household timezone (see ARCHITECTURE.md, "Time handling"). This keeps recurring
events stable across daylight saving transitions and timezone changes.
"""

from __future__ import annotations

import datetime as dt
from typing import Optional

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text, Time
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base

EVENT_TYPES = ("birthday", "anniversary", "holiday", "vacation", "event", "reminder", "custom")
DEFAULT_CATEGORIES = ["Familie", "Vrienden", "Collega's", "Buren"]


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)


class TimestampMixin:
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow, nullable=False
    )


class Person(TimestampMixin, Base):
    __tablename__ = "person"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    # Full birth date when the year is known; month/day are always set.
    date_of_birth: Mapped[Optional[dt.date]] = mapped_column(Date)
    birthday_month: Mapped[int] = mapped_column(Integer, nullable=False)
    birthday_day: Mapped[int] = mapped_column(Integer, nullable=False)
    category: Mapped[Optional[str]] = mapped_column(String(60))
    show_age: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text)

    events: Mapped[list["Event"]] = relationship(back_populates="related_person")

    @property
    def birth_year(self) -> Optional[int]:
        return self.date_of_birth.year if self.date_of_birth else None


class Event(TimestampMixin, Base):
    __tablename__ = "event"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    event_type: Mapped[str] = mapped_column(String(20), nullable=False, default="event")
    start_date: Mapped[dt.date] = mapped_column(Date, nullable=False, index=True)
    end_date: Mapped[Optional[dt.date]] = mapped_column(Date)
    all_day: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    start_time: Mapped[Optional[dt.time]] = mapped_column(Time)
    # RFC 5545 RRULE body, e.g. "FREQ=YEARLY" or "FREQ=WEEKLY;INTERVAL=2".
    recurrence_rule: Mapped[Optional[str]] = mapped_column(String(255))
    related_person_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("person.id", ondelete="SET NULL")
    )
    show_anniversary_count: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    category: Mapped[Optional[str]] = mapped_column(String(60))
    # "manual", "sample" or an integration key such as "ics:<feed>".
    source: Mapped[str] = mapped_column(String(60), default="manual", nullable=False)
    external_id: Mapped[Optional[str]] = mapped_column(String(255), index=True)

    related_person: Mapped[Optional[Person]] = relationship(back_populates="events")


class ApplicationSettings(Base):
    """Single-row table (id = 1) holding household-wide settings."""

    __tablename__ = "application_settings"

    id: Mapped[int] = mapped_column(primary_key=True, default=1)
    timezone: Mapped[str] = mapped_column(String(64), default="Europe/Brussels", nullable=False)
    language: Mapped[str] = mapped_column(String(8), default="nl", nullable=False)
    display_title: Mapped[str] = mapped_column(String(40), default="INK Calendar", nullable=False)
    past_days: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    future_days: Mapped[int] = mapped_column(Integer, default=31, nullable=False)
    adaptive_window: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    max_future_days: Mapped[int] = mapped_column(Integer, default=90, nullable=False)
    display_theme: Mapped[str] = mapped_column(String(20), default="minimal", nullable=False)
    display_orientation: Mapped[str] = mapped_column(String(10), default="landscape", nullable=False)
    # Rotate the device image by 180° (panel mounted the other way round).
    display_flip: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    display_profile: Mapped[str] = mapped_column(String(40), default="TRMNL_OG", nullable=False)
    color_mode: Mapped[str] = mapped_column(String(10), default="auto", nullable=False)
    font_scale: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    min_font_px: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    show_ages: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    leap_day_rule: Mapped[str] = mapped_column(String(10), default="feb28", nullable=False)
    holiday_region: Mapped[str] = mapped_column(String(8), default="BE", nullable=False)
    daily_refresh_time: Mapped[str] = mapped_column(String(5), default="04:00", nullable=False)
    refresh_interval_minutes: Mapped[int] = mapped_column(Integer, default=1440, nullable=False)
    categories: Mapped[list] = mapped_column(JSON, default=lambda: list(DEFAULT_CATEGORIES))


class Device(Base):
    __tablename__ = "device"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    display_model: Mapped[str] = mapped_column(String(40), nullable=False)
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)
    color_mode: Mapped[str] = mapped_column(String(10), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    refresh_requested: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_image_version: Mapped[Optional[str]] = mapped_column(String(64))
    last_seen: Mapped[Optional[dt.datetime]] = mapped_column(DateTime)
    last_refresh: Mapped[Optional[dt.datetime]] = mapped_column(DateTime)
    battery_level: Mapped[Optional[int]] = mapped_column(Integer)
    battery_voltage: Mapped[Optional[float]] = mapped_column(Float)
    rssi: Mapped[Optional[int]] = mapped_column(Integer)
    firmware_version: Mapped[Optional[str]] = mapped_column(String(40))
    last_error: Mapped[Optional[str]] = mapped_column(String(255))
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


class AdminUser(Base):
    __tablename__ = "admin_user"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
