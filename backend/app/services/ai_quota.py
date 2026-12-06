import hashlib
import hmac
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import text

from ..core.config import settings
from ..db import engine


def enforce_ai_quota(user_id: object) -> None:
    """Reserve one live-AI request against shared minute and daily pilot limits."""
    now = datetime.now(timezone.utc)
    limits = (
        ("global-minute", timedelta(minutes=1), settings.ai_global_per_minute_limit),
        ("global-day", timedelta(hours=24), settings.ai_daily_global_limit),
        (f"user-day:{user_id}", timedelta(hours=24), settings.ai_daily_user_limit),
    )

    with engine.begin() as connection:
        connection.execute(
            text("DELETE FROM auth_rate_limits WHERE window_started_at < :cutoff"),
            {"cutoff": now - timedelta(hours=24)},
        )
        for label, window, maximum in limits:
            key_hash = hmac.new(
                settings.secret_key.encode("utf-8"),
                f"ai:{label}".encode("utf-8"),
                hashlib.sha256,
            ).hexdigest()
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
                {
                    "key_hash": key_hash,
                    "now": now,
                    "window_start": now - window,
                },
            ).mappings().one()
            if attempt["request_count"] > maximum:
                retry_at = attempt["window_started_at"] + window
                retry_seconds = max(1, int((retry_at - now).total_seconds()))
                raise HTTPException(
                    status_code=429,
                    detail="The FounderHub pilot AI limit has been reached. Please try again later.",
                    headers={"Retry-After": str(retry_seconds)},
                )
