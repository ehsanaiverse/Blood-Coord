# WebSocket + REST chat endpoints

import logging
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect, status
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decode_access_token
from app.crud.blood_request import get_blood_request_by_public_id
from app.crud.chat import (
    create_message,
    get_messages_for_thread,
    get_or_create_thread,
    get_thread_by_public_id,
    get_threads_for_donor,
    get_threads_for_requester,
)
from app.crud.donor import get_donor_by_public_id
from app.crud.donor_request import get_donor_request_by_donor_and_blood_request
from app.crud.requester import get_requester_by_public_id
from app.dependencies import get_current_donor_or_requester
from app.models.blood_request import BloodRequest
from app.models.donor import Donor
from app.models.requester import Requester
from app.models.chat import Message, ChatThread
from app.models.notification import Notification
from app.rate_limit import check_rate_limit
from app.schemas.chat import ChatThreadCreate, ChatThreadOut, MessageCreate, MessageOut

router = APIRouter(prefix="/chat", tags=["chat"])
logger = logging.getLogger(__name__)


class ThreadConnectionManager:
    def __init__(self) -> None:
        self._rooms: dict[str, set[WebSocket]] = {}

    async def connect(self, thread_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self._rooms.setdefault(thread_id, set()).add(websocket)

    def disconnect(self, thread_id: str, websocket: WebSocket) -> None:
        room = self._rooms.get(thread_id)
        if not room:
            return
        room.discard(websocket)
        if not room:
            self._rooms.pop(thread_id, None)

    async def broadcast(self, thread_id: str, payload: dict) -> None:
        room = self._rooms.get(thread_id)
        if not room:
            return
        dead: list[WebSocket] = []
        for connection in list(room):
            try:
                await connection.send_json(payload)
            except Exception:
                dead.append(connection)
        for connection in dead:
            self.disconnect(thread_id, connection)


class UserConnectionManager:
    def __init__(self) -> None:
        self._users: dict[str, set[WebSocket]] = {}

    async def connect(self, user_key: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self._users.setdefault(user_key, set()).add(websocket)

    def disconnect(self, user_key: str, websocket: WebSocket) -> None:
        sockets = self._users.get(user_key)
        if not sockets:
            return
        sockets.discard(websocket)
        if not sockets:
            self._users.pop(user_key, None)

    async def send_to_user(self, user_key: str, payload: dict) -> None:
        sockets = self._users.get(user_key)
        if not sockets:
            return
        dead: list[WebSocket] = []
        for connection in list(sockets):
            try:
                await connection.send_json(payload)
            except Exception:
                dead.append(connection)
        for connection in dead:
            self.disconnect(user_key, connection)


manager = ThreadConnectionManager()
user_manager = UserConnectionManager()


async def _broadcast_thread_message(thread: ChatThread, message: Message) -> None:
    frame = {
        "type": "message",
        "thread_public_id": str(thread.public_id),
        "message": {
            "sender_role": message.sender_role,
            "content": message.content,
            "created_at": message.created_at.isoformat(),
        },
    }
    await manager.broadcast(str(thread.public_id), frame)
    await user_manager.send_to_user(f"donor:{thread.donor_id}", frame)
    await user_manager.send_to_user(f"requester:{thread.requester_id}", frame)


def _authenticate_websocket(websocket: WebSocket, db: Session):
    # Role cookies coexist; the client says which role this socket is for.
    role_hint = websocket.query_params.get("role")
    token = None
    if role_hint in ("donor", "requester"):
        token = websocket.cookies.get(f"{role_hint}_access_token")
    token = (token
             or websocket.cookies.get("donor_access_token")
             or websocket.cookies.get("requester_access_token")
             or websocket.cookies.get("access_token")
             or websocket.query_params.get("token"))
    if not token:
        return None
    payload = decode_access_token(token)
    if not payload:
        return None
    role = payload.get("role")
    sub = payload.get("sub")
    if role == "donor":
        donor = get_donor_by_public_id(db, sub)
        if donor and donor.email_verified:
            return "donor", donor
    elif role == "requester":
        requester = get_requester_by_public_id(db, sub)
        if requester and requester.email_verified:
            return "requester", requester
    return None


def _check_participant(thread, role, user):
    if role == "donor" and thread.donor_id == user.id:
        return
    if role == "requester" and thread.requester_id == user.id:
        return
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not a participant in this thread")


def _create_message_notification(db: Session, thread: ChatThread, sender_role: str, content: str):
    """Create a notification for the recipient when a message is sent."""
    if sender_role == "donor":
        # Notify requester
        requester = db.query(Requester).filter(Requester.id == thread.requester_id).first()
        donor = db.query(Donor).filter(Donor.id == thread.donor_id).first()
        notif = Notification(
            requester_id=thread.requester_id,
            title=f"New message from {donor.name if donor else 'Donor'}",
            message=content[:100],
            type="chat_message",
            blood_request_id=thread.blood_request_id,
        )
    else:
        # Notify donor
        donor = db.query(Donor).filter(Donor.id == thread.donor_id).first()
        requester = db.query(Requester).filter(Requester.id == thread.requester_id).first()
        notif = Notification(
            donor_id=thread.donor_id,
            title=f"New message from {requester.name if requester else 'Requester'}",
            message=content[:100],
            type="chat_message",
            blood_request_id=thread.blood_request_id,
        )
    db.add(notif)
    # Don't commit here - let the caller handle the transaction


@router.post("/threads", response_model=ChatThreadOut, status_code=status.HTTP_201_CREATED)
def create_thread(
    payload: ChatThreadCreate,
    auth=Depends(get_current_donor_or_requester),
    db: Session = Depends(get_db),
):
    role, user = auth

    blood_request = get_blood_request_by_public_id(db, payload.request_public_id)
    if blood_request is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Blood request not found")

    if blood_request.status in ("FULFILLED", "CLOSED"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This blood request is no longer active",
        )

    if role == "requester":
        if blood_request.requester_id != user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your blood request")

        if not payload.donor_public_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="donor_public_id required")

        donor = get_donor_by_public_id(db, payload.donor_public_id)
        if donor is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Donor not found")

        dr = get_donor_request_by_donor_and_blood_request(db, donor.id, blood_request.id)
        if not dr or dr.status != "ACCEPTED":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Chat not available until donor accepts your request",
            )

        thread = get_or_create_thread(db, donor.id, user.id, blood_request.id)

    elif role == "donor":
        dr = get_donor_request_by_donor_and_blood_request(db, user.id, blood_request.id)
        if not dr or dr.status != "ACCEPTED":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Chat not available until you accept this request",
            )

        thread = get_or_create_thread(db, user.id, blood_request.requester_id, blood_request.id)

    else:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid role")

    return thread


@router.get("/unread-count")
def get_unread_message_count(
    auth=Depends(get_current_donor_or_requester),
    db: Session = Depends(get_db),
):
    role, user = auth
    if role == "donor":
        count = (
            db.query(Message)
            .join(ChatThread, Message.thread_id == ChatThread.id)
            .filter(
                ChatThread.donor_id == user.id,
                Message.sender_role == "requester",
                Message.is_read.is_(False),
            )
            .count()
        )
        return {"count": count}

    if role == "requester":
        count = (
            db.query(Message)
            .join(ChatThread, Message.thread_id == ChatThread.id)
            .filter(
                ChatThread.requester_id == user.id,
                Message.sender_role == "donor",
                Message.is_read.is_(False),
            )
            .count()
        )
        return {"count": count}

    return {"count": 0}


def _ensure_thread_public_id(db: Session, thread: ChatThread) -> str:
    if thread.public_id is None:
        thread.public_id = (
            uuid.uuid4()
            if db.bind and db.bind.dialect.name == "postgresql"
            else str(uuid.uuid4())
        )
        db.commit()
        db.refresh(thread)
    return str(thread.public_id)


@router.get("/threads")
def list_threads(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    auth=Depends(get_current_donor_or_requester),
    db: Session = Depends(get_db),
):
    role, user = auth

    if role == "donor":
        threads = get_threads_for_donor(db, user.id, limit=limit, offset=offset)
        result = []
        for thread in threads:
            thread_pid = _ensure_thread_public_id(db, thread)
            requester = db.query(Requester).filter(Requester.id == thread.requester_id).first()
            messages = sorted(thread.messages, key=lambda m: m.created_at, reverse=True)
            last_msg = messages[0] if messages else None
            unread_count = sum(
                1 for m in messages
                if m.sender_role == "requester" and not m.is_read
            )
            result.append({
                "public_id": thread_pid,
                "participant_name": requester.name if requester else "Unknown",
                "donor_blood_group": "",
                "last_message": last_msg.content if last_msg else "",
                "last_message_time": last_msg.created_at.isoformat() if last_msg else "",
                "unread_count": unread_count,
            })
        return result

    elif role == "requester":
        threads = get_threads_for_requester(db, user.id, limit=limit, offset=offset)
        result = []
        for thread in threads:
            thread_pid = _ensure_thread_public_id(db, thread)
            donor = db.query(Donor).filter(Donor.id == thread.donor_id).first()
            messages = sorted(thread.messages, key=lambda m: m.created_at, reverse=True)
            last_msg = messages[0] if messages else None
            unread_count = sum(
                1 for m in messages
                if m.sender_role == "donor" and not m.is_read
            )
            result.append({
                "public_id": thread_pid,
                "participant_name": donor.name if donor else "Unknown",
                "donor_blood_group": donor.blood_group if donor else "",
                "last_message": last_msg.content if last_msg else "",
                "last_message_time": last_msg.created_at.isoformat() if last_msg else "",
                "unread_count": unread_count,
            })
        return result

    return []


@router.post("/threads/{thread_public_id}/messages", response_model=MessageOut, status_code=status.HTTP_201_CREATED)
async def send_message(
    thread_public_id: str,
    payload: MessageCreate,
    auth=Depends(get_current_donor_or_requester),
    db: Session = Depends(get_db),
):
    role, user = auth
    check_rate_limit(f"chat_msg:{role}:{user.id}", max_attempts=60)
    thread = get_thread_by_public_id(db, thread_public_id)
    if thread is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Thread not found")

    _check_participant(thread, role, user)

    blood_request = db.query(BloodRequest).filter(BloodRequest.id == thread.blood_request_id).first()
    if blood_request and blood_request.status in ("FULFILLED", "CLOSED"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This blood request has been {} and is no longer accepting messages.".format(
                blood_request.status.lower()
            ),
        )

    message = create_message(db, thread.id, role, payload.content, sender_id=user.id)

    # Create notification for the recipient (non-blocking)
    try:
        _create_message_notification(db, thread, role, payload.content)
        db.commit()
    except Exception as e:
        db.rollback()
        logger.warning(f"Notification error: {e}")

    await _broadcast_thread_message(thread, message)

    return message


@router.get("/threads/{thread_public_id}/messages", response_model=list[MessageOut])
def read_messages(
    thread_public_id: str,
    auth=Depends(get_current_donor_or_requester),
    db: Session = Depends(get_db),
):
    role, user = auth
    check_rate_limit(f"chat_msg:{role}:{user.id}", max_attempts=60)
    thread = get_thread_by_public_id(db, thread_public_id)
    if thread is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Thread not found")

    _check_participant(thread, role, user)

    # Mark messages from the other party as read
    if role == "donor":
        db.query(Message).filter(
            Message.thread_id == thread.id,
            Message.sender_role == "requester",
            Message.is_read.is_(False),
        ).update({"is_read": True})
    else:
        db.query(Message).filter(
            Message.thread_id == thread.id,
            Message.sender_role == "donor",
            Message.is_read.is_(False),
        ).update({"is_read": True})
    db.commit()

    return get_messages_for_thread(db, thread.id)


@router.websocket("/ws/{thread_public_id}")
async def chat_websocket(
    websocket: WebSocket,
    thread_public_id: str,
    db: Session = Depends(get_db),
):
    auth = _authenticate_websocket(websocket, db)
    if auth is None:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    role, user = auth
    check_rate_limit(f"chat_msg:{role}:{user.id}", max_attempts=60)
    thread = get_thread_by_public_id(db, thread_public_id)
    if thread is None:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    is_participant = (
        (role == "donor" and thread.donor_id == user.id)
        or (role == "requester" and thread.requester_id == user.id)
    )
    if not is_participant:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    room_id = str(thread.public_id)
    await manager.connect(room_id, websocket)

    try:
        while True:
            data = await websocket.receive_json()
            if not isinstance(data, dict):
                continue

            if data.get("type") == "ping":
                await websocket.send_json({"type": "pong"})
                continue

            raw_content = str(data.get("content", "")).strip()
            try:
                validated = MessageCreate(content=raw_content)
            except ValidationError:
                await websocket.send_json(
                    {"type": "error", "detail": "Message must be between 1 and 2000 characters."}
                )
                continue

            blood_request = (
                db.query(BloodRequest)
                .filter(BloodRequest.id == thread.blood_request_id)
                .first()
            )
            if blood_request and blood_request.status in ("FULFILLED", "CLOSED"):
                await websocket.send_json(
                    {
                        "type": "error",
                        "detail": (
                            f"This blood request has been {blood_request.status.lower()} "
                            "and is no longer accepting messages."
                        ),
                    }
                )
                continue

            message = create_message(
                db, thread.id, role, validated.content, sender_id=user.id
            )

            try:
                _create_message_notification(db, thread, role, validated.content)
                db.commit()
            except Exception as e:
                db.rollback()
                logger.warning(f"Notification error: {e}")

            await _broadcast_thread_message(thread, message)
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(room_id, websocket)


@router.websocket("/ws")
async def user_chat_websocket(
    websocket: WebSocket,
    db: Session = Depends(get_db),
):
    auth = _authenticate_websocket(websocket, db)
    if auth is None:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    role, user = auth
    user_key = f"{role}:{user.id}"
    await user_manager.connect(user_key, websocket)

    try:
        while True:
            data = await websocket.receive_json()
            if not isinstance(data, dict):
                continue

            msg_type = data.get("type")
            if msg_type == "ping":
                await websocket.send_json({"type": "pong"})
                continue

            thread_public_id = str(data.get("thread_public_id", "")).strip()
            if not thread_public_id:
                await websocket.send_json(
                    {"type": "error", "detail": "thread_public_id is required."}
                )
                continue

            thread = get_thread_by_public_id(db, thread_public_id)
            if thread is None:
                await websocket.send_json(
                    {"type": "error", "detail": "Thread not found."}
                )
                continue

            is_participant = (
                (role == "donor" and thread.donor_id == user.id)
                or (role == "requester" and thread.requester_id == user.id)
            )
            if not is_participant:
                await websocket.send_json(
                    {"type": "error", "detail": "Not a participant in this thread."}
                )
                continue

            if msg_type == "mark_read":
                other_role = "requester" if role == "donor" else "donor"
                db.query(Message).filter(
                    Message.thread_id == thread.id,
                    Message.sender_role == other_role,
                    Message.is_read.is_(False),
                ).update({"is_read": True})
                db.commit()
                continue

            raw_content = str(data.get("content", "")).strip()
            try:
                validated = MessageCreate(content=raw_content)
            except ValidationError:
                await websocket.send_json(
                    {
                        "type": "error",
                        "thread_public_id": thread_public_id,
                        "detail": "Message must be between 1 and 2000 characters.",
                    }
                )
                continue

            blood_request = (
                db.query(BloodRequest)
                .filter(BloodRequest.id == thread.blood_request_id)
                .first()
            )
            if blood_request and blood_request.status in ("FULFILLED", "CLOSED"):
                await websocket.send_json(
                    {
                        "type": "error",
                        "thread_public_id": thread_public_id,
                        "detail": (
                            f"This blood request has been {blood_request.status.lower()} "
                            "and is no longer accepting messages."
                        ),
                    }
                )
                continue

            message = create_message(
                db, thread.id, role, validated.content, sender_id=user.id
            )

            try:
                _create_message_notification(db, thread, role, validated.content)
                db.commit()
            except Exception as e:
                db.rollback()
                logger.warning(f"Notification error: {e}")

            await _broadcast_thread_message(thread, message)
    except WebSocketDisconnect:
        pass
    finally:
        user_manager.disconnect(user_key, websocket)