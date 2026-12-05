import re
from datetime import date, datetime
from typing import Any
from urllib.parse import quote

from ..core.config import settings

TABLE_ID = "patents-public-data.patents.publications"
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
        "country_code",
        "filing_date",
        "publication_date",
        "title_localized",
        "abstract_localized",
    ):
        if field_name not in fields:
            raise PatentSearchError(
                502,
                "The Google Public Patents table has an unsupported schema.",
            )

    expected_types = {
        "publication_number": {"STRING"},
        "country_code": {"STRING"},
        "filing_date": {"DATE", "INT64", "INTEGER"},
        "publication_date": {"DATE", "INT64", "INTEGER"},
    }
    for field_name, allowed_types in expected_types.items():
        if fields[field_name].field_type.upper() not in allowed_types:
            raise PatentSearchError(
                502,
                "The Google Public Patents table has an unsupported schema.",
            )

    for field_name in ("title_localized", "abstract_localized"):
        nested_field = fields[field_name]
        nested_fields = {field.name: field for field in nested_field.fields}
        if (
            nested_field.field_type.upper() not in {"RECORD", "STRUCT"}
            or nested_field.mode.upper() != "REPEATED"
            or "text" not in nested_fields
            or nested_fields["text"].field_type.upper() != "STRING"
            or "language" not in nested_fields
            or nested_fields["language"].field_type.upper() != "STRING"
        ):
            raise PatentSearchError(
                502,
                "The Google Public Patents table has an unsupported schema.",
            )


def _format_date(value: Any) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return datetime.strptime(str(value), "%Y%m%d").date()
    except (TypeError, ValueError) as error:
        raise PatentSearchError(
            502,
            "Google Public Patents returned a record with an invalid date.",
        ) from error


def _patent_record(row: Any) -> dict[str, Any]:
    publication_number = str(row["publication_number"])
    return {
        "publication_number": publication_number,
        "title": row["title"] or "",
        "abstract": row["abstract"] or "",
        "filing_date": _format_date(row["filing_date"]),
        "publication_date": _format_date(row["publication_date"]),
        "country": row["country_code"] or "",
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
                country_code,
                filing_date,
                publication_date,
                COALESCE(
                    (SELECT item.text FROM UNNEST(title_localized) AS item
                     WHERE item.language = 'en' LIMIT 1),
                    (SELECT item.text FROM UNNEST(title_localized) AS item LIMIT 1),
                    ''
                ) AS title,
                COALESCE(
                    (SELECT item.text FROM UNNEST(abstract_localized) AS item
                     WHERE item.language = 'en' LIMIT 1),
                    (SELECT item.text FROM UNNEST(abstract_localized) AS item LIMIT 1),
                    ''
                ) AS abstract,
                (
                    SELECT COUNT(DISTINCT term)
                    FROM UNNEST(@search_terms) AS term
                    CROSS JOIN UNNEST(title_localized) AS item
                    WHERE STRPOS(LOWER(item.text), term) > 0
                ) AS title_matches,
                (
                    SELECT COUNT(DISTINCT term)
                    FROM UNNEST(@search_terms) AS term
                    CROSS JOIN UNNEST(abstract_localized) AS item
                    WHERE STRPOS(LOWER(item.text), term) > 0
                ) AS abstract_matches
            FROM `{TABLE_ID}`
        )
        SELECT
            publication_number,
            country_code,
            filing_date,
            publication_date,
            title,
            abstract
        FROM candidates
        WHERE title_matches > 0 OR abstract_matches > 0
        ORDER BY title_matches DESC, abstract_matches DESC, publication_date DESC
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
        raise PatentSearchError(
            422,
            "BigQuery rejected the search or it exceeded the configured query "
            "limit. Try a more specific search.",
        ) from error
    except Forbidden as error:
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
