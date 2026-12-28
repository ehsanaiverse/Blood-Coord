# create/view blood requests

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from pydantic import BaseModel, field_validator
import uuid as _uuid

from app.api.v1.endpoints.chat import user_manager
from app.core.database import get_db
from app.crud.blood_request import create_blood_request, get_blood_requests_by_requester, update_request_status
from app.crud.chat import get_threads_for_request, create_message
from app.crud.donor import get_donor_by_public_id, record_donation
from app.crud.donor_request import create_donor_request, resend_donor_request
from app.dependencies import get_current_requester
from app.models.requester import Requester
from app.models.donor import Donor
from app.models.donor_request import DonorRequest
from app.models.notification import Notification
from app.schemas.blood_request import BloodRequestCreate, BloodRequestOut, BloodRequestStatusUpdate

from app.services.matching import find_matching_donors, BLOOD_COMPATIBILITY, donors_on_cooldown
from app.schemas.donor import DonorOut
from app.models.blood_request import BloodRequest
from app.rate_limit import check_rate_limit


router = APIRouter(prefix="/requests", tags=["requests"])


@router.post("", response_model=BloodRequestOut, status_code=status.HTTP_201_CREATED)
def submit_blood_request(
    request_in: BloodRequestCreate,
    current_requester: Requester = Depends(get_current_requester),
    db: Session = Depends(get_db),
    ):
    check_rate_limit(f"create_req:{current_requester.id}", max_attempts=10)
    blood_request = create_blood_request(db, request_in, current_requester.id)
    return blood_request


@router.get("/me", response_model=list[BloodRequestOut])
def read_my_blood_requests(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_requester: Requester = Depends(get_current_requester),
    db: Session = Depends(get_db),
):
    return (
        get_blood_requests_by_requester(db, current_requester.id)
        [offset:offset + limit]
    )


@router.get("/{request_public_id}/available-donors")
def get_available_donors(
    request_public_id: str,
    current_requester: Requester = Depends(get_current_requester),
    db: Session = Depends(get_db),
):
    blood_request = db.query(BloodRequest).filter(
        BloodRequest.public_id == request_public_id
    ).first()

    if blood_request is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Request not found")

    if blood_request.requester_id != current_requester.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to view donors for this request",
        )

    # Get all matching donors and any previous responses for this request
    all_donors = find_matching_donors(db, blood_request)
    prior_responses = {
        dr.donor_id: dr.status
        for dr in db.query(DonorRequest).filter(
            DonorRequest.blood_request_id == blood_request.id
        ).all()
    }

    # Separate into exact match and compatible
    exact_match = []
    compatible = []

    for donor in all_donors:
        donor_dict = {
            "public_id": str(donor.public_id),
            "name": donor.name,
            "blood_group": donor.blood_group,
            "address": donor.address or "",
            "eligible_status": donor.eligible_status,
            "available_to_donate": donor.available_to_donate,
            "previous_status": prior_responses.get(donor.id),
        }
        if donor.blood_group == blood_request.blood_type:
            exact_match.append(donor_dict)
        else:
            compatible.append(donor_dict)
    
    return {
        "exact_match": exact_match,
        "compatible": compatible,
        "request_blood_type": blood_request.blood_type,
    }


class NotifyDonorsRequest(BaseModel):
    donor_public_ids: list[str]

    @field_validator("donor_public_ids")
    @classmethod
    def validate_uuids(cls, v):
        if len(v) > 50:
            raise ValueError("Maximum 50 donors per notification")
        for did in v:
            try:
                _uuid.UUID(did)
            except ValueError:
                raise ValueError(f"Invalid donor ID: {did}")
        return v


@router.post("/{request_public_id}/notify-donors")
def notify_selected_donors(
    request_public_id: str,
    payload: NotifyDonorsRequest,
    current_requester: Requester = Depends(get_current_requester),
    db: Session = Depends(get_db),
):
    check_rate_limit(f"notify_donors:{current_requester.id}", max_attempts=15)
    blood_request = db.query(BloodRequest).filter(
        BloodRequest.public_id == request_public_id
    ).first()

    if blood_request is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Request not found")

    if blood_request.requester_id != current_requester.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to notify donors for this request",
        )

    if blood_request.status != "PENDING":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only pending requests can be sent to donors",
        )

    donor_public_ids = payload.donor_public_ids
    if not donor_public_ids:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No donors selected")

    compatible_groups = BLOOD_COMPATIBILITY.get(blood_request.blood_type, [])
    on_cooldown = donors_on_cooldown(db)

    donors = (
        db.query(Donor)
        .filter(
            Donor.public_id.in_(donor_public_ids),
            Donor.blood_group.in_(compatible_groups),
            Donor.eligible_status.is_(True),
            Donor.available_to_donate.is_(True),
        )
        .all()
    )

    urgency_label = " urgently" if blood_request.urgency in ("CRITICAL", "URGENT") else ""
    notified = 0
    for donor in donors:
        if donor.id in on_cooldown:
            continue
        _, send_now = resend_donor_request(
            db, blood_request.id, current_requester.id, donor.id
        )
        if not send_now:
            continue
        notif = Notification(
            donor_id=donor.id,
            title=f"New blood request{urgency_label}",
            message=f"{blood_request.hospital} needs {blood_request.units_needed} unit(s) of {blood_request.blood_type} blood",
            type="request",
            blood_request_id=blood_request.id,
        )
        db.add(notif)
        notified += 1

    db.commit()
    return {"notified": notified}


@router.patch("/{request_public_id}/status", response_model=BloodRequestOut)
async def update_status(
    request_public_id: str,
    payload: BloodRequestStatusUpdate,
    current_requester: Requester = Depends(get_current_requester),
    db: Session = Depends(get_db),
):
    blood_request = db.query(BloodRequest).filter(
        BloodRequest.public_id == request_public_id
    ).first()

    if blood_request is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Request not found")

    if blood_request.requester_id != current_requester.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to update this request",
        )

    selected_donor = None
    donor_requests = (
        db.query(DonorRequest)
        .filter(DonorRequest.blood_request_id == blood_request.id)
        .all()
    )
    accepted_requests = [dr for dr in donor_requests if dr.status == "ACCEPTED"]

    if payload.status == "FULFILLED":
        if payload.donor_public_id:
            selected_donor = get_donor_by_public_id(db, payload.donor_public_id)
            selected_dr = next(
                (
                    dr
                    for dr in accepted_requests
                    if selected_donor and dr.donor_id == selected_donor.id
                ),
                None,
            )
            if not selected_donor or not selected_dr:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Selected donor has not accepted this blood request.",
                )
        elif accepted_requests:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Please select which donor donated the blood.",
            )

    try:
        updated = update_request_status(db, blood_request, payload.status)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    threads = get_threads_for_request(db, blood_request.id)

    if payload.status == "FULFILLED":
        # Donor found: remove all chat conversations tied to this request.
        deleted_ids = [str(thread.public_id) for thread in threads]
        participants = {(thread.donor_id, thread.requester_id) for thread in threads}
        for thread in threads:
            db.delete(thread)

        completed_at = datetime.now(timezone.utc)
        for dr in donor_requests:
            if selected_donor and dr.donor_id == selected_donor.id:
                # Only the donor who actually gave blood gets a completed donation in history.
                dr.status = "COMPLETED"
                dr.completed_at = completed_at
                selected_donor.last_donation_date = completed_at
                record_donation(
                    db,
                    selected_donor.id,
                    blood_request,
                    blood_request.requester.name if blood_request.requester else "",
                    completed_at,
                )
                db.add(
                    Notification(
                        donor_id=dr.donor_id,
                        title="Donation recorded",
                        message=(
                            f"Your donation for the blood request at "
                            f"{blood_request.hospital} has been recorded in your donation history."
                        ),
                        type="donation",
                        blood_request_id=blood_request.id,
                    )
                )
            elif dr.status == "PENDING":
                db.delete(dr)
                db.add(
                    Notification(
                        donor_id=dr.donor_id,
                        title="Blood request fulfilled",
                        message=(
                            f"The blood request at {blood_request.hospital} has been fulfilled."
                        ),
                        type="request",
                        blood_request_id=blood_request.id,
                    )
                )
            elif dr.status != "REJECTED":
                dr.status = "REJECTED"
                db.add(
                    Notification(
                        donor_id=dr.donor_id,
                        title="Blood request fulfilled",
                        message=(
                            f"The blood request at {blood_request.hospital} was fulfilled "
                            f"by another donor. Chat has been closed."
                        ),
                        type="request",
                        blood_request_id=blood_request.id,
                    )
                )
        db.commit()

        frame = {"type": "threads_deleted", "thread_public_ids": deleted_ids}
        for donor_id, requester_id in participants:
            await user_manager.send_to_user(f"donor:{donor_id}", frame)
            await user_manager.send_to_user(f"requester:{requester_id}", frame)

    elif payload.status == "CLOSED":
        for thread in threads:
            create_message(db, thread.id, "system", "This blood request has been closed.")

        pending_donors = (
            db.query(DonorRequest)
            .filter(
                DonorRequest.blood_request_id == blood_request.id,
                DonorRequest.status == "PENDING",
            )
            .all()
        )
        for dr in pending_donors:
            donor_id = dr.donor_id
            db.delete(dr)
            db.add(
                Notification(
                    donor_id=donor_id,
                    title="Blood request withdrawn",
                    message=f"The blood request at {blood_request.hospital} has been withdrawn.",
                    type="request",
                    blood_request_id=blood_request.id,
                )
            )
        db.commit()

    return updated
