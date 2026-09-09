from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


Scenario = Literal[
    "normal",
    "bearing",
    "overload",
    "voltage",
    "pressure",
    "comm",
    "sync",
]


class InjectRequest(BaseModel):
    asset_id: str
    scenario: Scenario


class FeedbackRequest(BaseModel):
    asset_id: str
    alarm_id: str | None = None
    action: str
    note: str = ""


class ChatRequest(BaseModel):
    asset_id: str
    question: str = Field(min_length=1, max_length=1000)
    language: str = Field(default="auto", max_length=32)


class TransferRequest(BaseModel):
    source_asset: str
    target_asset: str


class TTSRequest(BaseModel):
    text: str = Field(min_length=1, max_length=3000)
    language: str = Field(default="en-US", max_length=32)
    style: Literal[
        "normal",
        "critical",
    ] = "normal"


class ChatResponse(BaseModel):
    mode: str
    answer: str
    language: str = "en-US"
    focus_component: str | None = None
    focus_sensors: list[str] = Field(default_factory=list)
    panel: Literal[
        "digital_twin",
        "sensors",
        "alarms",
        "learning",
        "general",
    ] = "general"
    severity: Literal[
        "normal",
        "warning",
        "degraded",
        "critical",
        "unknown",
    ] = "unknown"
