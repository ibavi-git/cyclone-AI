from __future__ import annotations

from typing import Optional

from pydantic import BaseModel


class AlertResponse(BaseModel):
    active: bool
    severity: Optional[str] = None
    title: Optional[str] = None
    message: Optional[str] = None
    affected_area: list[str] = []
    recommended_actions: list[str] = []
    generated_at: str
