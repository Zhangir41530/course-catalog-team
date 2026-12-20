import json
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from app.config import settings
from app.deps import SignedIn
from app.realtime import MAX_CONNECTIONS_PER_USER, MAX_MESSAGE_BYTES, TICKET_SECONDS, hub, tickets
from app.schemas import problem_responses

log = logging.getLogger("catalog")
router = APIRouter(tags=["realtime"])


class TicketOut(BaseModel):
    ticket: str
    expires_in: int


@router.post(
    "/ws/ticket",
    response_model=TicketOut,
    summary="A one-time ticket (30 s) for connecting to GET /ws",
    responses=problem_responses(401),
)
async def ws_ticket(actor: SignedIn) -> TicketOut:
    return TicketOut(ticket=tickets.issue(actor.user_id), expires_in=TICKET_SECONDS)


@router.websocket("/ws")
async def ws(websocket: WebSocket) -> None:
    # Cross-Site WebSocket Hijacking: only our own frontend may connect (RT-02)
    if websocket.headers.get("origin", "").rstrip("/") != settings.frontend_origin:
        log.warning("ws refused reason=origin")
        await websocket.close(code=1008)  # before accept: the handshake gets HTTP 403
        return
    user_id = tickets.redeem(websocket.query_params.get("ticket"))
    if user_id is None:
        log.warning("ws refused reason=ticket")
        await websocket.close(code=4401)  # before accept: HTTP 403
        return

    await websocket.accept()
    if hub.count(user_id) >= MAX_CONNECTIONS_PER_USER:
        log.warning("ws refused reason=too-many user=%s", user_id)
        await websocket.close(code=4429)
        return

    hub.add(user_id, websocket)
    try:
        while True:
            message = await websocket.receive()
            if message["type"] == "websocket.disconnect":
                break
            text = message.get("text")
            if text is None or len(text.encode()) > MAX_MESSAGE_BYTES:
                await websocket.close(code=1008)
                break
            try:
                payload = json.loads(text)
            except ValueError:
                payload = None
            if payload != {"type": "ping"}:
                # the client may only ping (RT-03)
                await websocket.close(code=1008)
                break
            await websocket.send_text('{"type":"pong"}')
    except WebSocketDisconnect:
        pass
    finally:
        hub.remove(user_id, websocket)  # closed or dropped: gone from the registry at once
