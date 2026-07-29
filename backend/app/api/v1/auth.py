from fastapi import APIRouter, Request
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy import select

from app.config import get_settings
from app.deps import CurrentUser, DbSession
from app.exceptions import AppError
from app.models.core import User
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserOut
from app.security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])
settings = get_settings()
limiter = Limiter(key_func=get_remote_address)


@router.post("/register", response_model=UserOut, status_code=201)
@limiter.limit(get_settings().RATE_LIMIT_AUTH)
def register(request: Request, payload: RegisterRequest, db: DbSession) -> User:
    existing = db.execute(select(User).where(User.email == payload.email.lower())).scalar_one_or_none()
    if existing:
        raise AppError("EMAIL_TAKEN", "An account with this email already exists.", 409)
    user = User(
        email=payload.email.lower(),
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=TokenResponse)
@limiter.limit(get_settings().RATE_LIMIT_AUTH)
def login(request: Request, payload: LoginRequest, db: DbSession) -> TokenResponse:
    user = db.execute(select(User).where(User.email == payload.email.lower())).scalar_one_or_none()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise AppError("INVALID_CREDENTIALS", "Incorrect email or password.", 401)
    if not user.is_active:
        raise AppError("ACCOUNT_DISABLED", "This account is disabled.", 403)
    token = create_access_token(user.id)
    return TokenResponse(access_token=token, expires_in_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> User:
    return user
