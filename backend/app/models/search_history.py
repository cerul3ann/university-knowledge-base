"""ORM model recording executed search queries."""

from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def _utcnow() -> datetime:
    """Return the current timezone-aware UTC timestamp.

    :returns: Current moment as an aware :class:`datetime` in UTC.
    """
    return datetime.now(timezone.utc)


class SearchHistory(Base):
    """A single executed search query and the number of results it returned."""

    __tablename__ = "search_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id"), index=True, nullable=False
    )
    query: Mapped[str] = mapped_column(String(1024), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )
    results_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
