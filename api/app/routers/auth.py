from typing import Annotated

from fastapi import APIRouter, Form

from app import services
from app.deps import Db, SignedIn
from app.schemas import MeOut, RegisterIn, RegisterOut, TokenOut, problem_responses

router = APIRouter(tags=["auth"])


@router.post(
    "/auth/register",
    status_code=201,
    response_model=RegisterOut,
    summary="Create a student account",
    responses=problem_responses(409, 422),
)
async def register(body: RegisterIn, db: Db) -> dict:
    account = await services.register(db, email=body.email, name=body.name, password=body.password)
    return {"user": services.account_view(account)}


@router.post(
    "/auth/login",
    response_model=TokenOut,
    summary="Sign in with e-mail (username field) and password",
    responses=problem_responses(401, 422, 429),
)
async def login(
    db: Db,
    username: Annotated[str, Form(max_length=254, description="The e-mail")],
    password: Annotated[str, Form(max_length=1024)],
) -> TokenOut:
    token, lifetime = await services.login(db, email=username, password=password)
    return TokenOut(access_token=token, expires_in=lifetime)


@router.get("/me", response_model=MeOut, summary="The signed-in user", responses=problem_responses(401))
async def me(actor: SignedIn, db: Db) -> dict:
    return services.account_view(await services.get_account(db, actor))
