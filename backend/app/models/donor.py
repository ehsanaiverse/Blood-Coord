# Donor model: name, age, gender, blood_group, phone, address,
# last_donation_date, health_status, weight, available, eligible

from sqlalchemy import Boolean, Column, Date, Float, Integer, String

from app.core.database import Base
from app.core.utils import uuid_column


class Donor(Base):
    __tablename__ = "donors"

    id = Column(Integer, primary_key=True, index=True)
    public_id = uuid_column()

    name = Column(String, nullable=False)
    age = Column(Integer, nullable=False)
    gender = Column(String, nullable=False)
    blood_group = Column(String, nullable=False, index=True)

    phone_number = Column(String, unique=True, nullable=False, index=True)
    address = Column(String, nullable=False)

    hashed_password = Column(String, nullable=False)

    weight = Column(Float, nullable=True)
    health_status = Column(String, nullable=True)
    last_donation_date = Column(Date, nullable=True)

    available_to_donate = Column(Boolean, default=True)
    eligible_status = Column(Boolean, default=True)
    phone_verified = Column(Boolean, default=False)
    # Nullable so pre-email accounts survive the column addition;
    # signup requires an email. Unique + indexed for duplicate checks.
    email = Column(String, unique=True, nullable=True, index=True)
    email_verified = Column(Boolean, default=False)
