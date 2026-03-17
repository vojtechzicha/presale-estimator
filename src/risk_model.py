"""Risk coefficient calculation engine."""

from __future__ import annotations

from .schemas import RiskFactor, RiskCoefficients, RiskFactors

# Implementation risk factors with default weights
IMPLEMENTATION_FACTORS = [
    {"factor": "Jasnost požadavků", "weight": 0.25},
    {"factor": "Technologická znalost", "weight": 0.20},
    {"factor": "Integrační složitost", "weight": 0.20},
    {"factor": "Zkušenost týmu", "weight": 0.20},
    {"factor": "Stabilita scope", "weight": 0.15},
]

# Client risk factors with default weights
CLIENT_FACTORS = [
    {"factor": "Rozhodovací proces", "weight": 0.25},
    {"factor": "Platební morálka", "weight": 0.20},
    {"factor": "Technická vyspělost", "weight": 0.20},
    {"factor": "Komunikace", "weight": 0.20},
    {"factor": "Historie Scope Creep", "weight": 0.15},
]

ALLOWED_SCORES = [1.0, 1.5, 2.0]
DEFAULT_SCORE = 1.5


def create_default_risk_factors() -> RiskFactors:
    """Create risk factors with default scores (1.5 = unknown)."""
    impl = [
        RiskFactor(factor=f["factor"], weight=f["weight"], score=DEFAULT_SCORE)
        for f in IMPLEMENTATION_FACTORS
    ]
    client = [
        RiskFactor(factor=f["factor"], weight=f["weight"], score=DEFAULT_SCORE)
        for f in CLIENT_FACTORS
    ]
    return RiskFactors(implementation=impl, client=client)


def calculate_dimension_coefficient(factors: list[RiskFactor]) -> float:
    """Calculate weighted average coefficient for a dimension."""
    return round(sum(f.weight * f.score for f in factors), 2)


def calculate_coefficients(risk_factors: RiskFactors) -> RiskCoefficients:
    """Calculate all risk coefficients from factors."""
    impl = calculate_dimension_coefficient(risk_factors.implementation)
    client = calculate_dimension_coefficient(risk_factors.client)
    overall = round((impl + client) / 2, 2)
    return RiskCoefficients(implementation=impl, client=client, overall=overall)


def merge_ai_scores(
    default_factors: RiskFactors, ai_factors: dict
) -> RiskFactors:
    """Merge AI-suggested scores into the default factor structure."""
    result = default_factors.model_copy(deep=True)

    ai_impl = {f.get("factor", ""): f for f in ai_factors.get("implementation", [])}
    ai_client = {f.get("factor", ""): f for f in ai_factors.get("client", [])}

    for factor in result.implementation:
        if factor.factor in ai_impl:
            ai_f = ai_impl[factor.factor]
            score = ai_f.get("score", DEFAULT_SCORE)
            if score in ALLOWED_SCORES:
                factor.score = score
            factor.reason = ai_f.get("reason", "")
            factor.evidence_source_ids = ai_f.get("evidence_source_ids", [])

    for factor in result.client:
        if factor.factor in ai_client:
            ai_f = ai_client[factor.factor]
            score = ai_f.get("score", DEFAULT_SCORE)
            if score in ALLOWED_SCORES:
                factor.score = score
            factor.reason = ai_f.get("reason", "")
            factor.evidence_source_ids = ai_f.get("evidence_source_ids", [])

    return result
