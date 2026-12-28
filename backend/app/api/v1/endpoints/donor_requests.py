from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.dependencies import get_current_donor, get_current_donor_or_requester, get_current_requester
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
from app.models.chat import ChatThread
from app.models.donor import Donor
from app.models.donor_request import DonorRequest
from app.models.requester import Requester
from app.models.notification import Notification
from app.rate_limit import check_rate_limit
from app.services.matching import DONOR_CAN_SUPPLY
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
        donor_name=dr.donor.name if dr.donor else "",
        donor_blood_group=dr.donor.blood_group if dr.donor else "",
        created_at=dr.created_at,
    )


@router.post("", response_model=DonorRequestOut, status_code=status.HTTP_201_CREATED)
def send_request(
    blood_request_public_id: str,
    donor_public_id: str | None = None,
    auth=Depends(get_current_donor_or_requester),
    db: Session = Depends(get_db),
):
    role, user = auth
    check_rate_limit(f"send_dr:{role}:{user.id}", max_attempts=20)
    blood_request = get_blood_request_by_public_id(db, blood_request_public_id)
    if not blood_request:
        raise HTTPException(status_code=404, detail="Blood request not found")

    if role == "requester":
        if blood_request.requester_id != user.id:
            raise HTTPException(status_code=403, detail="Not your blood request")
        if not donor_public_id:
            raise HTTPException(status_code=400, detail="donor_public_id is required")

        donor = get_donor_by_public_id(db, donor_public_id)
        if not donor:
            raise HTTPException(status_code=404, detail="Donor not found")

        donor_request = create_donor_request(db, blood_request.id, user.id, donor.id)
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

    if role == "donor":
        donor_request = create_donor_request(db, blood_request.id, blood_request.requester_id, user.id)
        notif = Notification(
            requester_id=blood_request.requester_id,
            title="Donor offered to donate",
            message=f"{user.name} ({user.blood_group}) offered to donate for your request at {blood_request.hospital}",
            type="request",
            blood_request_id=blood_request.id,
        )
        db.add(notif)
        db.commit()
        return _to_out(donor_request)

    raise HTTPException(status_code=403, detail="Invalid role")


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


@router.delete("/{donor_request_public_id}")
async def withdraw_request(
    donor_request_public_id: str,
    current_requester: Requester = Depends(get_current_requester),
    db: Session = Depends(get_db),
):
    donor_request = get_donor_request_by_public_id(db, donor_request_public_id)
    if not donor_request:
        raise HTTPException(status_code=404, detail="Request not found")
    if donor_request.requester_id != current_requester.id:
        raise HTTPException(status_code=403, detail="Not your request")
    if donor_request.status == "COMPLETED":
        raise HTTPException(
            status_code=400,
            detail="Completed donations cannot be withdrawn",
        )

    hospital = donor_request.blood_request.hospital if donor_request.blood_request else "the hospital"
    donor_id = donor_request.donor_id
    requester_id = donor_request.requester_id
    blood_request_id = donor_request.blood_request_id

    threads = (
        db.query(ChatThread)
        .filter(
            ChatThread.donor_id == donor_id,
            ChatThread.requester_id == requester_id,
            ChatThread.blood_request_id == blood_request_id,
        )
        .all()
    )
    deleted_thread_ids = [str(t.public_id) for t in threads]
    for thread in threads:
        db.delete(thread)

    db.delete(donor_request)
    db.add(
        Notification(
            donor_id=donor_id,
            title="Request withdrawn",
            message=f"The blood request at {hospital} has been withdrawn by the requester.",
            type="request",
            blood_request_id=blood_request_id,
        )
    )
    db.commit()

    if deleted_thread_ids:
        from app.api.v1.endpoints.chat import user_manager
        frame = {"type": "threads_deleted", "thread_public_ids": deleted_thread_ids}
        await user_manager.send_to_user(f"donor:{donor_id}", frame)
        await user_manager.send_to_user(f"requester:{requester_id}", frame)

    return {"message": "Request withdrawn successfully"}
