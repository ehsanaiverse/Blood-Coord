import uuid

from sqlalchemy.orm import Session

from app.models.blood_request import BloodRequest
from app.schemas.blood_request import BloodRequestCreate


def create_blood_request(
    db: Session, request_in: BloodRequestCreate, requester_id: int
) -> BloodRequest:
    blood_request = BloodRequest(
        requester_id=requester_id,
        blood_type=request_in.blood_type.value,
        address=request_in.address,
        hospital=request_in.hospital,
        units_needed=request_in.units_needed,
        urgency=request_in.urgency.value,
        patient_context=request_in.patient_context,
        status="PENDING",
    )
    db.add(blood_request)
    db.commit()
    db.refresh(blood_request)
    return blood_request


def get_blood_requests_by_requester(db: Session, requester_id: int) -> list[BloodRequest]:
    return (
        db.query(BloodRequest)
        .filter(BloodRequest.requester_id == requester_id)
        .order_by(BloodRequest.created_at.desc())
        .all()
    )


def get_blood_request_by_public_id(db: Session, public_id: str | uuid.UUID) -> BloodRequest | None:
    str_val = str(public_id)
    try:
        req = db.query(BloodRequest).filter(BloodRequest.public_id == str_val).first()
        if req is not None:
            return req
    except Exception as e:
        import logging
        logging.warning(f"Blood request lookup error: {e}")

    try:
        uuid_val = uuid.UUID(str_val) if not isinstance(public_id, uuid.UUID) else public_id
        return db.query(BloodRequest).filter(BloodRequest.public_id == uuid_val).first()
    except Exception as e:
        import logging
        logging.warning(f"Blood request UUID lookup error: {e}")
        return None


_ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "PENDING": {"FULFILLED", "CLOSED"},
    "FULFILLED": {"CLOSED"},
    "CLOSED": set(),
}


def update_request_status(db: Session, blood_request, new_status: str):
    current = blood_request.status
    allowed = _ALLOWED_TRANSITIONS.get(current, set())
    if new_status not in allowed:
        raise ValueError(
            f"Invalid status transition: {current} -> {new_status}. "
            f"Allowed: {allowed or '(no transitions)'}"
        )
    blood_request.status = new_status
    return blood_request