"""Review, ChangedFile, and Hunk models."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    JSON,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.enums import ChangeType, ReviewSource, ReviewStatus

if TYPE_CHECKING:
    # Resolved by SQLAlchemy's registry at runtime; imported here only for typing.
    from app.models.finding import ContextSnippet, Finding


class Review(Base, TimestampMixin):
    __tablename__ = "reviews"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    repo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    base_branch: Mapped[str | None] = mapped_column(String(200), nullable=True)
    head_branch: Mapped[str | None] = mapped_column(String(200), nullable=True)

    source: Mapped[str] = mapped_column(String(20), default=ReviewSource.PASTED.value)
    provider: Mapped[str] = mapped_column(String(40), default="local")
    status: Mapped[str] = mapped_column(
        String(20), default=ReviewStatus.PENDING.value, index=True, nullable=False
    )
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    diff_text: Mapped[str] = mapped_column(Text, nullable=False)

    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    files: Mapped[list[ChangedFile]] = relationship(
        back_populates="review",
        cascade="all, delete-orphan",
        order_by="ChangedFile.id",
    )
    findings: Mapped[list[Finding]] = relationship(
        back_populates="review",
        cascade="all, delete-orphan",
        order_by="Finding.id",
    )
    snippets: Mapped[list[ContextSnippet]] = relationship(
        back_populates="review",
        cascade="all, delete-orphan",
        order_by="ContextSnippet.score.desc()",
    )


class ChangedFile(Base):
    __tablename__ = "changed_files"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    review_id: Mapped[int] = mapped_column(
        ForeignKey("reviews.id", ondelete="CASCADE"), index=True, nullable=False
    )

    path: Mapped[str] = mapped_column(String(500), nullable=False)
    old_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    change_type: Mapped[str] = mapped_column(String(20), default=ChangeType.MODIFIED.value)
    language: Mapped[str | None] = mapped_column(String(40), nullable=True)
    additions: Mapped[int] = mapped_column(Integer, default=0)
    deletions: Mapped[int] = mapped_column(Integer, default=0)
    is_binary: Mapped[bool] = mapped_column(default=False)

    review: Mapped[Review] = relationship(back_populates="files")
    hunks: Mapped[list[Hunk]] = relationship(
        back_populates="file",
        cascade="all, delete-orphan",
        order_by="Hunk.order_index",
    )


class Hunk(Base):
    __tablename__ = "hunks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    file_id: Mapped[int] = mapped_column(
        ForeignKey("changed_files.id", ondelete="CASCADE"), index=True, nullable=False
    )
    order_index: Mapped[int] = mapped_column(Integer, default=0)

    old_start: Mapped[int] = mapped_column(Integer, default=0)
    old_lines: Mapped[int] = mapped_column(Integer, default=0)
    new_start: Mapped[int] = mapped_column(Integer, default=0)
    new_lines: Mapped[int] = mapped_column(Integer, default=0)
    section_heading: Mapped[str | None] = mapped_column(String(300), nullable=True)

    # Structured line data: list of {type, old_lineno, new_lineno, content}.
    lines: Mapped[list[dict]] = mapped_column(JSON, default=list)

    file: Mapped[ChangedFile] = relationship(back_populates="hunks")


