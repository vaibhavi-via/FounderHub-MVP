import json
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator
from sqlalchemy import text

from ..ai_service import AIProviderError, analyze_idea
from ..auth import require_current_user
from ..db import engine
from ..core.config import settings
from ..domain_registry import INNOVATION_DOMAINS, VALIDATION_TRACKS, get_domain, get_track
from ..services.ai_quota import enforce_ai_quota

router = APIRouter()


@router.get("/status")
def ai_status():
    status = {}
    if settings.ai_demo_mode:
        status = {"mode": "demo"}
    elif settings.groq_api_key:
        status = {"mode": "live", "daily_user_limit": settings.ai_daily_user_limit}
    else:
        status = {"mode": "unconfigured"}
    status["domains"] = [
        {
            "id": domain.id,
            "name": domain.name,
            "description": domain.description,
            "validation_questions": list(domain.validation_questions),
        }
        for domain in INNOVATION_DOMAINS.values()
    ]
    status["tracks"] = [
        {
            "id": track.id,
            "name": track.name,
            "description": track.description,
            "evaluation_criteria": list(track.evaluation_criteria),
        }
        for track in VALIDATION_TRACKS.values()
    ]
    return status


class IdeaPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    idea: str = Field(min_length=1, max_length=8000)
    startup_id: UUID | None = None
    domain_id: str | None = None
    validation_track_id: str | None = None

    @field_validator("idea")
    @classmethod
    def trim_idea(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Idea cannot be blank.")
        return value


@router.post("/idea-analysis")
def idea_analysis(
    payload: IdeaPayload,
    user: dict = Depends(require_current_user),
):
    try:
        domain = get_domain(payload.domain_id)
        track = get_track(payload.validation_track_id)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    if payload.startup_id is not None:
        with engine.connect() as connection:
            startup_exists = connection.execute(
                text(
                    "SELECT 1 FROM startups "
                    "WHERE id = :id AND owner_id = :owner_id"
                ),
                {"id": payload.startup_id, "owner_id": user["id"]},
            ).first()
        if startup_exists is None:
            raise HTTPException(status_code=404, detail="Startup not found.")

    if not settings.ai_demo_mode and settings.groq_api_key:
        enforce_ai_quota(user["id"])

    try:
        result = analyze_idea(
            payload.idea,
            domain_id=domain.id,
            validation_track_id=track.id,
        )
    except AIProviderError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error
    except (ValueError, ValidationError) as error:
        raise HTTPException(
            status_code=502,
            detail="The AI provider returned an invalid analysis. Please try again.",
        ) from error

    result_data = result.model_dump()
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                INSERT INTO ai_analyses
                    (startup_id, user_id, idea, domain_id,
                     validation_track_id, result)
                VALUES
                    (:startup_id, :user_id, :idea, :domain_id,
                     :validation_track_id, CAST(:result AS JSONB))
                """
            ),
            {
                "startup_id": payload.startup_id,
                "user_id": user["id"],
                "idea": payload.idea,
                "domain_id": domain.id,
                "validation_track_id": track.id,
                "result": json.dumps(result_data),
            },
        )
    return result_data


@router.get("/history")
def analysis_history(
    startup_id: UUID | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    user: dict = Depends(require_current_user),
):
    query = """
        SELECT id, startup_id, idea, domain_id, validation_track_id,
               result, created_at
        FROM ai_analyses
        WHERE user_id = :user_id
    """
    parameters: dict[str, object] = {"limit": limit, "user_id": user["id"]}
    if startup_id is not None:
        query += " AND startup_id = :startup_id"
        parameters["startup_id"] = startup_id
    query += " ORDER BY created_at DESC LIMIT :limit"
    with engine.connect() as connection:
        return [
            dict(row)
            for row in connection.execute(text(query), parameters).mappings().all()
        ]
