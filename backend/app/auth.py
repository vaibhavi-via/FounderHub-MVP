import hashlib
import hmac
import logging
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import quote, urlsplit
from uuid import UUID

import jwt
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from .core.config import settings
from .db import engine
from .email_service import send_password_reset_email
from .security import DUMMY_PASSWORD_HASH, create_access_token, hash_password, verify_password

bearer_scheme = HTTPBearer(auto_error=False)
logger = logging.getLogger(__name__)
PASSWORD_RESET_LIFETIME = timedelta(minutes=30)


def authentication_error() -> HTTPException:
    return HTTPException(
        status_code=401,
        detail="Authentication is required.",
        headers={"WWW-Authenticate": "Bearer"},
    )


class RegisterPayload(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)
    invite_code: str | None = Field(default=None, max_length=128)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Name cannot be blank.")
        return value

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class LoginPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class PasswordResetRequestPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class PasswordResetCompletePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=32, max_length=256)
    password: str = Field(min_length=12, max_length=128)


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str | None = Field(default=None, min_length=1, max_length=120)
    bio: str | None = Field(default=None, max_length=2000)
    skills: str | None = Field(default=None, max_length=2000)
    interests: str | None = Field(default=None, max_length=2000)
    availability: str | None = Field(default=None, max_length=500)
    website: str | None = Field(default=None, max_length=500)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("Name cannot be blank.")
        return value

    @field_validator("website", mode="before")
    @classmethod
    def validate_website(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("Website must be text.")
        value = value.strip()
        if not value:
            return None
        parsed = urlsplit(value)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("Website must be a valid HTTP or HTTPS URL.")
        return value


router = APIRouter()


@router.get("/registration-config")
def registration_config():
    return {"invite_only": settings.pilot_invite_only}


def enforce_auth_rate_limit(
    request: Request,
    action: str,
    maximum: int,
    window: timedelta,
) -> None:
    client_ip = request.client.host if request.client else "unknown"
    key_hash = hmac.new(
        settings.secret_key.encode(),
        f"auth:{action}:{client_ip}".encode(),
        hashlib.sha256,
    ).hexdigest()
    now = datetime.now(timezone.utc)
    window_start = now - window
    with engine.begin() as connection:
        connection.execute(
            text(
                "DELETE FROM auth_rate_limits "
                "WHERE window_started_at < :cutoff"
            ),
            {"cutoff": now - timedelta(hours=24)},
        )
        attempt = connection.execute(
            text(
                """
                INSERT INTO auth_rate_limits (key_hash, window_started_at, request_count)
                VALUES (:key_hash, :now, 1)
                ON CONFLICT (key_hash) DO UPDATE
                SET request_count = CASE
                        WHEN auth_rate_limits.window_started_at <= :window_start THEN 1
                        ELSE auth_rate_limits.request_count + 1
                    END,
                    window_started_at = CASE
                        WHEN auth_rate_limits.window_started_at <= :window_start THEN :now
                        ELSE auth_rate_limits.window_started_at
                    END
                RETURNING window_started_at, request_count
                """
            ),
            {"key_hash": key_hash, "now": now, "window_start": window_start},
        ).mappings().one()

    if attempt["request_count"] > maximum:
        retry_at = attempt["window_started_at"] + window
        retry_seconds = max(1, int((retry_at - now).total_seconds()))
        raise HTTPException(
            status_code=429,
            detail="Too many authentication attempts. Please try again later.",
            headers={"Retry-After": str(retry_seconds)},
        )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise authentication_error()
    try:
        claims = jwt.decode(
            credentials.credentials,
            settings.secret_key,
            algorithms=["HS256"],
            issuer="founderhub",
            options={"require": ["exp", "iat", "iss", "sub"]},
        )
        user_id = UUID(claims["sub"])
    except (jwt.InvalidTokenError, ValueError, KeyError) as error:
        raise authentication_error() from error

    with engine.connect() as connection:
        user = connection.execute(
            text(
                """
                SELECT id, name, email, account_type, bio, skills, interests,
                       availability, website, created_at, password_changed_at
                FROM users
                WHERE id = :id
                """
            ),
            {"id": user_id},
        ).mappings().first()
    if user is None:
        raise authentication_error()
    password_changed_at = user["password_changed_at"]
    if password_changed_at is not None:
        if password_changed_at.tzinfo is None:
            password_changed_at = password_changed_at.replace(tzinfo=timezone.utc)
        issued_at = datetime.fromtimestamp(float(claims["iat"]), timezone.utc)
        # JWT iat claims are encoded as whole seconds. Store the reset time at
        # that precision too so a fresh login in the same second is not rejected.
        if issued_at < password_changed_at:
            raise authentication_error()
    result = dict(user)
    result.pop("password_changed_at", None)
    return result


def require_current_user(
    user: dict = Depends(get_current_user),
) -> dict:
    return user


def auth_response(user: dict) -> dict:
    return {
        "access_token": create_access_token(user["id"]),
        "token_type": "bearer",
        "user": user,
    }


@router.post("/register", status_code=201)
def register(payload: RegisterPayload, request: Request):
    enforce_auth_rate_limit(request, "register", 10, timedelta(hours=1))
    if settings.pilot_invite_only:
        configured_code = settings.pilot_invite_code.strip()
        if not configured_code:
            raise HTTPException(
                status_code=503,
                detail="Private registration is not configured. Contact the pilot owner.",
            )
        if not payload.invite_code or not secrets.compare_digest(
            payload.invite_code.encode("utf-8"),
            configured_code.encode("utf-8"),
        ):
            raise HTTPException(
                status_code=403,
                detail="A valid FounderHub pilot invite code is required to create an account.",
            )
    try:
        with engine.begin() as connection:
            user = connection.execute(
                text(
                    """
                    INSERT INTO users (name, email, password_hash, account_type)
                    VALUES (:name, :email, :password_hash, 'user')
                    RETURNING id, name, email, account_type, bio, skills, interests,
                              availability, website, created_at
                    """
                ),
                {
                    "name": payload.name,
                    "email": str(payload.email),
                    "password_hash": hash_password(payload.password),
                },
            ).mappings().one()
        return auth_response(dict(user))
    except IntegrityError as error:
        raise HTTPException(
            status_code=409,
            detail="An account with this email already exists.",
        ) from error


@router.post("/login")
def login(payload: LoginPayload, request: Request):
    enforce_auth_rate_limit(request, "login", 10, timedelta(minutes=15))
    with engine.connect() as connection:
        user = connection.execute(
            text(
                """
                SELECT id, name, email, account_type, password_hash, bio, skills,
                       interests, availability, website, created_at
                FROM users
                WHERE lower(email) = :email
                """
            ),
            {"email": str(payload.email)},
        ).mappings().first()

    password_hash = user["password_hash"] if user else DUMMY_PASSWORD_HASH
    if not verify_password(payload.password, password_hash) or user is None:
        raise HTTPException(
            status_code=401,
            detail="Email or password is incorrect.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return auth_response({key: value for key, value in user.items() if key != "password_hash"})


@router.post("/password-reset/request", status_code=202)
def request_password_reset(
    payload: PasswordResetRequestPayload,
    request: Request,
    background_tasks: BackgroundTasks,
):
    enforce_auth_rate_limit(request, "password_reset_request", 5, timedelta(hours=1))
    if not (
        settings.smtp_host.strip()
        and settings.smtp_from_email.strip()
        and (not settings.smtp_username.strip() or settings.smtp_password)
    ):
        raise HTTPException(
            status_code=503,
            detail="Password recovery is not configured on this app yet. Contact the app owner for help.",
        )

    now = datetime.now(timezone.utc)
    raw_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    with engine.begin() as connection:
        connection.execute(
            text("DELETE FROM password_reset_tokens WHERE expires_at <= :now"),
            {"now": now},
        )
        user = connection.execute(
            text("SELECT id, email FROM users WHERE lower(email) = :email"),
            {"email": str(payload.email)},
        ).mappings().first()
        if user is not None:
            connection.execute(
                text("DELETE FROM password_reset_tokens WHERE user_id = :user_id"),
                {"user_id": user["id"]},
            )
            connection.execute(
                text(
                    """
                    INSERT INTO password_reset_tokens (token_hash, user_id, expires_at)
                    VALUES (:token_hash, :user_id, :expires_at)
                    """
                ),
                {
                    "token_hash": token_hash,
                    "user_id": user["id"],
                    "expires_at": now + PASSWORD_RESET_LIFETIME,
                },
            )

    if user is not None:
        reset_url = (
            f"{settings.frontend_url.rstrip('/')}/?reset_token="
            f"{quote(raw_token, safe='')}"
        )
        background_tasks.add_task(
            send_password_reset_email,
            user["email"],
            reset_url,
        )

    return {
        "detail": "If an account exists for this email, password reset instructions are on their way."
    }


@router.post("/password-reset/complete", status_code=204)
def complete_password_reset(
    payload: PasswordResetCompletePayload,
    request: Request,
):
    enforce_auth_rate_limit(request, "password_reset_complete", 10, timedelta(hours=1))
    now = datetime.now(timezone.utc)
    token_hash = hashlib.sha256(payload.token.encode("utf-8")).hexdigest()
    new_password_hash = hash_password(payload.password)
    with engine.begin() as connection:
        token = connection.execute(
            text(
                """
                SELECT user_id
                FROM password_reset_tokens
                WHERE token_hash = :token_hash
                  AND used_at IS NULL
                  AND expires_at > :now
                FOR UPDATE
                """
            ),
            {"token_hash": token_hash, "now": now},
        ).mappings().first()
        if token is None:
            raise HTTPException(
                status_code=400,
                detail="This reset link is invalid or expired. Request a new one.",
            )
        connection.execute(
            text(
                """
                UPDATE users
                SET password_hash = :password_hash,
                    password_changed_at = :changed_at
                WHERE id = :user_id
                """
            ),
            {
                "password_hash": new_password_hash,
                "changed_at": now.replace(microsecond=0),
                "user_id": token["user_id"],
            },
        )
        connection.execute(
            text("DELETE FROM password_reset_tokens WHERE user_id = :user_id"),
            {"user_id": token["user_id"]},
        )

    return None


@router.get("/me")
def current_account(user: dict = Depends(require_current_user)):
    return user


@router.patch("/me")
def update_profile(
    payload: ProfileUpdate,
    user: dict = Depends(require_current_user),
):
    values = payload.model_dump(exclude_unset=True)
    if not values:
        raise HTTPException(status_code=400, detail="Provide at least one profile field.")
    if "name" in values and values["name"] is None:
        raise HTTPException(status_code=422, detail="Name cannot be null.")

    assignments = ", ".join(f"{column} = :{column}" for column in values)
    values["id"] = user["id"]
    with engine.begin() as connection:
        updated = connection.execute(
            text(
                f"UPDATE users SET {assignments} "
                "WHERE id = :id "
                "RETURNING id, name, email, account_type, bio, skills, interests, "
                "availability, website, created_at"
            ),
            values,
        ).mappings().one()
    return dict(updated)


@router.get("/users/{user_id}", dependencies=[Depends(require_current_user)])
def public_profile(user_id: UUID):
    with engine.connect() as connection:
        profile = connection.execute(
            text(
                """
                SELECT id, name, account_type, bio, skills, interests, availability,
                       website, created_at
                FROM users
                WHERE id = :id
                """
            ),
            {"id": user_id},
        ).mappings().first()
    if profile is None:
        raise HTTPException(status_code=404, detail="Profile not found.")
    return dict(profile)
