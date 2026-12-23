# Snapshot of a completed donation, kept independently of the requester and
# blood request so donor donation history survives requester account deletion.

from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String

from app.core.database import Base
from app.core.utils import uuid_column


class DonationRecord(Base):
    __tablename__ = "donation_records"

    id = Column(Integer, primary_key=True, index=True)
    public_id = uuid_column()

    donor_id = Column(Integer, ForeignKey("donors.id"), nullable=False, index=True)
    blood_request_id = Column(Integer, nullable=True, index=True)
    blood_request_public_id = Column(String, nullable=True)

    hospital = Column(String, nullable=False)
    address = Column(String, nullable=True)
    blood_type = Column(String, nullable=False)
    units = Column(Integer, nullable=False, default=1)
    recipient_name = Column(String, nullable=False, default="")

    completed_at = Column(
        DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), index=True
    )
