from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class CycloneAnalysis(BaseModel):
    summary: str
    intensity: Optional[str] = None
    trend: Optional[str] = None
    movement: Optional[str] = None
    forecast_summary: Optional[str] = None
    confidence: int = Field(ge=0, le=100, default=0)


class RiskAnalysis(BaseModel):
    risk_score: int = Field(ge=0, le=100)
    risk_level: str  # LOW | MODERATE | HIGH | EXTREME
    factors: list[str] = Field(default_factory=list)
    affected_regions: list[str] = Field(default_factory=list)
    reasoning: str = ""
    category: str | None = None
    confidence: float | None = None
    source: str = "deterministic"
    missing_features: list[str] = Field(default_factory=list)


class WarningOutput(BaseModel):
    severity: str
    title: str
    message: str
    affected_area: list[str] = Field(default_factory=list)
    recommended_actions: list[str] = Field(default_factory=list)
    confidence: int = Field(ge=0, le=100, default=0)


class ResponseAction(BaseModel):
    priority: int
    action: str
    reason: str


class ResponsePlan(BaseModel):
    priority: str  # LOW | MEDIUM | HIGH | CRITICAL
    actions: list[ResponseAction] = Field(default_factory=list)
    resources: list[str] = Field(default_factory=list)
    monitoring_points: list[str] = Field(default_factory=list)


class CycloneIntelligenceResult(BaseModel):
    cyclone: dict
    analysis: CycloneAnalysis
    risk: RiskAnalysis
    warning: WarningOutput
    response_plan: ResponsePlan
