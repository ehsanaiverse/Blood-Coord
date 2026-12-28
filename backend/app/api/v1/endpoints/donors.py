# donor CRUD/profile

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.crud.donor import get_last_donation_date
from app.crud.blood_request import get_blood_request_by_public_id
from app.crud.chat import get_or_create_thread
from app.dependencies import get_current_donor
from app.models.donation_record import DonationRecord
from app.models.donor import Donor
from app.models.donor_request import DonorRequest
from app.models.notification import Notification
from app.rate_limit import check_rate_limit
from app.schemas.blood_request import BloodRequestOut  # reuse existing schema
from app.schemas.donor import DonationHistoryItem, DonorMeOut, DonorOut
from app.schemas.notification import NotificationOut
from app.services.matching import find_matching_requests_for_donor

router = APIRouter(prefix="/donors", tags=["donors"])


class DonorUpdate(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=100)
    age: int | None = Field(None, ge=18, le=100)
    gender: str | None = Field(None, pattern="^(male|female|other)$")
    address: str | None = Field(None, min_length=3, max_length=500)
    weight: float | None = Field(None, ge=30, le=300)
    health_status: str | None = Field(None, max_length=200)
    available_to_donate: bool | None = None


def _donor_me_out(db: Session, donor: Donor) -> DonorMeOut:
    """Profile response with last_donation_date derived from donation history.

    eligible_status reflects the 120-day cooldown too, matching what the
    matching engine allows, so the dashboard never calls a donor on
    cooldown eligible.
    """
    from app.services.matching import donors_on_cooldown

    out = DonorMeOut.model_validate(donor)
    out.last_donation_date = get_last_donation_date(db, donor.id)
    out.eligible_status = bool(donor.eligible_status) and donor.id not in donors_on_cooldown(db)
    return out


@router.get("/me", response_model=DonorMeOut)
def read_my_profile(
    current_donor: Donor = Depends(get_current_donor),
    db: Session = Depends(get_db),
):
    return _donor_me_out(db, current_donor)


@router.patch("/me", response_model=DonorMeOut)
def update_my_profile(
    payload: DonorUpdate,
    current_donor: Donor = Depends(get_current_donor),
    db: Session = Depends(get_db),
):
    check_rate_limit(f"profile_upd:donor:{current_donor.id}", max_attempts=20)
    update_data = payload.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(current_donor, key, value)
    db.commit()
    db.refresh(current_donor)
    return _donor_me_out(db, current_donor)


@router.get("/me/donation-history", response_model=list[DonationHistoryItem])
def get_my_donation_history(
    current_donor: Donor = Depends(get_current_donor),
    db: Session = Depends(get_db),
):
    """Completed donations recorded when a requester confirms this donor gave blood."""
    records = (
        db.query(DonationRecord)
        .filter(DonationRecord.donor_id == current_donor.id)
        .order_by(DonationRecord.completed_at.desc())
        .all()
    )
    return [
        DonationHistoryItem(
            id=str(record.public_id),
            date=record.completed_at,
            hospital=record.hospital,
            units=record.units,
            blood_type=record.blood_type,
            recipient=record.recipient_name or "Deleted account",
            status="Completed",
        )
        for record in records
    ]


@router.get("/me/notifications", response_model=list[NotificationOut])
def get_my_notifications(
    current_donor: Donor = Depends(get_current_donor),
    db: Session = Depends(get_db),
):
    return (
        db.query(Notification)
        .filter(Notification.donor_id == current_donor.id)
        .order_by(Notification.created_at.desc())
        .limit(50)
        .all()
    )


@router.get("/me/notifications/unread-count")
def get_unread_count(
    current_donor: Donor = Depends(get_current_donor),
    db: Session = Depends(get_db),
):
    count = (
        db.query(Notification)
        .filter(Notification.donor_id == current_donor.id, Notification.is_read.is_(False))
        .count()
    )
    return {"count": count}


@router.patch("/me/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: int,
    current_donor: Donor = Depends(get_current_donor),
    db: Session = Depends(get_db),
):
    notif = (
        db.query(Notification)
        .filter(Notification.id == notification_id, Notification.donor_id == current_donor.id)
        .first()
    )
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found")
    notif.is_read = True
    db.commit()
    return {"ok": True}


@router.post("/me/notifications/read-all")
def mark_all_read(
    current_donor: Donor = Depends(get_current_donor),
    db: Session = Depends(get_db),
):
    db.query(Notification).filter(
        Notification.donor_id == current_donor.id, Notification.is_read.is_(False)
    ).update({"is_read": True})
    db.commit()
    return {"ok": True}


class MatchResponsePayload(BaseModel):
    action: Literal["ACCEPT", "REJECT"]


@router.get("/me/matching-requests", response_model=list[BloodRequestOut])
def get_my_matching_requests(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_donor: Donor = Depends(get_current_donor),
    db: Session = Depends(get_db),
):
    all_requests = find_matching_requests_for_donor(db, current_donor)
    return all_requests[offset:offset + limit]


@router.post("/me/matching-requests/{blood_request_public_id}/respond")
def respond_to_matching_request(
    blood_request_public_id: str,
    payload: MatchResponsePayload,
    current_donor: Donor = Depends(get_current_donor),
    db: Session = Depends(get_db),
):
    """Accept or decline an open blood request directly from the donor response desk."""
    matching_ids = {r.id for r in find_matching_requests_for_donor(db, current_donor)}
    blood_request = get_blood_request_by_public_id(db, blood_request_public_id)
    if not blood_request or blood_request.id not in matching_ids:
        raise HTTPException(status_code=404, detail="Matching request not found")

    new_status = "ACCEPTED" if payload.action == "ACCEPT" else "REJECTED"
    donor_request = DonorRequest(
        blood_request_id=blood_request.id,
        requester_id=blood_request.requester_id,
        donor_id=current_donor.id,
        status=new_status,
    )
    db.add(donor_request)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="Request already processed")
    db.refresh(donor_request)

    if new_status == "ACCEPTED":
        get_or_create_thread(
            db,
            donor_id=current_donor.id,
            requester_id=blood_request.requester_id,
            blood_request_id=blood_request.id,
        )
        notif = Notification(
            requester_id=blood_request.requester_id,
            title="Donor accepted your request",
            message=(
                f"{current_donor.name} ({current_donor.blood_group}) accepted your "
                f"blood request at {blood_request.hospital}"
            ),
            type="donation",
            blood_request_id=blood_request.id,
        )
        db.add(notif)
        db.commit()

    return {"status": new_status, "blood_request_public_id": str(blood_request.public_id)}