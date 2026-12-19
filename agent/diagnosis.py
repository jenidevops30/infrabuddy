"""Validated schema for AI-generated infrastructure diagnoses."""

import json
import re
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError


class Diagnosis(BaseModel):
    """Minimum supported contract for a troubleshooting diagnosis."""

    model_config = ConfigDict(extra="allow", strict=True)

    problem_summary: str = Field(min_length=1)
    confidence: float = Field(ge=0.0, le=1.0)
    evidence: list[dict[str, Any]]
    hypotheses: list[dict[str, Any]]
    recommended_steps: list[str]


class DiagnosisValidationError(ValueError):
    """Raised when model output is not valid diagnosis JSON."""


def validate_diagnosis_content(content: str) -> Diagnosis:
    """Parse JSON (optionally fenced) and validate required diagnosis fields."""
    candidate = content.strip()
    fenced = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", candidate, re.DOTALL | re.IGNORECASE)
    if fenced:
        candidate = fenced.group(1).strip()
    try:
        payload = json.loads(candidate)
        return Diagnosis.model_validate(payload)
    except (json.JSONDecodeError, ValidationError, TypeError) as exc:
        raise DiagnosisValidationError(
            "Model response did not satisfy the InfraBuddy diagnosis schema."
        ) from exc
