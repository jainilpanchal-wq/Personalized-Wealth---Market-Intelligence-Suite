"""Initial schema — all 5 tables

Revision ID: 001
Revises:
Create Date: 2024-01-01 00:00:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ------------------------------------------------------------------ #
    # companies
    # ------------------------------------------------------------------ #
    op.create_table(
        "companies",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column("ticker", sa.String(10), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("exchange", sa.String(50), nullable=True),
        sa.Column("cik", sa.String(20), nullable=True),
        sa.Column("last_queried_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("NOW()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("NOW()"),
            nullable=False,
        ),
        sa.UniqueConstraint("ticker", name="uq_companies_ticker"),
    )
    op.create_index("idx_companies_ticker", "companies", ["ticker"])

    # ------------------------------------------------------------------ #
    # analysis_sessions
    # ------------------------------------------------------------------ #
    op.create_table(
        "analysis_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column(
            "company_id",
            postgresql.UUID(as_uuid=False),
            sa.ForeignKey("companies.id"),
            nullable=False,
        ),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("NOW()"),
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cached", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("cache_key", sa.String(100), nullable=True),
        sa.Column("error_message", sa.Text, nullable=True),
        sa.Column("total_duration_ms", sa.Integer, nullable=True),
        sa.CheckConstraint(
            "status IN ('pending','running','completed','failed','cancelled')",
            name="ck_sessions_status",
        ),
    )
    op.create_index("idx_sessions_company_id", "analysis_sessions", ["company_id"])
    op.create_index("idx_sessions_status", "analysis_sessions", ["status"])
    op.create_index(
        "idx_sessions_created_at",
        "analysis_sessions",
        ["created_at"],
        postgresql_ops={"created_at": "DESC"},
    )

    # ------------------------------------------------------------------ #
    # agent_executions
    # ------------------------------------------------------------------ #
    op.create_table(
        "agent_executions",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column(
            "session_id",
            postgresql.UUID(as_uuid=False),
            sa.ForeignKey("analysis_sessions.id"),
            nullable=False,
        ),
        sa.Column("agent_name", sa.String(50), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_ms", sa.Integer, nullable=True),
        sa.Column("retry_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("error_msg", sa.Text, nullable=True),
        sa.Column("celery_task_id", sa.String(255), nullable=True),
        sa.CheckConstraint(
            "agent_name IN ('SEC_Filer','Sentiment_Analyst','Technical_Analyst','Critic','Orchestrator')",
            name="ck_agent_exec_agent_name",
        ),
        sa.CheckConstraint(
            "status IN ('pending','running','completed','failed')",
            name="ck_agent_exec_status",
        ),
    )
    op.create_index("idx_agent_exec_session_id", "agent_executions", ["session_id"])
    op.create_index("idx_agent_exec_agent_name", "agent_executions", ["agent_name"])

    # ------------------------------------------------------------------ #
    # citations
    # ------------------------------------------------------------------ #
    op.create_table(
        "citations",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column(
            "session_id",
            postgresql.UUID(as_uuid=False),
            sa.ForeignKey("analysis_sessions.id"),
            nullable=False,
        ),
        sa.Column("agent_name", sa.String(50), nullable=False),
        sa.Column("source_type", sa.String(30), nullable=False),
        sa.Column("source_identifier", sa.Text, nullable=False),
        sa.Column("section_title", sa.String(255), nullable=True),
        sa.Column("chunk_index", sa.Integer, nullable=True),
        sa.Column("url", sa.Text, nullable=True),
        sa.Column(
            "retrieval_timestamp",
            sa.DateTime(timezone=True),
            server_default=sa.text("NOW()"),
            nullable=False,
        ),
        sa.Column("claim_text", sa.Text, nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.CheckConstraint(
            "source_type IN ('sec_filing','news_article','reddit_post','market_data')",
            name="ck_citations_source_type",
        ),
    )
    op.create_index("idx_citations_session_id", "citations", ["session_id"])
    op.create_index("idx_citations_agent_name", "citations", ["agent_name"])

    # ------------------------------------------------------------------ #
    # deep_dive_reports
    # ------------------------------------------------------------------ #
    op.create_table(
        "deep_dive_reports",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column(
            "session_id",
            postgresql.UUID(as_uuid=False),
            sa.ForeignKey("analysis_sessions.id"),
            nullable=False,
            unique=True,
        ),
        sa.Column("payload_json", postgresql.JSONB, nullable=False),
        sa.Column(
            "generated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("NOW()"),
            nullable=False,
        ),
        sa.Column("report_version", sa.Integer, nullable=False, server_default="1"),
    )
    op.create_index("idx_reports_session_id", "deep_dive_reports", ["session_id"])
    op.create_index("idx_reports_generated_at", "deep_dive_reports", ["generated_at"])
    op.create_index(
        "idx_reports_payload",
        "deep_dive_reports",
        ["payload_json"],
        postgresql_using="gin",
    )


def downgrade() -> None:
    op.drop_table("deep_dive_reports")
    op.drop_table("citations")
    op.drop_table("agent_executions")
    op.drop_table("analysis_sessions")
    op.drop_table("companies")
