from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.dependencies import get_current_donor, get_current_requester
from app.crud.donor_request import (
    create_donor_request,
    get_donor_request_by_donor_and_blood_request,
    get_incoming_requests_for_donor,
    get_accepted_requests_for_donor,
    get_connections_for_requester,
    get_donor_request_by_public_id,
    update_donor_request_status,
)
from app.crud.blood_request import get_blood_request_by_public_id
from app.crud.donor import get_donor_by_public_id
from app.crud.chat import get_or_create_thread
from app.services.matching import DONOR_CAN_SUPPLY
from app.models.donor import Donor
from app.models.donor_request import DonorRequest
from app.models.blood_request import BloodRequest
from app.models.requester import Requester
from app.models.notification import Notification
from app.schemas.donor_request import DonorRequestOut

router = APIRouter(prefix="/donor-requests", tags=["donor-requests"])


def _to_out(dr) -> DonorRequestOut:
    return DonorRequestOut(
        id=dr.id,
        public_id=str(dr.public_id),
        blood_request_public_id=str(dr.blood_request.public_id) if dr.blood_request else "",
        requester_public_id=str(dr.requester.public_id) if dr.requester else "",
        donor_public_id=str(dr.donor.public_id) if dr.donor else "",
        blood_type=dr.blood_request.blood_type if dr.blood_request else "",
        hospital=dr.blood_request.hospital if dr.blood_request else "",
        address=dr.blood_request.address if dr.blood_request else "",
        units_needed=dr.blood_request.units_needed if dr.blood_request else 1,
        urgency=dr.blood_request.urgency if dr.blood_request else "NORMAL",
        status=dr.status,
        requester_name=dr.requester.name if dr.requester else "",
        created_at=dr.created_at,
    )


@router.post("", response_model=DonorRequestOut, status_code=status.HTTP_201_CREATED)
def send_request(
    blood_request_public_id: str,
    donor_public_id: str,
    current_requester: Requester = Depends(get_current_requester),
    db: Session = Depends(get_db),
):
    blood_request = get_blood_request_by_public_id(db, blood_request_public_id)
    if not blood_request:
        raise HTTPException(status_code=404, detail="Blood request not found")
    if blood_request.requester_id != current_requester.id:
        raise HTTPException(status_code=403, detail="Not your blood request")

    donor = get_donor_by_public_id(db, donor_public_id)
    if not donor:
        raise HTTPException(status_code=404, detail="Donor not found")

    donor_request = create_donor_request(db, blood_request.id, current_requester.id, donor.id)

    notif = Notification(
        donor_id=donor.id,
        title="New blood request",
        message=f"{blood_request.hospital} needs {blood_request.units_needed} unit(s) of {blood_request.blood_type} blood",
        type="request",
        blood_request_id=blood_request.id,
    )
    db.add(notif)
    db.commit()

    return _to_out(donor_request)


@router.post("/offer", response_model=DonorRequestOut, status_code=status.HTTP_201_CREATED)
def offer_to_donate(
    blood_request_public_id: str,
    current_donor: Donor = Depends(get_current_donor),
    db: Session = Depends(get_db),
):
    """A donor volunteers for a matching blood request.

    The donor has already agreed, so the connection is created as ACCEPTED
    (same state as a requester invite the donor accepted): it appears in both
    users' lists, opens a chat thread and notifies the requester.
    """
    blood_request = get_blood_request_by_public_id(db, blood_request_public_id)
    if not blood_request:
        raise HTTPException(status_code=404, detail="Blood request not found")
    if blood_request.status != "PENDING":
        raise HTTPException(status_code=400, detail="This blood request is no longer open")
    if blood_request.blood_type not in DONOR_CAN_SUPPLY.get(current_donor.blood_group, []):
        raise HTTPException(status_code=403, detail="Your blood group cannot supply this request")

    donor_request = get_donor_request_by_donor_and_blood_request(db, current_donor.id, blood_request.id)
    if donor_request and donor_request.status in ("ACCEPTED", "COMPLETED"):
        return _to_out(donor_request)
    if donor_request is None:
        donor_request = create_donor_request(db, blood_request.id, blood_request.requester_id, current_donor.id)
    donor_request.status = "ACCEPTED"
    db.commit()
    db.refresh(donor_request)

    get_or_create_thread(
        db,
        donor_id=current_donor.id,
        requester_id=blood_request.requester_id,
        blood_request_id=blood_request.id,
    )
    db.add(
        Notification(
            requester_id=blood_request.requester_id,
            title="A donor offered to help",
            message=f"A donor is willing to donate for your blood request at {blood_request.hospital}",
            type="donation",
            blood_request_id=blood_request.id,
        )
    )
    db.commit()
    return _to_out(donor_request)


@router.get("/incoming", response_model=list[DonorRequestOut])
def list_incoming_requests(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_donor: Donor = Depends(get_current_donor),
    db: Session = Depends(get_db),
):
    requests = get_incoming_requests_for_donor(db, current_donor.id)
    return [_to_out(r) for r in requests[offset:offset + limit]]


@router.get("/accepted", response_model=list[DonorRequestOut])
def list_accepted_requests(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_donor: Donor = Depends(get_current_donor),
    db: Session = Depends(get_db),
):
    requests = get_accepted_requests_for_donor(db, current_donor.id)
    return [_to_out(r) for r in requests[offset:offset + limit]]


@router.get("/connections", response_model=list[DonorRequestOut])
def list_connections(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_requester: Requester = Depends(get_current_requester),
    db: Session = Depends(get_db),
):
    connections = get_connections_for_requester(db, current_requester.id)
    return [_to_out(c) for c in connections[offset:offset + limit]]


@router.patch("/{donor_request_public_id}/accept", response_model=DonorRequestOut)
def accept_request(
    donor_request_public_id: str,
    current_donor: Donor = Depends(get_current_donor),
    db: Session = Depends(get_db),
):
    donor_request = get_donor_request_by_public_id(db, donor_request_public_id)
    if not donor_request:
        raise HTTPException(status_code=404, detail="Request not found")
    if donor_request.donor_id != current_donor.id:
        raise HTTPException(status_code=403, detail="Not your request")

    # Atomic status check + update to prevent TOCTOU race
    updated_rows = (
        db.query(DonorRequest)
        .filter(
            DonorRequest.id == donor_request.id,
            DonorRequest.status == "PENDING",
        )
        .update({"status": "ACCEPTED"})
    )
    db.commit()
    if updated_rows == 0:
        raise HTTPException(status_code=400, detail="Request already processed")
    db.refresh(donor_request)

    get_or_create_thread(
        db,
        donor_id=current_donor.id,
        requester_id=donor_request.requester_id,
        blood_request_id=donor_request.blood_request_id,
    )

    notif = Notification(
        requester_id=donor_request.requester_id,
        title="Request accepted",
        message=f"A donor has accepted your blood request at {donor_request.blood_request.hospital}",
        type="donation",
        blood_request_id=donor_request.blood_request_id,
    )
    db.add(notif)
    db.commit()

    return _to_out(donor_request)


@router.patch("/{donor_request_public_id}/reject", response_model=DonorRequestOut)
def reject_request(
    donor_request_public_id: str,
    current_donor: Donor = Depends(get_current_donor),
    db: Session = Depends(get_db),
):
    donor_request = get_donor_request_by_public_id(db, donor_request_public_id)
    if not donor_request:
        raise HTTPException(status_code=404, detail="Request not found")
    if donor_request.donor_id != current_donor.id:
        raise HTTPException(status_code=403, detail="Not your request")

    # Atomic status check + update to prevent TOCTOU race
    updated_rows = (
        db.query(DonorRequest)
        .filter(
            DonorRequest.id == donor_request.id,
            DonorRequest.status == "PENDING",
        )
        .update({"status": "REJECTED"})
    )
    db.commit()
    if updated_rows == 0:
        raise HTTPException(status_code=400, detail="Request already processed")
    db.refresh(donor_request)

    notif = Notification(
        requester_id=donor_request.requester_id,
        title="Request declined",
        message=f"A donor has declined your blood request at {donor_request.blood_request.hospital}",
        type="request",
        blood_request_id=donor_request.blood_request_id,
    )
    db.add(notif)
    db.commit()

    return _to_out(donor_request)


@router.patch("/{donor_request_public_id}/complete", status_code=200)
async def complete_donation(
    donor_request_public_id: str,
    db: Session = Depends(get_db),
    current_donor: Donor = Depends(get_current_donor),
):
    """Mark a donation as completed and update last_donation_date."""
    dr = db.query(DonorRequest).filter(DonorRequest.public_id == donor_request_public_id).first()
    if not dr:
        raise HTTPException(404, "Donor request not found")
    if dr.donor_id != current_donor.id:
        raise HTTPException(403, "Not authorized")
    if dr.status != "ACCEPTED":
        raise HTTPException(400, "Can only complete accepted requests")

    # Check blood request is still PENDING before completing
    br = db.query(BloodRequest).filter(BloodRequest.id == dr.blood_request_id).with_for_update().first()
    if not br:
        raise HTTPException(404, "Blood request not found")
    if br.status != "PENDING":
        raise HTTPException(400, "Blood request is already {} and cannot accept new donations".format(br.status.lower()))

    dr.status = "COMPLETED"
    dr.completed_at = datetime.now(timezone.utc)
    current_donor.last_donation_date = datetime.now(timezone.utc)

    # Atomic decrement using SQL to prevent race conditions
    result = (
        db.execute(
            update(BloodRequest)
            .where(BloodRequest.id == br.id, BloodRequest.units_needed > 0)
            .values(units_needed=BloodRequest.units_needed - 1)
        )
    )
    db.flush()

    # Check if units_needed reached zero
    if br.units_needed <= 0:
        br.status = "FULFILLED"

    db.commit()

    return {"detail": "Donation completed"}
