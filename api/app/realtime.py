"""Live updates over one WebSocket channel (RT-01..RT-03).

* the browser gets a one-time ticket (POST /ws/ticket, through Next.js), never the JWT;
* tickets and connections live in this process's memory: enough for one API
  instance. With two instances an event raised on one would not reach clients of
  the other; the fix is a shared bus such as PostgreSQL LISTEN/NOTIFY or Redis
  pub/sub (docs/ARCHITECTURE.md);
* events carry no personal data: only course ids and counters.
"""

import asyncio
import json
import logging
import secrets
import time
from collections import defaultdict
from dataclasses import dataclass

from fastapi import WebSocket

log = logging.getLogger("catalog")

TICKET_SECONDS = 30
MAX_CONNECTIONS_PER_USER = 5
MAX_MESSAGE_BYTES = 1024


@dataclass
class _Ticket:
    user_id: int
    expires: float


class TicketStore:
    def __init__(self) -> None:
        self._tickets: dict[str, _Ticket] = {}

    def issue(self, user_id: int) -> str:
        self._drop_expired()
        ticket = secrets.token_urlsafe(32)
        self._tickets[ticket] = _Ticket(user_id=user_id, expires=time.monotonic() + TICKET_SECONDS)
        return ticket

    def redeem(self, ticket: str | None) -> int | None:
        """Returns the user id once; a second use, a wrong or an old ticket gives None."""
        if not ticket:
            return None
        found = self._tickets.pop(ticket, None)  # pop: a ticket works only once
        if found is None or found.expires < time.monotonic():
            return None
        return found.user_id

    def _drop_expired(self) -> None:
        now = time.monotonic()
        for key in [k for k, t in self._tickets.items() if t.expires < now]:
            self._tickets.pop(key, None)


class Hub:
    """Who is connected; broadcasting to everyone."""

    def __init__(self) -> None:
        self._by_user: dict[int, set[WebSocket]] = defaultdict(set)

    def count(self, user_id: int) -> int:
        return len(self._by_user.get(user_id, ()))

    def add(self, user_id: int, ws: WebSocket) -> None:
        self._by_user[user_id].add(ws)

    def remove(self, user_id: int, ws: WebSocket) -> None:
        sockets = self._by_user.get(user_id)
        if sockets is not None:
            sockets.discard(ws)
            if not sockets:
                self._by_user.pop(user_id, None)

    async def broadcast(self, event: dict) -> None:
        text = json.dumps(event)
        targets = [(uid, ws) for uid, sockets in list(self._by_user.items()) for ws in list(sockets)]

        async def send(uid: int, ws: WebSocket) -> None:
            try:
                await asyncio.wait_for(ws.send_text(text), timeout=2)
            except Exception:
                # one broken client must not stop the others: drop it from the registry
                self.remove(uid, ws)

        await asyncio.gather(*(send(uid, ws) for uid, ws in targets))


tickets = TicketStore()
hub = Hub()


async def publish(event_type: str, **data: object) -> None:
    """Called by services after a successful commit."""
    try:
        await hub.broadcast({"type": event_type, **data})
    except Exception:
        log.error("broadcast failed type=%s", event_type)
