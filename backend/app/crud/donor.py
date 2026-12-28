import uuid
from datetime import date, datetime, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.donor import Donor
from app.models.donation_record import DonationRecord
from app.schemas.donor import DonorSignup


def get_donor_by_email(db: Session, email: str) -> Donor | None:
    return db.query(Donor).filter(Donor.email == email.lower()).first()


def get_donor_by_public_id(db: Session, public_id: str | uuid.UUID) -> Donor | None:
    str_val = str(public_id)
    try:
        donor = db.query(Donor).filter(Donor.public_id == str_val).first()
        if donor is not None:
            return donor
    except Exception as e:
        import logging
        logging.warning(f"Donor lookup error: {e}")

    try:
        uuid_val = uuid.UUID(str_val) if not isinstance(public_id, uuid.UUID) else public_id
        return db.query(Donor).filter(Donor.public_id == uuid_val).first()
    except Exception as e:
        import logging
        logging.warning(f"Donor UUID lookup error: {e}")
        return None


def create_donor(db: Session, donor_in: DonorSignup) -> Donor:
    donor = Donor(
        name=donor_in.name,
        age=donor_in.age,
        gender=donor_in.gender,
        blood_group=donor_in.blood_group,
        email=donor_in.email.lower(),
        address=donor_in.address,
        hashed_password=hash_password(donor_in.password),
        weight=donor_in.weight,
        health_status=donor_in.health_status,
        last_donation_date=donor_in.last_donation_date,
        email_verified=False,
    )
    db.add(donor)
    db.commit()
    db.refresh(donor)
    return donor


def record_donation(
    db: Session,
    donor_id: int,
    blood_request,
    recipient_name: str,
    completed_at: datetime | None = None,
) -> DonationRecord | None:
    """Snapshot a completed donation so it survives requester account deletion."""
    completed_at = completed_at or datetime.now(timezone.utc)
    existing = (
        db.query(DonationRecord)
        .filter(
            DonationRecord.donor_id == donor_id,
            DonationRecord.blood_request_id == blood_request.id,
        )
        .first()
    )
    if existing:
        return None

    record = DonationRecord(
        donor_id=donor_id,
        blood_request_id=blood_request.id,
        blood_request_public_id=str(blood_request.public_id),
        hospital=blood_request.hospital,
        address=blood_request.address,
        blood_type=blood_request.blood_type,
        units=blood_request.units_needed,
        recipient_name=recipient_name or "",
        completed_at=completed_at,
    )
    db.add(record)
    return record


def get_last_donation_date(db: Session, donor_id: int) -> date | None:
    """Last donation date derived from the donor's completed donation history."""
    latest = (
        db.query(DonationRecord.completed_at)
        .filter(DonationRecord.donor_id == donor_id)
        .order_by(DonationRecord.completed_at.desc())
        .first()
    )
    if latest is None or latest[0] is None:
        return None
    completed_at = latest[0]
    if not hasattr(completed_at, "date"):
        return None
    # Timestamps are stored in UTC; report the date in the server's local zone.
    if completed_at.tzinfo is None:
        completed_at = completed_at.replace(tzinfo=timezone.utc)
    return completed_at.astimezone().date()


def get_donor_ids_with_recent_donation(db: Session, cutoff: date) -> set[int]:
    """Donor IDs with a completed donation after the cooldown cutoff."""
    rows = (
        db.query(DonationRecord.donor_id)
        .filter(func.date(DonationRecord.completed_at) > cutoff)
        .distinct()
        .all()
    )
    return {row[0] for row in rows}
