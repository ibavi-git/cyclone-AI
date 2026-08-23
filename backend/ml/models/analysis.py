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


class AffectedLocation(BaseModel):
    name: str
    lat: Optional[float] = None
    lng: Optional[float] = None
    distance_km: Optional[float] = None
    impact_level: str = "UNKNOWN"  # LOW | MODERATE | HIGH | EXTREME | UNKNOWN
    basis: str = ""


class ImpactAnalysis(BaseModel):
    impact_level: str = "UNKNOWN"  # LOW | MODERATE | HIGH | EXTREME | UNKNOWN
    locations: list[AffectedLocation] = Field(default_factory=list)
    reasoning: str = ""


class Alert(BaseModel):
    id: str
    severity: str  # ADVISORY | WATCH | WARNING | EMERGENCY
    title: str
    message: str
    affected_area: list[str] = Field(default_factory=list)
    recommended_actions: list[str] = Field(default_factory=list)
    issued_at: str
    confidence: int = Field(ge=0, le=100, default=0)


class TrendPoint(BaseModel):
    label: str  # e.g. timestamp or "T-2", "T-1", "Now", "T+6h (predicted)"
    wind_kph: Optional[float] = None
    risk_score: Optional[int] = None
    is_prediction: bool = False


class PredictedAffectedArea(BaseModel):
    name: str
    lat: Optional[float] = None
    lng: Optional[float] = None
    projected_distance_km: Optional[float] = None
    predicted_impact_level: str = "UNKNOWN"


class MLForecast(BaseModel):
    model_config = {"protected_namespaces": ()}

    source: str  # "ml_model" | "trend_fallback" | "insufficient_data"
    model_name: Optional[str] = None
    model_loaded: bool = False
    horizon_hours: int = 0
    predicted_wind_kph: Optional[float] = None
    predicted_risk_score: Optional[int] = None
    predicted_risk_level: Optional[str] = None
    trend: list[TrendPoint] = Field(default_factory=list)
    predicted_affected_areas: list[PredictedAffectedArea] = Field(default_factory=list)
    narrative: Optional[str] = None
    disclaimer: str = ""
