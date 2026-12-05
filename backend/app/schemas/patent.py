from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..ai_service import PatentAnalysisResult


class PatentSearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    idea: str | None = Field(default=None, min_length=1, max_length=8000)
    search_keyword: str | None = Field(default=None, min_length=1, max_length=200)
    startup_id: UUID | None = None
    limit: int = Field(default=10, ge=1, le=25)

    @field_validator("idea", "search_keyword")
    @classmethod
    def trim_search_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("Search text cannot be blank.")
        return value

    @model_validator(mode="after")
    def require_search_text(self):
        if self.idea is None and self.search_keyword is None:
            raise ValueError("Provide a startup idea or search keyword.")
        return self

    @property
    def idea_text(self) -> str:
        return self.idea or self.search_keyword or ""

    @property
    def query_text(self) -> str:
        return self.search_keyword or self.idea_text


class PatentRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    publication_number: str = Field(min_length=1, max_length=80)
    title: str = Field(max_length=2000)
    abstract: str = Field(max_length=12000)
    filing_date: date | None
    publication_date: date | None
    country: str = Field(max_length=8)
    source_reference: str = Field(min_length=1, max_length=500)


class PatentSearchReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    idea_id: UUID | None
    idea: str
    search_keyword: str
    patents: list[PatentRecord]
    analysis: PatentAnalysisResult | None
    analysis_error: str | None
    created_at: datetime
