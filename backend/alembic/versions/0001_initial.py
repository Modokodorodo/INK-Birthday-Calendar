"""Initial schema: person, event, settings, device, admin user.

Revision ID: 0001_initial
Revises:
Create Date: 2026-10-10
"""

import sqlalchemy as sa
from alembic import op

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "person",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("date_of_birth", sa.Date()),
        sa.Column("birthday_month", sa.Integer(), nullable=False),
        sa.Column("birthday_day", sa.Integer(), nullable=False),
        sa.Column("category", sa.String(60)),
        sa.Column("show_age", sa.Boolean(), nullable=False),
        sa.Column("notes", sa.Text()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_person_name", "person", ["name"])

    op.create_table(
        "event",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("event_type", sa.String(20), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date()),
        sa.Column("all_day", sa.Boolean(), nullable=False),
        sa.Column("start_time", sa.Time()),
        sa.Column("recurrence_rule", sa.String(255)),
        sa.Column(
            "related_person_id",
            sa.Integer(),
            sa.ForeignKey("person.id", ondelete="SET NULL"),
        ),
        sa.Column("show_anniversary_count", sa.Boolean(), nullable=False),
        sa.Column("category", sa.String(60)),
        sa.Column("source", sa.String(60), nullable=False),
        sa.Column("external_id", sa.String(255)),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_event_start_date", "event", ["start_date"])
    op.create_index("ix_event_external_id", "event", ["external_id"])

    op.create_table(
        "application_settings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("timezone", sa.String(64), nullable=False),
        sa.Column("language", sa.String(8), nullable=False),
        sa.Column("display_title", sa.String(40), nullable=False),
        sa.Column("past_days", sa.Integer(), nullable=False),
        sa.Column("future_days", sa.Integer(), nullable=False),
        sa.Column("adaptive_window", sa.Boolean(), nullable=False),
        sa.Column("max_future_days", sa.Integer(), nullable=False),
        sa.Column("display_theme", sa.String(20), nullable=False),
        sa.Column("display_orientation", sa.String(10), nullable=False),
        sa.Column("display_profile", sa.String(40), nullable=False),
        sa.Column("color_mode", sa.String(10), nullable=False),
        sa.Column("font_scale", sa.Float(), nullable=False),
        sa.Column("min_font_px", sa.Integer(), nullable=False),
        sa.Column("show_ages", sa.Boolean(), nullable=False),
        sa.Column("leap_day_rule", sa.String(10), nullable=False),
        sa.Column("holiday_region", sa.String(8), nullable=False),
        sa.Column("daily_refresh_time", sa.String(5), nullable=False),
        sa.Column("refresh_interval_minutes", sa.Integer(), nullable=False),
        sa.Column("categories", sa.JSON()),
    )

    op.create_table(
        "device",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("display_model", sa.String(40), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        sa.Column("color_mode", sa.String(10), nullable=False),
        sa.Column("orientation", sa.String(10), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("refresh_requested", sa.Boolean(), nullable=False),
        sa.Column("last_image_version", sa.String(64)),
        sa.Column("last_seen", sa.DateTime()),
        sa.Column("last_refresh", sa.DateTime()),
        sa.Column("battery_level", sa.Integer()),
        sa.Column("battery_voltage", sa.Float()),
        sa.Column("rssi", sa.Integer()),
        sa.Column("firmware_version", sa.String(40)),
        sa.Column("last_error", sa.String(255)),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )

    op.create_table(
        "admin_user",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("username", sa.String(60), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("admin_user")
    op.drop_table("device")
    op.drop_table("application_settings")
    op.drop_index("ix_event_external_id", "event")
    op.drop_index("ix_event_start_date", "event")
    op.drop_table("event")
    op.drop_index("ix_person_name", "person")
    op.drop_table("person")
