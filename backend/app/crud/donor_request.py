import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.donor_request import DonorRequest
from app.models.blood_request import BloodRequest
from app.models.donor import Donor
from app.models.requester import Requester


def create_donor_request(
    db: Session, blood_request_id: int, requester_id: int, donor_id: int
) -> DonorRequest:
    existing = (
        db.query(DonorRequest)
        .filter(
            DonorRequest.donor_id == donor_id,
            DonorRequest.blood_request_id == blood_request_id,
        )
        .first()
    )
    if existing:
        return existing

    donor_request = DonorRequest(
        blood_request_id=blood_request_id,
        requester_id=requester_id,
        donor_id=donor_id,
        status="PENDING",
    )
    db.add(donor_request)
    db.commit()
    db.refresh(donor_request)
    return donor_request


def resend_donor_request(
    db: Session, blood_request_id: int, requester_id: int, donor_id: int
) -> tuple[DonorRequest, bool]:
    """Create a new request, or reopen a declined one. Returns (row, was_resent)."""
    existing = (
        db.query(DonorRequest)
        .filter(
            DonorRequest.donor_id == donor_id,
            DonorRequest.blood_request_id == blood_request_id,
        )
        .first()
    )
    if existing:
        if existing.status == "REJECTED":
            existing.status = "PENDING"
            existing.created_at = datetime.now(timezone.utc)
            db.commit()
            db.refresh(existing)
            return existing, True
        return existing, False

    donor_request = create_donor_request(db, blood_request_id, requester_id, donor_id)
    return donor_request, True


def get_incoming_requests_for_donor(db: Session, donor_id: int) -> list[DonorRequest]:
    return (
        db.query(DonorRequest)
        .join(BloodRequest, DonorRequest.blood_request_id == BloodRequest.id)
        .filter(
            DonorRequest.donor_id == donor_id,
            DonorRequest.status == "PENDING",
            BloodRequest.status == "PENDING",
        )
        .order_by(DonorRequest.created_at.desc())
        .all()
    )


def get_accepted_requests_for_donor(db: Session, donor_id: int) -> list[DonorRequest]:
    return (
        db.query(DonorRequest)
        .join(BloodRequest, DonorRequest.blood_request_id == BloodRequest.id)
        .filter(
            DonorRequest.donor_id == donor_id,
            DonorRequest.status == "ACCEPTED",
            BloodRequest.status == "PENDING",
        )
        .order_by(DonorRequest.created_at.desc())
        .all()
    )


def get_connections_for_requester(db: Session, requester_id: int) -> list[DonorRequest]:
    return (
        db.query(DonorRequest)
        .filter(DonorRequest.requester_id == requester_id)
        .order_by(DonorRequest.created_at.desc())
        .all()
    )


def get_donor_request_by_public_id(db: Session, public_id: str) -> DonorRequest | None:
    str_val = str(public_id)
    try:
        result = db.query(DonorRequest).filter(DonorRequest.public_id == str_val).first()
        if result is not None:
            return result
    except Exception:
        pass

    try:
        import uuid as _uuid
        uuid_val = _uuid.UUID(str_val)
        return db.query(DonorRequest).filter(DonorRequest.public_id == uuid_val).first()
    except Exception:
        return None


VALID_STATUSES = {"PENDING", "ACCEPTED", "REJECTED", "COMPLETED"}


def update_donor_request_status(db: Session, donor_request: DonorRequest, status: str) -> DonorRequest:
    if status not in VALID_STATUSES:
        raise ValueError(f"Invalid status: {status}")
    donor_request = db.query(DonorRequest).filter(DonorRequest.id == donor_request.id).with_for_update().first()
    donor_request.status = status
    db.commit()
    db.refresh(donor_request)
    return donor_request


def get_donor_request_by_donor_and_blood_request(
    db: Session, donor_id: int, blood_request_id: int
) -> DonorRequest | None:
    return (
        db.query(DonorRequest)
        .filter(
            DonorRequest.donor_id == donor_id,
            DonorRequest.blood_request_id == blood_request_id,
        )
        .first()
    )


def donor_request_exists(db: Session, donor_id: int, blood_request_id: int) -> bool:
    return (
        db.query(DonorRequest)
        .filter(
            DonorRequest.donor_id == donor_id,
            DonorRequest.blood_request_id == blood_request_id,
        )
        .first()
        is not None
    )
