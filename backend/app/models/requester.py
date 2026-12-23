# Requester model: name, phone, address

from sqlalchemy import Boolean, Column, Integer, String
from sqlalchemy.orm import relationship

from app.core.database import Base
from app.core.utils import uuid_column


class Requester(Base):
    __tablename__ = "requesters"

    id = Column(Integer, primary_key=True, index=True)
    public_id = uuid_column()

    name = Column(String, nullable=False)
    email = Column(String, unique=True, nullable=False, index=True)
    address = Column(String, nullable=False)

    hashed_password = Column(String, nullable=False)
    email_verified = Column(Boolean, default=False)

    blood_requests = relationship(
        "BloodRequest", back_populates="requester", cascade="all, delete-orphan"
    )
