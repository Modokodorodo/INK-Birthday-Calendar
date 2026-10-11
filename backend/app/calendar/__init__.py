"""Calendar engine: pure functions with no database or web dependencies.

- occurrences: expand persons/events/holidays into dated occurrences
- timeline:    group occurrences into a rolling day-by-day timeline
- planner:     fit a timeline into the available display space
"""

from .dates import annual_date, easter_sunday, is_leap
from .occurrences import (
    EngineOptions,
    EventRecord,
    Occurrence,
    PersonRecord,
    collect_occurrences,
    from_orm_event,
    from_orm_person,
    validate_rule,
)
from .planner import Density, LayoutPlan, PlannedGroup, plan_layout
from .timeline import DayGroup, TimelineEntry, build_timeline

__all__ = [
    "Density",
    "DayGroup",
    "EngineOptions",
    "EventRecord",
    "LayoutPlan",
    "Occurrence",
    "PersonRecord",
    "PlannedGroup",
    "TimelineEntry",
    "annual_date",
    "build_timeline",
    "collect_occurrences",
    "easter_sunday",
    "from_orm_event",
    "from_orm_person",
    "is_leap",
    "plan_layout",
    "validate_rule",
]
