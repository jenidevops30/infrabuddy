"""Validated incident report schemas returned by the Strands agent."""

from __future__ import annotations

from typing import Literal


from pydantic import BaseModel, Field


Severity = Literal["critical", "high", "medium", "low", "informational", "unknown"]


class IncidentFinding(BaseModel):
    """One evidence-backed finding from an AWS troubleshooting investigation."""

    service: str = Field(description="AWS service or application layer affected")
    severity: Severity = Field(description="Severity supported by the evidence")
    observation: str = Field(description="What was directly observed in tool output")
    evidence: list[str] = Field(
        description="Specific metric values, resource states, or tool observations"
    )
    likely_cause: str = Field(
        description="A hypothesis; explicitly say when the cause is not established"
    )
    confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Confidence in this finding from 0.0 to 1.0",
    )
    recommended_checks: list[str] = Field(
        description="Safe next investigation steps; do not claim they were executed"
    )


class IncidentReport(BaseModel):
    """Structured, evidence-grounded report for one troubleshooting request."""

    overall_status: Literal["healthy", "degraded", "critical", "unknown"] = Field(
        description="Overall observed state of the investigated application path"
    )
    severity: Severity = Field(description="Highest severity justified by evidence")
    incident_detected: bool = Field(
        description="True only when the supplied evidence supports an incident"
    )
    summary: str = Field(description="Concise operational summary")
    affected_services: list[str] = Field(
        description="AWS services or application components implicated by evidence"
    )
    findings: list[IncidentFinding] = Field(
        description="Evidence-backed findings; empty when none are supported"
    )
    cross_service_correlations: list[str] = Field(
        description="Correlations across ALB, EC2, and RDS; state when none are proven"
    )
    evidence_gaps: list[str] = Field(
        description="Missing metrics, telemetry, or context that limit diagnosis"
    )
    recommended_next_steps: list[str] = Field(
        description="Prioritized, non-destructive investigation steps"
    )
    human_review_required: bool = Field(
        description="Whether an operator should review before taking action"
    )
    safety_note: str = Field(
        description="Clarify that recommendations are advisory and no changes were made"
    )
