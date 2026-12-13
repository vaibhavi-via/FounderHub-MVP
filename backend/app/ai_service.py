import json
import re

from groq import APIError, Groq
from pydantic import BaseModel, ConfigDict, Field

from .core.config import settings
from .domain_registry import get_domain, get_track


class AnalysisResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    overall_score: int = Field(strict=True, ge=1, le=100)
    problem_strength: int = Field(strict=True, ge=1, le=10)
    market_potential: int = Field(strict=True, ge=1, le=10)
    competition: int = Field(strict=True, ge=1, le=10)
    differentiation: int = Field(strict=True, ge=1, le=10)
    feasibility: int = Field(strict=True, ge=1, le=10)
    summary: str = Field(min_length=1, max_length=4000)
    strengths: list[str] = Field(min_length=1, max_length=20)
    risks: list[str] = Field(min_length=1, max_length=20)
    next_actions: list[str] = Field(min_length=1, max_length=20)


class PatentInsight(BaseModel):
    model_config = ConfigDict(extra="forbid")

    insight: str = Field(min_length=1, max_length=1200)
    evidence_publication_numbers: list[str] = Field(min_length=1, max_length=10)


class PatentSimilarity(BaseModel):
    model_config = ConfigDict(extra="forbid")

    publication_number: str = Field(min_length=1, max_length=80)
    comparison: str = Field(min_length=1, max_length=1200)


class PatentAnalysisResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    summary: str = Field(min_length=1, max_length=4000)
    similar_innovations: list[PatentSimilarity] = Field(max_length=10)
    technology_trends: list[PatentInsight] = Field(max_length=10)
    technical_approaches: list[PatentInsight] = Field(max_length=10)
    technology_gaps: list[PatentInsight] = Field(max_length=10)
    differentiation_opportunities: list[PatentInsight] = Field(max_length=10)
    further_research_questions: list[str] = Field(max_length=12)
    software_mvp_recommendations: list[str] = Field(max_length=12)
    assumptions: list[str] = Field(max_length=12)
    limitations: str = (
        "This is preliminary technical research, not a legal opinion. "
        "Patent records do not establish market demand or patentability."
    )


class CompactPatentInsight(BaseModel):
    model_config = ConfigDict(extra="forbid")

    insight: str = Field(min_length=1, max_length=360)
    evidence_publication_numbers: list[str] = Field(min_length=1, max_length=3)


class CompactPatentSimilarity(BaseModel):
    model_config = ConfigDict(extra="forbid")

    publication_number: str = Field(min_length=1, max_length=80)
    comparison: str = Field(min_length=1, max_length=360)


class CompactPatentAnalysisResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    summary: str = Field(min_length=1, max_length=900)
    similar_innovations: list[CompactPatentSimilarity] = Field(max_length=3)
    technology_trends: list[CompactPatentInsight] = Field(max_length=2)
    technical_approaches: list[CompactPatentInsight] = Field(max_length=2)
    technology_gaps: list[CompactPatentInsight] = Field(max_length=2)
    differentiation_opportunities: list[CompactPatentInsight] = Field(max_length=2)
    further_research_questions: list[str] = Field(max_length=3)
    software_mvp_recommendations: list[str] = Field(max_length=3)
    assumptions: list[str] = Field(max_length=3)
    limitations: str = (
        "Preliminary technical research only; this is not legal advice or proof of novelty."
    )


class AIProviderError(Exception):
    pass


def demo_analysis(idea: str) -> dict:
    return {
        "overall_score": 78,
        "problem_strength": 8,
        "market_potential": 8,
        "competition": 6,
        "differentiation": 7,
        "feasibility": 9,
        "summary": "A promising idea that should be validated with real users before major development.",
        "strengths": ["Clear user problem", "Focused MVP opportunity", "Measurable validation"],
        "risks": ["Competition", "Unproven willingness to pay"],
        "next_actions": [
            "Interview target users",
            "Study competitors",
            "Run a small validation experiment",
        ],
    }


def extract_json(content: str) -> dict:
    content = content.strip()
    if content.startswith("```"):
        content = re.sub(r"^```(?:json)?\s*", "", content)
        content = re.sub(r"\s*```$", "", content)
    start, end = content.find("{"), content.rfind("}")
    return json.loads(content[start : end + 1] if start >= 0 and end >= 0 else content)


def analyze_idea(
    idea: str,
    domain_id: str | None = None,
    validation_track_id: str | None = None,
) -> AnalysisResult:
    domain = get_domain(domain_id)
    track = get_track(validation_track_id)
    if settings.ai_demo_mode:
        return AnalysisResult.model_validate(demo_analysis(idea))
    if not settings.groq_api_key:
        raise AIProviderError(
            "Live AI is not configured. Set GROQ_API_KEY or explicitly enable AI_DEMO_MODE."
        )

    prompt = f"""Analyze this innovation idea using the selected domain and track.
Innovation domain: {domain.name}
Domain context: {domain.description}
Validation track: {track.name}
Track purpose: {track.description}
Evaluation criteria: {", ".join(track.evaluation_criteria)}
Domain-specific questions to address:
{chr(10).join(f"- {question}" for question in domain.validation_questions)}

Founder idea:
{idea}
Do not invent evidence or present missing information as a verified fact.
Use the domain-specific questions and the evaluation criteria in the analysis.
Return ONLY valid JSON with keys overall_score, problem_strength, market_potential, competition, differentiation, feasibility, summary, strengths, risks, next_actions. overall_score 1-100; other scores 1-10. Arrays for strengths, risks and next_actions. Practical actions. No markdown."""
    try:
        response = Groq(api_key=settings.groq_api_key).chat.completions.create(
            model=settings.groq_model,
            temperature=0.2,
            max_completion_tokens=settings.ai_max_completion_tokens,
            messages=[
                {
                    "role": "system",
                    "content": "You are a practical startup validation coach. Return valid JSON only.",
                },
                {"role": "user", "content": prompt},
            ],
        )
    except APIError as error:
        raise AIProviderError("The AI provider could not complete the request.") from error

    content = response.choices[0].message.content
    if not content:
        raise ValueError("The AI provider returned an empty analysis.")
    return AnalysisResult.model_validate(extract_json(content))


def analyze_patent_evidence(
    idea: str,
    patents: list[dict],
) -> CompactPatentAnalysisResult:
    if not settings.patent_ai_enabled:
        raise AIProviderError(
            "Patent AI analysis is disabled. Enable PATENT_AI_ENABLED only after "
            "confirming your existing Groq account uses free-tier access."
        )
    if settings.ai_demo_mode:
        raise AIProviderError(
            "Patent evidence analysis is unavailable in AI demo mode."
        )
    if not settings.groq_api_key:
        raise AIProviderError(
            "Live AI is not configured. Set GROQ_API_KEY for your existing provider."
        )

    evidence = [
        {
            "publication_number": patent["publication_number"],
            "title": patent["title"][:500],
            "abstract": patent["abstract"][:1800],
            "filing_date": (
                patent["filing_date"].isoformat()
                if patent["filing_date"] is not None
                else None
            ),
            "publication_date": (
                patent["publication_date"].isoformat()
                if patent["publication_date"] is not None
                else None
            ),
            "country": patent["country"],
        }
        for patent in patents
    ]
    prompt = f"""Analyze the founder's idea using only the supplied patent records as evidence.

Founder idea:
{idea}

Retrieved patent records (the complete evidence set):
{json.dumps(evidence, ensure_ascii=True)}

Return concise, valid JSON with exactly these keys:
summary, similar_innovations, technology_trends, technical_approaches,
technology_gaps, differentiation_opportunities, further_research_questions,
software_mvp_recommendations, assumptions.

Keep summary to 2 short sentences. Return at most 3 similar innovations, 2 items for each
other insight category, and 3 questions, recommendations, or assumptions. Keep every
comparison, insight, question, recommendation, and assumption to one short sentence.
similar_innovations is an array of objects with publication_number and comparison.
Every publication_number must exactly match a supplied record. Each other insight category
is an array of objects with insight and evidence_publication_numbers. Every evidence number
must exactly match a supplied record. Do not invent patents, titles, dates, counts, or
citations. If evidence is weak, return fewer items. Treat gaps and differentiation as
hypotheses to research, not proof of novelty or patentability. Do not infer market demand.
Put unverified premises in assumptions. Keep recommendations practical and distinguish them
from patent-record facts. Do not provide legal advice."""
    try:
        response = Groq(api_key=settings.groq_api_key).chat.completions.create(
            model=settings.groq_model,
            temperature=0.1,
            max_completion_tokens=settings.ai_max_completion_tokens,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a careful technology research assistant. Ground factual "
                        "claims in the supplied patent records and return valid JSON only."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
        )
    except APIError as error:
        raise AIProviderError(
            "The AI provider could not complete the patent evidence analysis."
        ) from error

    content = response.choices[0].message.content
    if not content:
        raise ValueError("The AI provider returned an empty patent analysis.")

    result = CompactPatentAnalysisResult.model_validate(extract_json(content))
    available_publications = {
        patent["publication_number"] for patent in patents
    }
    cited_publications = {
        item.publication_number for item in result.similar_innovations
    }
    for collection in (
        result.technology_trends,
        result.technical_approaches,
        result.technology_gaps,
        result.differentiation_opportunities,
    ):
        for item in collection:
            cited_publications.update(item.evidence_publication_numbers)

    if not cited_publications.issubset(available_publications):
        raise ValueError("The AI provider cited a patent outside the retrieved evidence.")

    return result
