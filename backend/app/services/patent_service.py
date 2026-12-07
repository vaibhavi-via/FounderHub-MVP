import logging
import re
from typing import Any
from urllib.parse import quote

from ..core.config import settings

logger = logging.getLogger(__name__)

# The original publications table is roughly 899 GB. Use the smaller research
# table so searches can stay within the pilot's 300 GB per-query safety cap.
TABLE_ID = "patents-public-data.google_patents_research.publications"
MAX_SEARCH_TERMS = 8
STOP_WORDS = {
    "a",
    "an",
    "and",
    "app",
    "based",
    "by",
    "for",
    "from",
    "help",
    "helps",
    "in",
    "into",
    "of",
    "on",
    "or",
    "platform",
    "solution",
    "startup",
    "system",
    "that",
    "the",
    "their",
    "to",
    "using",
    "with",
}


class PatentSearchError(Exception):
    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code


def extract_search_terms(query: str) -> list[str]:
    words = re.findall(r"[a-z0-9][a-z0-9-]{1,}", query.casefold())
    unique_words = list(dict.fromkeys(word for word in words if word not in STOP_WORDS))
    terms = unique_words[:MAX_SEARCH_TERMS]
    if not terms:
        raise PatentSearchError(
            422,
            "Enter a more specific idea or search keyword to find patents.",
        )
    return terms


def validate_publications_schema(schema: list[Any]) -> None:
    fields = {field.name: field for field in schema}
    for field_name in (
        "publication_number",
        "title",
        "abstract",
        "top_terms",
    ):
        if field_name not in fields:
            raise PatentSearchError(
                502,
                "The Google Public Patents table has an unsupported schema.",
            )

    for field_name in ("publication_number", "title", "abstract"):
        allowed_types = {"STRING"}
        if fields[field_name].field_type.upper() not in allowed_types:
            raise PatentSearchError(
                502,
                "The Google Public Patents table has an unsupported schema.",
            )

    top_terms = fields["top_terms"]
    if top_terms.field_type.upper() != "STRING" or top_terms.mode.upper() != "REPEATED":
        raise PatentSearchError(
            502,
            "The Google Public Patents table has an unsupported schema.",
        )


def _country_code(publication_number: str) -> str:
    country_code = publication_number.partition("-")[0]
    if not country_code:
        raise PatentSearchError(
            502,
            "Google Public Patents returned a record with an invalid publication number.",
        )
    return country_code.upper()


def _patent_record(row: Any) -> dict[str, Any]:
    publication_number = str(row["publication_number"])
    return {
        "publication_number": publication_number,
        "title": row["title"] or "",
        "abstract": row["abstract"] or "",
        # The research table does not include filing/publication dates.
        "filing_date": None,
        "publication_date": None,
        "country": _country_code(publication_number),
        "source_reference": (
            "https://patents.google.com/patent/"
            f"{quote(publication_number, safe='')}/en"
        ),
    }


def _query_sql() -> str:
    return f"""
        WITH candidates AS (
            SELECT
                publication_number,
                title,
                abstract,
                (
                    SELECT COUNT(DISTINCT term)
                    FROM UNNEST(@search_terms) AS term
                    WHERE STRPOS(LOWER(COALESCE(title, '')), term) > 0
                ) AS title_matches,
                (
                    SELECT COUNT(DISTINCT term)
                    FROM UNNEST(@search_terms) AS term
                    WHERE STRPOS(LOWER(COALESCE(abstract, '')), term) > 0
                ) AS abstract_matches,
                (
                    SELECT COUNT(DISTINCT term)
                    FROM UNNEST(@search_terms) AS term
                    CROSS JOIN UNNEST(top_terms) AS top_term
                    WHERE STRPOS(LOWER(top_term), term) > 0
                ) AS keyword_matches
            FROM `{TABLE_ID}`
        )
        SELECT
            publication_number,
            title,
            abstract
        FROM candidates
        WHERE title_matches > 0 OR abstract_matches > 0 OR keyword_matches > 0
        ORDER BY title_matches DESC, abstract_matches DESC,
                 keyword_matches DESC, publication_number DESC
        LIMIT @max_results
    """


def search_patents(query: str, limit: int = 10) -> list[dict[str, Any]]:
    if not settings.bigquery_sandbox_confirmed:
        raise PatentSearchError(
            503,
            "Patent search is disabled until BIGQUERY_SANDBOX_CONFIRMED=true. "
            "Use a Google BigQuery Sandbox project with no billing account.",
        )
    if not settings.bigquery_project_id.strip():
        raise PatentSearchError(
            503,
            "Patent search is not configured. Set BIGQUERY_PROJECT_ID and "
            "configure Google Application Default Credentials.",
        )
    search_terms = extract_search_terms(query)

    try:
        from google.api_core.exceptions import (
            BadRequest,
            Forbidden,
            GoogleAPICallError,
            NotFound,
        )
        from google.auth.exceptions import DefaultCredentialsError, GoogleAuthError
        from google.cloud import bigquery
    except ImportError as error:
        raise PatentSearchError(
            503,
            "The BigQuery client is unavailable. Install backend requirements.",
        ) from error

    try:
        client = bigquery.Client(project=settings.bigquery_project_id.strip())
    except DefaultCredentialsError as error:
        raise PatentSearchError(
            503,
            "Google credentials are unavailable. Configure Application Default "
            "Credentials for your BigQuery Sandbox project.",
        ) from error
    except GoogleAuthError as error:
        raise PatentSearchError(
            503,
            "Google credentials could not be refreshed. Re-authenticate your "
            "BigQuery Sandbox credentials.",
        ) from error

    try:
        table = client.get_table(TABLE_ID)
        validate_publications_schema(table.schema)
        config = bigquery.QueryJobConfig(
            use_query_cache=True,
            maximum_bytes_billed=settings.bigquery_max_bytes_billed,
            query_parameters=[
                bigquery.ArrayQueryParameter(
                    "search_terms",
                    "STRING",
                    search_terms,
                ),
                bigquery.ScalarQueryParameter("max_results", "INT64", limit),
            ],
        )
        job = client.query(
            _query_sql(),
            job_config=config,
            location=settings.bigquery_location,
        )
        return [_patent_record(row) for row in job.result()]
    except BadRequest as error:
        error_details = "; ".join(
            str(detail.get("message", ""))
            for detail in error.errors or ()
            if isinstance(detail, dict) and detail.get("message")
        )
        logger.warning(
            "BigQuery rejected patent search: %s",
            (error_details or str(error))[:1500],
        )
        raise PatentSearchError(
            422,
            "BigQuery rejected the search or it exceeded the configured query "
            "limit. Try a more specific search.",
        ) from error
    except Forbidden as error:
        error_details = "; ".join(
            str(detail.get("message", ""))
            for detail in error.errors or ()
            if isinstance(detail, dict) and detail.get("message")
        )
        logger.warning(
            "BigQuery denied patent search: %s",
            (error_details or str(error))[:1500],
        )
        raise PatentSearchError(
            503,
            "BigQuery access was denied. Check Sandbox project access and "
            "Application Default Credentials; this app does not enable billing.",
        ) from error
    except NotFound as error:
        raise PatentSearchError(
            502,
            "The public Google Patents table could not be found in BigQuery.",
        ) from error
    except GoogleAPICallError as error:
        if any(
            isinstance(detail, dict)
            and detail.get("reason") == "bytesBilledLimitExceeded"
            for detail in error.errors or ()
        ):
            raise PatentSearchError(
                422,
                "The public patent search exceeds the configured BigQuery byte "
                "limit. Choose a lower-scan data source or have the operator "
                "review the query limit.",
            ) from error
        raise PatentSearchError(
            502,
            "Google BigQuery could not complete the patent search.",
        ) from error
    except GoogleAuthError as error:
        raise PatentSearchError(
            503,
            "Google credentials could not be refreshed. Re-authenticate your "
            "BigQuery Sandbox credentials.",
        ) from error
    finally:
        client.close()
