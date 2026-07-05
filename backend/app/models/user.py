"""ORM model describing a registered user account."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def _utcnow() -> datetime:
    """Return the current timezone-aware UTC timestamp.

    :returns: Current moment as an aware :class:`datetime` in UTC.
    """
    return datetime.now(timezone.utc)


class User(Base):
    """A registered account able to own documents and run searches.

    Only a secure password hash is stored; the raw password never touches the
    database and is never returned by the API.
    """

    __tablename__ = "users"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    username: Mapped[str] = mapped_column(
        String(50), unique=True, index=True, nullable=False
    )
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )
