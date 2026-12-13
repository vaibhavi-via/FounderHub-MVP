import json
import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from ..ai_service import AIProviderError, analyze_patent_evidence
from ..auth import require_current_user
from ..db import engine
from ..core.config import settings
from ..schemas.patent import PatentRecord, PatentSearchReport, PatentSearchRequest
from ..services.ai_quota import enforce_ai_quota
from ..services.patent_service import PatentSearchError, search_patents

logger = logging.getLogger(__name__)
router = APIRouter()


def _report_query() -> str:
    return """
        SELECT id, idea_id, idea, search_keyword, patents, analysis,
               analysis_error, created_at
        FROM patent_reports
    """


def _report_data(row) -> dict:
    report = dict(row)
    analysis = report["analysis"]
    if isinstance(analysis, str):
        report["analysis"] = json.loads(analysis)
    return report


@router.get("/status")
def patent_status(user: dict = Depends(require_current_user)):
    return {
        "search_configured": bool(
            settings.bigquery_sandbox_confirmed
            and settings.bigquery_project_id.strip()
        ),
        "analysis_enabled": bool(
            settings.patent_ai_enabled
            and not settings.ai_demo_mode
            and settings.groq_api_key
        ),
    }


@router.post("/search", response_model=PatentSearchReport)
def patent_search(
    payload: PatentSearchRequest,
    user: dict = Depends(require_current_user),
):
    if payload.startup_id is not None:
        with engine.connect() as connection:
            startup_exists = connection.execute(
                text("SELECT 1 FROM startups WHERE id = :id AND owner_id = :owner_id"),
                {"id": payload.startup_id, "owner_id": user["id"]},
            ).first()
        if startup_exists is None:
            raise HTTPException(status_code=404, detail="Startup not found.")

    try:
        patents = [
            PatentRecord.model_validate(record)
            for record in search_patents(payload.query_text, payload.limit)
        ]
    except PatentSearchError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error
    except ValidationError as error:
        logger.exception("Google Public Patents returned an invalid record.", exc_info=error)
        raise HTTPException(
            status_code=502,
            detail="Google Public Patents returned a record in an unexpected format.",
        ) from error

    analysis = None
    analysis_error = None
    if patents:
        try:
            if settings.patent_ai_enabled and not settings.ai_demo_mode and settings.groq_api_key:
                enforce_ai_quota(user["id"])
            analysis = analyze_patent_evidence(
                payload.idea_text,
                [patent.model_dump(mode="python") for patent in patents[:3]],
            ).model_dump(mode="json")
        except HTTPException as error:
            if error.status_code != 429:
                raise
            analysis_error = error.detail
        except AIProviderError as error:
            analysis_error = str(error)
        except (ValueError, ValidationError) as error:
            logger.warning("Patent AI analysis returned invalid output.", exc_info=error)
            analysis_error = (
                "The AI provider returned an invalid evidence analysis. "
                "Patent records were saved without AI guidance."
            )
    else:
        analysis_error = (
            "No matching patent records were found. Try a more specific technical "
            "keyword; no novelty conclusion can be drawn from an empty search."
        )

    search_keyword = payload.search_keyword or payload.idea_text[:200]
    try:
        with engine.begin() as connection:
            row = connection.execute(
                text(
                    """
                    INSERT INTO patent_reports
                        (user_id, idea_id, idea, search_keyword, patents,
                         analysis, analysis_error)
                    VALUES
                        (:user_id, :idea_id, :idea, :search_keyword,
                         CAST(:patents AS JSONB), CAST(:analysis AS JSONB),
                         :analysis_error)
                    RETURNING id, idea_id, idea, search_keyword, patents,
                              analysis, analysis_error, created_at
                    """
                ),
                {
                    "user_id": user["id"],
                    "idea_id": payload.startup_id,
                    "idea": payload.idea_text,
                    "search_keyword": search_keyword,
                    "patents": json.dumps(
                        [patent.model_dump(mode="json") for patent in patents]
                    ),
                    "analysis": json.dumps(analysis) if analysis is not None else None,
                    "analysis_error": analysis_error,
                },
            ).mappings().one()

            for patent in patents:
                connection.execute(
                    text(
                        """
                        INSERT INTO evidence_records
                            (user_id, startup_id, report_type, report_id,
                             evidence_type, stance, source_name, source_url,
                             title, description, retrieved_at, publication_date,
                             verification_status, attribution, metadata)
                        VALUES
                            (:user_id, :startup_id, 'patent_report', :report_id,
                             'existing_patent', 'neutral', 'Google Public Patents',
                             :source_url, :title, :description,
                             CURRENT_TIMESTAMP, :publication_date,
                             'verified_external',
                             'Google Public Patents public publication record',
                             CAST(:metadata AS JSONB))
                        """
                    ),
                    {
                        "user_id": user["id"],
                        "startup_id": payload.startup_id,
                        "report_id": row["id"],
                        "source_url": patent.source_reference,
                        "title": patent.title,
                        "description": (
                            patent.abstract[:4000]
                            if patent.abstract
                            else "Patent title and publication metadata retrieved."
                        ),
                        "publication_date": patent.publication_date,
                        "metadata": json.dumps(
                            {
                                "publication_number": patent.publication_number,
                                "country": patent.country,
                                "filing_date": (
                                    patent.filing_date.isoformat()
                                    if patent.filing_date is not None
                                    else None
                                ),
                            }
                        ),
                    },
                )
    except IntegrityError as error:
        if payload.startup_id is not None:
            raise HTTPException(status_code=404, detail="Startup not found.") from error
        logger.exception("Could not save patent report.", exc_info=error)
        raise HTTPException(
            status_code=500,
            detail="Could not save the patent report.",
        ) from error

    return _report_data(row)


@router.get("/reports", response_model=list[PatentSearchReport])
def patent_reports(
    startup_id: UUID | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    user: dict = Depends(require_current_user),
):
    query = _report_query() + " WHERE user_id = :user_id"
    parameters: dict[str, object] = {"user_id": user["id"], "limit": limit}
    if startup_id is not None:
        query += " AND idea_id = :idea_id"
        parameters["idea_id"] = startup_id
    query += " ORDER BY created_at DESC LIMIT :limit"
    with engine.connect() as connection:
        rows = connection.execute(text(query), parameters).mappings().all()
    return [_report_data(row) for row in rows]


@router.get("/reports/{report_id}", response_model=PatentSearchReport)
def patent_report(
    report_id: UUID,
    user: dict = Depends(require_current_user),
):
    with engine.connect() as connection:
        row = connection.execute(
            text(_report_query() + " WHERE id = :id AND user_id = :user_id"),
            {"id": report_id, "user_id": user["id"]},
        ).mappings().first()
    if row is None:
        raise HTTPException(status_code=404, detail="Patent report not found.")
    return _report_data(row)
