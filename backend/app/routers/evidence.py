from datetime import date
from typing import Literal
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import text

from ..auth import require_current_user
from ..db import engine
from ..domain_registry import get_domain

router = APIRouter()

EvidenceType = Literal[
    "scientific_research",
    "existing_patent",
    "government_dataset",
    "customer_survey",
    "experiment",
    "ai_hypothesis",
    "manual",
]
EvidenceStance = Literal["supporting", "contradictory", "missing", "neutral"]
VerificationStatus = Literal[
    "verified_external",
    "user_provided",
    "customer_feedback",
    "experiment_result",
    "ai_generated",
    "unverified",
]


class EvidenceIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    startup_id: UUID | None = None
    evidence_type: EvidenceType
    stance: EvidenceStance = "neutral"
    source_name: str = Field(min_length=1, max_length=200)
    source_url: str | None = Field(default=None, max_length=2000)
    title: str | None = Field(default=None, max_length=500)
    description: str = Field(min_length=1, max_length=4000)
    claim: str | None = Field(default=None, max_length=2000)
    publication_date: date | None = None
    domain_id: str | None = None
    verification_status: VerificationStatus = "unverified"
    licence_or_terms: str | None = Field(default=None, max_length=1000)
    attribution: str | None = Field(default=None, max_length=1000)

    @field_validator("source_name", "description")
    @classmethod
    def reject_blank_required(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("This field cannot be blank.")
        return value

    @field_validator("source_url")
    @classmethod
    def validate_source_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            return None
        parsed = urlsplit(value)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("Source URL must be a complete HTTP or HTTPS URL.")
        return value

    @field_validator("domain_id")
    @classmethod
    def validate_domain(cls, value: str | None) -> str | None:
        if value is None:
            return None
        get_domain(value)
        return value


@router.get("/records")
def evidence_records(
    startup_id: UUID | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    user: dict = Depends(require_current_user),
):
    query = """
        SELECT id, startup_id, report_type, report_id, evidence_type, stance,
               source_name, source_url, title, description, claim,
               retrieved_at, publication_date, domain_id, verification_status,
               licence_or_terms, attribution, metadata, created_at
        FROM evidence_records
        WHERE user_id = :user_id
    """
    parameters: dict[str, object] = {"user_id": user["id"], "limit": limit}
    if startup_id is not None:
        query += " AND startup_id = :startup_id"
        parameters["startup_id"] = startup_id
    query += " ORDER BY created_at DESC LIMIT :limit"
    with engine.connect() as connection:
        return [
            dict(row)
            for row in connection.execute(text(query), parameters).mappings().all()
        ]


@router.post("/records", status_code=201)
def create_evidence(
    payload: EvidenceIn,
    user: dict = Depends(require_current_user),
):
    with engine.begin() as connection:
        if payload.startup_id is not None:
            owned = connection.execute(
                text(
                    "SELECT 1 FROM startups "
                    "WHERE id = :startup_id AND owner_id = :user_id"
                ),
                {"startup_id": payload.startup_id, "user_id": user["id"]},
            ).first()
            if owned is None:
                raise HTTPException(status_code=404, detail="Startup not found.")

        row = connection.execute(
            text(
                """
                INSERT INTO evidence_records
                    (user_id, startup_id, evidence_type, stance, source_name,
                     source_url, title, description, claim, publication_date,
                     domain_id, verification_status, licence_or_terms, attribution)
                VALUES
                    (:user_id, :startup_id, :evidence_type, :stance, :source_name,
                     :source_url, :title, :description, :claim, :publication_date,
                     :domain_id, :verification_status, :licence_or_terms, :attribution)
                RETURNING id, startup_id, report_type, report_id, evidence_type,
                          stance, source_name, source_url, title, description, claim,
                          retrieved_at, publication_date, domain_id,
                          verification_status, licence_or_terms, attribution,
                          metadata, created_at
                """
            ),
            {"user_id": user["id"], **payload.model_dump()},
        ).mappings().one()
        return dict(row)


@router.delete("/records/{record_id}", status_code=204)
def delete_evidence(record_id: UUID, user: dict = Depends(require_current_user)):
    with engine.begin() as connection:
        deleted = connection.execute(
            text(
                "DELETE FROM evidence_records "
                "WHERE id = :record_id AND user_id = :user_id "
                "RETURNING id"
            ),
            {"record_id": record_id, "user_id": user["id"]},
        ).first()
        if deleted is None:
            raise HTTPException(status_code=404, detail="Evidence record not found.")


@router.get("/summary")
def evidence_summary(
    startup_id: UUID,
    user: dict = Depends(require_current_user),
):
    with engine.connect() as connection:
        owned = connection.execute(
            text(
                "SELECT 1 FROM startups "
                "WHERE id = :startup_id AND owner_id = :user_id"
            ),
            {"startup_id": startup_id, "user_id": user["id"]},
        ).first()
        if owned is None:
            raise HTTPException(status_code=404, detail="Startup not found.")

        rows = connection.execute(
            text(
                """
                SELECT evidence_type, stance, verification_status, count(*) AS count
                FROM evidence_records
                WHERE startup_id = :startup_id AND user_id = :user_id
                GROUP BY evidence_type, stance, verification_status
                ORDER BY evidence_type, stance
                """
            ),
            {"startup_id": startup_id, "user_id": user["id"]},
        ).mappings().all()
        return {
            "startup_id": str(startup_id),
            "confidence": (
                "Strong evidence available"
                if any(row["stance"] == "supporting" and row["count"] >= 3 for row in rows)
                else "Limited supporting evidence"
                if any(row["stance"] == "supporting" for row in rows)
                else "Insufficient information"
            ),
            "counts": [dict(row) for row in rows],
        }
