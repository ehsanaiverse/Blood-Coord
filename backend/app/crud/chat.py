import uuid

from sqlalchemy import text
from sqlalchemy.orm import Session, joinedload

from app.models.chat import ChatThread, Message


def get_or_create_thread(db: Session, donor_id: int, requester_id: int, blood_request_id: int) -> ChatThread:
    # Try to find existing thread first
    thread = (
        db.query(ChatThread)
        .filter(
            ChatThread.donor_id == donor_id,
            ChatThread.requester_id == requester_id,
            ChatThread.blood_request_id == blood_request_id,
        )
        .first()
    )
    if thread:
        return thread

    # Use raw SQL INSERT with ON CONFLICT to handle race condition
    new_public_id = str(uuid.uuid4())
    try:
        db.execute(
            text(
                "INSERT INTO chat_threads (public_id, donor_id, requester_id, blood_request_id, created_at) "
                "VALUES (:public_id, :donor_id, :requester_id, :blood_request_id, now()) "
                "ON CONFLICT DO NOTHING"
            ),
            {
                "public_id": new_public_id,
                "donor_id": donor_id,
                "requester_id": requester_id,
                "blood_request_id": blood_request_id,
            },
        )
        db.commit()
    except Exception:
        db.rollback()

    # Now fetch the thread (either we just created it or another worker did)
    thread = (
        db.query(ChatThread)
        .filter(
            ChatThread.donor_id == donor_id,
            ChatThread.requester_id == requester_id,
            ChatThread.blood_request_id == blood_request_id,
        )
        .first()
    )
    if thread:
        if thread.public_id is None:
            thread.public_id = uuid.uuid4() if db.bind and db.bind.dialect.name == "postgresql" else str(uuid.uuid4())
            db.commit()
            db.refresh(thread)
        return thread

    # Fallback: create normally (should rarely happen)
    thread = ChatThread(donor_id=donor_id, requester_id=requester_id, blood_request_id=blood_request_id)
    db.add(thread)
    db.commit()
    db.refresh(thread)
    return thread


def get_thread_by_public_id(db: Session, public_id: str | uuid.UUID) -> ChatThread | None:
    str_val = str(public_id)
    try:
        thread = db.query(ChatThread).filter(ChatThread.public_id == str_val).first()
        if thread is not None:
            return thread
    except Exception as e:
        import logging
        logging.warning(f"Chat thread lookup error: {e}")

    try:
        uuid_val = uuid.UUID(str_val) if not isinstance(public_id, uuid.UUID) else public_id
        return db.query(ChatThread).filter(ChatThread.public_id == uuid_val).first()
    except Exception as e:
        import logging
        logging.warning(f"Chat thread UUID lookup error: {e}")
        return None


def create_message(db: Session, thread_id: int, sender_role: str, content: str, sender_id: int | None = None) -> Message:
    message = Message(thread_id=thread_id, sender_role=sender_role, content=content, sender_id=sender_id)
    db.add(message)
    db.commit()
    db.refresh(message)
    return message


def get_messages_for_thread(db: Session, thread_id: int) -> list[Message]:
    return db.query(Message).filter(Message.thread_id == thread_id).order_by(Message.created_at).all()


def get_threads_for_request(db: Session, blood_request_id: int):
    return db.query(ChatThread).filter(ChatThread.blood_request_id == blood_request_id).all()


def get_threads_for_donor(db: Session, donor_id: int, limit: int = 50, offset: int = 0) -> list[ChatThread]:
    return (
        db.query(ChatThread)
        .filter(ChatThread.donor_id == donor_id)
        .options(joinedload(ChatThread.messages))
        .order_by(ChatThread.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


def get_threads_for_requester(db: Session, requester_id: int, limit: int = 50, offset: int = 0) -> list[ChatThread]:
    return (
        db.query(ChatThread)
        .filter(ChatThread.requester_id == requester_id)
        .options(joinedload(ChatThread.messages))
        .order_by(ChatThread.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


def backfill_thread_public_ids(db: Session) -> int:
    """Give a public_id to threads created by the old raw INSERT (it left it NULL)."""
    threads = db.query(ChatThread).filter(ChatThread.public_id.is_(None)).all()
    for thread in threads:
        thread.public_id = uuid.uuid4() if _uses_uuid_type() else str(uuid.uuid4())
    if threads:
        db.commit()
    return len(threads)


def _uses_uuid_type() -> bool:
    return ChatThread.__table__.c.public_id.type.__class__.__name__.upper() == "UUID"
