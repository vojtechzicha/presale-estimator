"""Pydantic models for all data contracts defined in the PRD."""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


class CaseMeta(BaseModel):
    case_id: str
    client: str = ""
    domain: str = ""
    tech_stack: list[str] = Field(default_factory=list)
    project_size_bucket: str = ""
    actual_md: Optional[float] = None
    notes: str = ""


class Snippet(BaseModel):
    source_id: str
    case_id: str
    file_type: str
    text: str


class SimilarCase(BaseModel):
    case_id: str
    reason: str
    evidence_source_ids: list[str] = Field(default_factory=list)


class EstimateRange(BaseModel):
    low_md: float = 0
    likely_md: float = 0
    high_md: float = 0


class EstimateBreakdownItem(BaseModel):
    label: str
    md: float
    reason: str = ""


class SpecificRisk(BaseModel):
    title: str
    description: str = ""
    impact: str = ""
    mitigation: str = ""
    evidence_source_ids: list[str] = Field(default_factory=list)


class RiskFactor(BaseModel):
    factor: str
    weight: float
    score: float = 1.5
    reason: str = ""
    evidence_source_ids: list[str] = Field(default_factory=list)


class RiskCoefficients(BaseModel):
    implementation: float = 1.0
    client: float = 1.0
    overall: float = 1.0


class RFQSummary(BaseModel):
    project_goal: str = ""
    requested_scope: str = ""
    known_constraints: str = ""
    open_questions: list[str] = Field(default_factory=list)


class OfferSection(BaseModel):
    title: str
    key_points: list[str] = Field(default_factory=list)


class DraftSnippet(BaseModel):
    section: str
    content: str


class OfferOutline(BaseModel):
    sections: list[OfferSection] = Field(default_factory=list)
    draft_snippets: list[DraftSnippet] = Field(default_factory=list)


class RiskFactors(BaseModel):
    implementation: list[RiskFactor] = Field(default_factory=list)
    client: list[RiskFactor] = Field(default_factory=list)


class RunOutput(BaseModel):
    run_id: str = ""
    rfq_summary: RFQSummary = Field(default_factory=RFQSummary)
    similar_cases: list[SimilarCase] = Field(default_factory=list)
    estimate_range: EstimateRange = Field(default_factory=EstimateRange)
    estimate_breakdown: list[EstimateBreakdownItem] = Field(default_factory=list)
    specific_risks: list[SpecificRisk] = Field(default_factory=list)
    risk_factors: RiskFactors = Field(default_factory=lambda: RiskFactors())
    risk_coefficients: RiskCoefficients = Field(default_factory=RiskCoefficients)
    offer_outline: OfferOutline = Field(default_factory=OfferOutline)
    confidence_notes: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class ContextHints(BaseModel):
    client: str = ""
    domain: str = ""
    stack: str = ""
    team_seniority: str = ""
    known_constraints: str = ""


class Manifest(BaseModel):
    run_id: str
    timestamp: str
    corpus_root: str
    cases_processed: int
    embedding_model: str
    status: str  # "success" | "fallback" | "error"


class ParsingStatus(BaseModel):
    case_id: str
    has_rfq: bool = False
    has_offer: bool = False
    has_estimate: bool = False
    has_meta: bool = False
    warnings: list[str] = Field(default_factory=list)


