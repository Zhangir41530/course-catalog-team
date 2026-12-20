"""Who is calling: the user is taken from the Bearer token, never from the request body."""

from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.errors import Forbidden, Unauthorized
from app.models import User
from app.security import decode_access_token

_bearer = HTTPBearer(auto_error=False, description="The access token from POST /auth/login")

Db = Annotated[AsyncSession, Depends(get_db)]


@dataclass(frozen=True)
class Actor:
    """The signed-in user as the service layer sees it (no HTTP inside)."""

    user_id: int
    email: str
    role: str
    student_id: int | None

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"


async def load_actor(db: AsyncSession, token: str | None) -> Actor | None:
    if not token:
        return None
    user_id = decode_access_token(token)
    if user_id is None:
        return None
    user = await db.get(User, user_id)
    if user is None:
        return None
    return Actor(user_id=user.id, email=user.email, role=user.role, student_id=user.student_id)


async def optional_actor(
    request: Request,
    db: Db,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> Actor | None:
    actor = await load_actor(db, credentials.credentials if credentials else None)
    if actor is not None:
        request.state.user_id = actor.user_id
    return actor


async def current_actor(actor: Annotated[Actor | None, Depends(optional_actor)]) -> Actor:
    if actor is None:
        raise Unauthorized()
    return actor


async def admin_actor(actor: Annotated[Actor, Depends(current_actor)]) -> Actor:
    if not actor.is_admin:
        raise Forbidden("Only an administrator can do this")
    return actor


MaybeActor = Annotated[Actor | None, Depends(optional_actor)]
SignedIn = Annotated[Actor, Depends(current_actor)]
AdminOnly = Annotated[Actor, Depends(admin_actor)]
