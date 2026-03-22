from datetime import date, datetime, time

from sqlalchemy import JSON, Date, DateTime, String, Text, Time
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


class Interaction(Base):
    __tablename__ = "interactions"

    id: Mapped[int] = mapped_column(primary_key=True, index=True, autoincrement=True)
    hcp_name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    interaction_type: Mapped[str] = mapped_column(String(50), nullable=False, default="Meeting")
    interaction_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    interaction_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    notes: Mapped[str] = mapped_column(Text, nullable=False)
    topics: Mapped[list[str]] = mapped_column(JSON, default=list)
    materials: Mapped[list[str]] = mapped_column(JSON, default=list)
    samples: Mapped[list[str]] = mapped_column(JSON, default=list)
    sentiment: Mapped[str] = mapped_column(String(20), default="neutral")
    outcome: Mapped[str] = mapped_column(Text, default="")
    follow_up_action: Mapped[str] = mapped_column(Text, default="")
    follow_up_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )
