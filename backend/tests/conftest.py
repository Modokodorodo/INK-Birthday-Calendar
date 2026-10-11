"""Test configuration: an isolated data directory per test session.

Environment variables must be set before `app` modules are imported because
configuration and the database engine are created at import time.
"""

import os
import tempfile

_tmp = tempfile.mkdtemp(prefix="ink-test-")
os.environ["INK_DATA_DIR"] = _tmp
os.environ["INK_ADMIN_PASSWORD"] = "test-password"
os.environ["INK_AUTH_ENABLED"] = "true"
os.environ["INK_SAMPLE_DATA"] = "false"
os.environ["INK_FRONTEND_DIST"] = os.path.join(_tmp, "no-frontend")

import datetime as dt  # noqa: E402

import pytest  # noqa: E402

from app.calendar import EventRecord, PersonRecord  # noqa: E402


@pytest.fixture
def person():
    def make(id=1, name="Emma", month=3, day=21, year=None, show_age=True):
        return PersonRecord(id=id, name=name, birthday_month=month, birthday_day=day, birth_year=year, show_age=show_age)

    return make


@pytest.fixture
def event():
    def make(id=1, title="Iets", event_type="event", start=dt.date(2026, 1, 1), end=None, rule=None, count=False, **kw):
        return EventRecord(
            id=id,
            title=title,
            event_type=event_type,
            start_date=start,
            end_date=end,
            recurrence_rule=rule,
            show_anniversary_count=count,
            **kw,
        )

    return make
