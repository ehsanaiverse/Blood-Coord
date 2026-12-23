# Explicit dependent-row cleanup before deleting a user account.
# Most foreign keys in this schema do not have ON DELETE CASCADE, so rows
# referencing donors/requesters must be removed in dependency order.

from sqlalchemy.orm import Session

from app.models.blood_request import BloodRequest
from app.models.chat import ChatThread, Message
from app.models.donation_record import DonationRecord
from app.models.donor import Donor
from app.models.donor_request import DonorRequest
from app.models.notification import Notification
from app.models.requester import Requester
from app.models.verification_code import VerificationCode

DELETE_ACCOUNT_PURPOSE = "delete_account"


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
