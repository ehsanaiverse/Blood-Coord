# Explicit dependent-row cleanup before deleting a user account.
# Most foreign keys in this schema do not have ON DELETE CASCADE, so rows
# referencing donors/requesters must be removed in dependency order.

import hmac
from datetime import timezone

from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.core.utils import utcnow_naive
from app.crud.donor import get_donor_by_email
from app.crud.requester import get_requester_by_email
from app.models.blood_request import BloodRequest
from app.models.chat import ChatThread, Message
from app.models.donation_record import DonationRecord
from app.models.donor import Donor
from app.models.donor_request import DonorRequest
from app.models.notification import Notification
from app.models.requester import Requester
from app.models.verification_code import VerificationCode

DELETE_ACCOUNT_PURPOSE = "delete_account"


def ensure_password_unique_across_roles(
    db: Session, email: str, password: str, role: str
) -> None:
    """Reject credentials that already exist under the other role for the same email.

    The error deliberately reveals nothing about whether an account exists.
    """
    other = (
        get_requester_by_email(db, email)
        if role == "donor"
        else get_donor_by_email(db, email)
    )
    if other and verify_password(password, other.hashed_password):
        raise ValueError("Please choose a different password.")


def get_account_by_role(db: Session, email: str, role: str):
    """Return the donor or requester row for this email, without exposing the role."""
    return get_donor_by_email(db, email) if role == "donor" else get_requester_by_email(db, email)


def find_account_role(db: Session, email: str, preferred_role: str) -> str | None:
    """Locate an account in either role table, preferring the caller's role."""
    other_role = "requester" if preferred_role == "donor" else "donor"
    if get_account_by_role(db, email, preferred_role) is not None:
        return preferred_role
    if get_account_by_role(db, email, other_role) is not None:
        return other_role
    return None


def find_valid_code_role(
    db: Session, email: str, code: str, purpose: str, consume: bool = True
) -> str | None:
    """Return the role owning the newest valid code for this email/purpose, or None."""
    entries = (
        db.query(VerificationCode)
        .filter(
            VerificationCode.email == email,
            VerificationCode.purpose == purpose,
            VerificationCode.used == False,
        )
        .order_by(VerificationCode.created_at.desc())
        .all()
    )
    for entry in entries:
        expires_at = entry.expires_at
        if expires_at.tzinfo is not None:
            expires_at = expires_at.astimezone(timezone.utc).replace(tzinfo=None)
        if utcnow_naive() > expires_at:
            db.delete(entry)
            db.commit()
            continue
        if hmac.compare_digest(entry.code, code):
            if consume:
                entry.used = True
                db.commit()
            return entry.role
    return None


def reset_password_for_email(db: Session, email: str, code: str, new_password: str) -> None:
    """Reset the password for whichever role owns a valid reset code."""
    role = find_valid_code_role(db, email, code, "reset", consume=False)
    if role is None:
        raise ValueError("Invalid or expired code.")
    ensure_password_unique_across_roles(db, email, new_password, role)
    if find_valid_code_role(db, email, code, "reset", consume=True) is None:
        raise ValueError("Invalid or expired code.")
    account = get_account_by_role(db, email, role)
    if account is None:
        raise ValueError("Invalid or expired code.")
    account.hashed_password = hash_password(new_password)
    db.commit()


def _delete_threads_and_messages(db: Session, thread_ids: list[int]) -> None:
    if not thread_ids:
        return
    db.query(Message).filter(Message.thread_id.in_(thread_ids)).delete(
        synchronize_session=False
    )
    db.query(ChatThread).filter(ChatThread.id.in_(thread_ids)).delete(
        synchronize_session=False
    )


def delete_donor_account(db: Session, donor: Donor) -> None:
    donor_id = donor.id
    email = donor.email

    thread_ids = [
        row[0]
        for row in db.query(ChatThread.id)
        .filter(ChatThread.donor_id == donor_id)
        .all()
    ]
    _delete_threads_and_messages(db, thread_ids)

    db.query(DonorRequest).filter(DonorRequest.donor_id == donor_id).delete(
        synchronize_session=False
    )
    db.query(DonationRecord).filter(DonationRecord.donor_id == donor_id).delete(
        synchronize_session=False
    )
    db.query(Notification).filter(Notification.donor_id == donor_id).delete(
        synchronize_session=False
    )
    db.query(VerificationCode).filter(
        VerificationCode.email == email,
        VerificationCode.role == "donor",
    ).delete(synchronize_session=False)

    db.delete(donor)
    db.commit()


def delete_requester_account(db: Session, requester: Requester) -> None:
    requester_id = requester.id
    email = requester.email

    blood_request_ids = [
        row[0]
        for row in db.query(BloodRequest.id)
        .filter(BloodRequest.requester_id == requester_id)
        .all()
    ]

    thread_ids = {
        row[0]
        for row in db.query(ChatThread.id)
        .filter(ChatThread.requester_id == requester_id)
        .all()
    }
    if blood_request_ids:
        thread_ids.update(
            row[0]
            for row in db.query(ChatThread.id)
            .filter(ChatThread.blood_request_id.in_(blood_request_ids))
            .all()
        )
    _delete_threads_and_messages(db, list(thread_ids))

    if blood_request_ids:
        db.query(DonorRequest).filter(
            DonorRequest.blood_request_id.in_(blood_request_ids)
        ).delete(synchronize_session=False)
        db.query(Notification).filter(
            Notification.blood_request_id.in_(blood_request_ids)
        ).delete(synchronize_session=False)
        db.query(BloodRequest).filter(
            BloodRequest.id.in_(blood_request_ids)
        ).delete(synchronize_session=False)

    db.query(DonorRequest).filter(DonorRequest.requester_id == requester_id).delete(
        synchronize_session=False
    )
    db.query(Notification).filter(Notification.requester_id == requester_id).delete(
        synchronize_session=False
    )
    db.query(VerificationCode).filter(
        VerificationCode.email == email,
        VerificationCode.role == "requester",
    ).delete(synchronize_session=False)

    db.delete(requester)
    db.commit()
