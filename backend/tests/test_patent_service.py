from datetime import date
import json
from types import SimpleNamespace

import pytest

from app import ai_service
from app.ai_service import AIProviderError, analyze_patent_evidence
from app.core.config import settings
from app.services import patent_service
from app.services.patent_service import (
    PatentSearchError,
    _patent_record,
    _query_sql,
    extract_search_terms,
    search_patents,
    validate_publications_schema,
)


def _field(name, field_type, mode="NULLABLE", fields=()):
    return SimpleNamespace(
        name=name,
        field_type=field_type,
        mode=mode,
        fields=list(fields),
    )


def _publications_schema():
    nested_fields = [
        _field("text", "STRING"),
        _field("language", "STRING"),
    ]
    return [
        _field("publication_number", "STRING"),
        _field("country_code", "STRING"),
        _field("filing_date", "DATE"),
        _field("publication_date", "DATE"),
        _field("title_localized", "RECORD", "REPEATED", nested_fields),
        _field("abstract_localized", "RECORD", "REPEATED", nested_fields),
    ]


def test_extract_search_terms_removes_common_words_and_limits_results():
    terms = extract_search_terms(
        "A platform for AI-powered crop disease detection using satellite images"
    )

    assert terms == [
        "ai-powered",
        "crop",
        "disease",
        "detection",
        "satellite",
        "images",
    ]


def test_extract_search_terms_rejects_empty_text():
    with pytest.raises(PatentSearchError, match="more specific"):
        extract_search_terms("and the for")


def test_schema_validation_accepts_expected_google_patents_fields():
    validate_publications_schema(_publications_schema())


def test_schema_validation_rejects_missing_fields():
    with pytest.raises(PatentSearchError, match="unsupported schema"):
        validate_publications_schema(_publications_schema()[:-1])


def test_query_uses_bound_parameters_and_fixed_public_table():
    query = _query_sql()

    assert "FROM `patents-public-data.patents.publications`" in query
    assert "@search_terms" in query
    assert "@max_results" in query
    assert "CROSS JOIN UNNEST(title_localized) AS item" in query
    assert "CROSS JOIN UNNEST(abstract_localized) AS item" in query
    assert query.count("STRPOS(LOWER(item.text), term) > 0") == 2
    assert "WHERE title_matches > 0 OR abstract_matches > 0" in query
    assert "CONTAINS_SUBSTR" not in query
    assert "UNNEST(title_localized)" in query
    assert "UNNEST(abstract_localized)" in query


def test_patent_record_normalizes_dates_and_source_url():
    patent = _patent_record(
        {
            "publication_number": "US1234567A1",
            "title": "Sample technology",
            "abstract": "A verified public record.",
            "filing_date": 20200102,
            "publication_date": 20210506,
            "country_code": "US",
        }
    )

    assert patent["filing_date"] == date(2020, 1, 2)
    assert patent["publication_date"] == date(2021, 5, 6)
    assert patent["source_reference"] == (
        "https://patents.google.com/patent/US1234567A1/en"
    )


def test_patent_search_requires_sandbox_confirmation(monkeypatch):
    monkeypatch.setattr(settings, "bigquery_sandbox_confirmed", False)

    with pytest.raises(PatentSearchError, match="BIGQUERY_SANDBOX_CONFIRMED"):
        search_patents("crop disease detection")


def test_patent_search_validates_schema_and_applies_query_cap(monkeypatch):
    from google.cloud import bigquery

    calls = []

    class FakeJob:
        def result(self):
            return [
                {
                    "publication_number": "US1234567A1",
                    "title": "Crop disease detection",
                    "abstract": "A verified public record.",
                    "filing_date": 20200102,
                    "publication_date": 20210506,
                    "country_code": "US",
                }
            ]

    class FakeClient:
        def get_table(self, table_id):
            calls.append(("schema", table_id))
            return SimpleNamespace(schema=_publications_schema())

        def query(self, query, job_config, location):
            calls.append(("query", query, job_config, location))
            return FakeJob()

        def close(self):
            calls.append(("close",))

    monkeypatch.setattr(settings, "bigquery_sandbox_confirmed", True)
    monkeypatch.setattr(settings, "bigquery_project_id", "sandbox-project")
    monkeypatch.setattr(
        settings,
        "bigquery_max_bytes_billed",
        1_000_000_000,
    )
    monkeypatch.setattr(bigquery, "Client", lambda project: FakeClient())

    records = patent_service.search_patents("crop disease detection", limit=5)

    assert len(records) == 1
    assert records[0]["publication_number"] == "US1234567A1"
    assert calls[0] == (
        "schema",
        "patents-public-data.patents.publications",
    )
    query_call = calls[1]
    assert query_call[0] == "query"
    assert query_call[2].maximum_bytes_billed == 1_000_000_000
    assert query_call[2].query_parameters[0].values == [
        "crop",
        "disease",
        "detection",
    ]
    assert calls[-1] == ("close",)


def test_patent_search_reports_when_bigquery_byte_cap_is_exceeded(monkeypatch):
    from google.api_core.exceptions import InternalServerError
    from google.cloud import bigquery

    class FakeJob:
        def result(self):
            raise InternalServerError(
                "Query exceeded limit for bytes billed.",
                errors=[{"reason": "bytesBilledLimitExceeded"}],
            )

    class FakeClient:
        def get_table(self, table_id):
            return SimpleNamespace(schema=_publications_schema())

        def query(self, query, job_config, location):
            return FakeJob()

        def close(self):
            pass

    monkeypatch.setattr(settings, "bigquery_sandbox_confirmed", True)
    monkeypatch.setattr(settings, "bigquery_project_id", "sandbox-project")
    monkeypatch.setattr(settings, "bigquery_max_bytes_billed", 1_000_000_000)
    monkeypatch.setattr(bigquery, "Client", lambda project: FakeClient())

    with pytest.raises(PatentSearchError) as error:
        search_patents("crop disease detection", limit=1)

    assert error.value.status_code == 422
    assert "configured BigQuery byte limit" in str(error.value)


def test_patent_ai_is_disabled_by_default(monkeypatch):
    monkeypatch.setattr(settings, "patent_ai_enabled", False)
    monkeypatch.setattr(settings, "ai_demo_mode", False)
    monkeypatch.setattr(settings, "groq_api_key", "test-key")

    with pytest.raises(AIProviderError, match="PATENT_AI_ENABLED"):
        analyze_patent_evidence("test idea", [])


def test_patent_ai_rejects_citations_not_in_retrieved_evidence(monkeypatch):
    result = {
        "summary": "Evidence summary.",
        "similar_innovations": [],
        "technology_trends": [
            {
                "insight": "A trend.",
                "evidence_publication_numbers": ["US0000000A1"],
            }
        ],
        "technical_approaches": [],
        "technology_gaps": [],
        "differentiation_opportunities": [],
        "further_research_questions": [],
        "software_mvp_recommendations": [],
        "assumptions": [],
    }

    class FakeGroq:
        def __init__(self, api_key):
            self.chat = SimpleNamespace(
                completions=SimpleNamespace(
                    create=lambda **kwargs: SimpleNamespace(
                        choices=[
                            SimpleNamespace(
                                message=SimpleNamespace(
                                    content=json.dumps(result)
                                )
                            )
                        ]
                    )
                )
            )

    monkeypatch.setattr(settings, "patent_ai_enabled", True)
    monkeypatch.setattr(settings, "ai_demo_mode", False)
    monkeypatch.setattr(settings, "groq_api_key", "test-key")
    monkeypatch.setattr(ai_service, "Groq", FakeGroq)

    with pytest.raises(ValueError, match="outside the retrieved evidence"):
        analyze_patent_evidence(
            "Crop disease detection",
            [
                {
                    "publication_number": "US1234567A1",
                    "title": "Crop disease detection",
                    "abstract": "A verified public record.",
                    "filing_date": date(2020, 1, 2),
                    "publication_date": date(2021, 5, 6),
                    "country": "US",
                    "source_reference": (
                        "https://patents.google.com/patent/US1234567A1/en"
                    ),
                }
            ],
        )
