"""Local, privacy-conscious storage for sanitized incident summaries."""

from __future__ import annotations

import json
import os
import re
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

_DEFAULT_DB = Path.home() / ".local" / "share" / "infrabuddy" / "incidents.sqlite3"
_RESOURCE_PATTERNS = (
    (re.compile(r"\barn:[^\s,;]+", re.IGNORECASE), "[REDACTED_ARN]"),
    (re.compile(r"\bi-[0-9a-f]{8,17}\b", re.IGNORECASE), "[REDACTED_INSTANCE_ID]"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "[REDACTED_ACCESS_KEY]"),
    (re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"), "[REDACTED_IP]"),
    (
        re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE),
        "[REDACTED_EMAIL]",
    ),
    (
        re.compile(
            r"(?i)\b(access[_-]?key|secret[_-]?key|password|token|authorization)"
            r"\s*[:=]\s*[^\s,;]+"
        ),
        r"\1=[REDACTED]",
    ),
)


def sanitize_text(value: str) -> str:
    """Remove common identifiers and credential-shaped values from free text."""
    for pattern, replacement in _RESOURCE_PATTERNS:
        value = pattern.sub(replacement, value)
    return value[:4000]


def _sanitize(value: Any) -> Any:
    if isinstance(value, str):
        return sanitize_text(value)
    if isinstance(value, list):
        return [_sanitize(item) for item in value]
    if isinstance(value, dict):
        return {str(key): _sanitize(item) for key, item in value.items()}
    return value


def _history_payload(report: Any) -> dict[str, Any]:
    """Keep only high-level diagnostic context; omit raw evidence and tool output."""
    payload = report.model_dump(mode="json") if hasattr(report, "model_dump") else report
    if not isinstance(payload, dict):
        raise TypeError("report must be a mapping or a Pydantic model")

    findings = []
    for finding in payload.get("findings", []):
        if isinstance(finding, dict):
            findings.append(
                {
                    "service": finding.get("service", "unknown"),
                    "severity": finding.get("severity", "unknown"),
                    "likely_cause": finding.get("likely_cause", ""),
                }
            )

    compact = {
        "overall_status": payload.get("overall_status", "unknown"),
        "severity": payload.get("severity", "unknown"),
        "summary": payload.get("summary", ""),
        "affected_services": payload.get("affected_services", []),
        "findings": findings,
        "evidence_gaps": payload.get("evidence_gaps", []),
    }
    return _sanitize(compact)


class IncidentHistoryStore:
    """SQLite repository for explicitly opted-in, sanitized incident summaries."""

    def __init__(
        self,
        database_path: str | Path | None = None,
        *,
        retention_days: int = 90,
        max_records: int = 200,
    ) -> None:
        if retention_days < 1 or max_records < 1:
            raise ValueError("retention_days and max_records must be positive")
        configured_path = os.getenv("INFRABUDDY_HISTORY_DB")
        self.path = Path(database_path or configured_path or _DEFAULT_DB).expanduser()
        self.retention_days = retention_days
        self.max_records = max_records
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        try:
            os.chmod(self.path.parent, 0o700)
        except OSError:
            pass
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=5)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA journal_mode=WAL")
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS incidents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    overall_status TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    report_json TEXT NOT NULL,
                    search_text TEXT NOT NULL
                )
                """
            )
        try:
            os.chmod(self.path, 0o600)
        except OSError:
            pass

    def save(self, report: Any) -> int:
        """Persist a compact, sanitized report without raw evidence or tool output."""
        safe_payload = _history_payload(report)
        encoded = json.dumps(safe_payload, sort_keys=True)
        searchable = " ".join(
            str(safe_payload.get(key, ""))
            for key in (
                "summary",
                "affected_services",
                "findings",
                "evidence_gaps",
            )
        ).lower()
        created_at = datetime.now(UTC).isoformat()
        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO incidents
                    (created_at, overall_status, severity, summary, report_json, search_text)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    created_at,
                    str(safe_payload["overall_status"]),
                    str(safe_payload["severity"]),
                    str(safe_payload["summary"]),
                    encoded,
                    searchable,
                ),
            )
            cutoff = (datetime.now(UTC) - timedelta(days=self.retention_days)).isoformat()
            connection.execute("DELETE FROM incidents WHERE created_at < ?", (cutoff,))
            connection.execute(
                """
                DELETE FROM incidents WHERE id NOT IN (
                    SELECT id FROM incidents ORDER BY id DESC LIMIT ?
                )
                """,
                (self.max_records,),
            )
            incident_id = int(cursor.lastrowid)
        try:
            os.chmod(self.path, 0o600)
        except OSError:
            pass
        return incident_id

    def search(self, query: str, *, limit: int = 5) -> list[dict[str, Any]]:
        """Return a small set of sanitized prior reports matching query terms."""
        terms = re.findall(r"[a-zA-Z0-9_-]{3,}", query.lower())[:8]
        if not terms:
            return []
        clauses = " OR ".join("search_text LIKE ?" for _ in terms)
        parameters = [f"%{sanitize_text(term).lower()}%" for term in terms]
        with self._connect() as connection:
            rows = connection.execute(
                f"""
                SELECT id, created_at, overall_status, severity, summary, report_json
                FROM incidents WHERE {clauses}
                ORDER BY id DESC LIMIT ?
                """,
                (*parameters, max(1, min(limit, 10))),
            ).fetchall()
        return [
            {
                "incident_id": row["id"],
                "created_at": row["created_at"],
                "overall_status": row["overall_status"],
                "severity": row["severity"],
                "summary": row["summary"],
                "report": json.loads(row["report_json"]),
            }
            for row in rows
        ]

    def recent(self, *, limit: int = 5) -> list[dict[str, Any]]:
        """Return recent sanitized incident summaries."""
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id, created_at, overall_status, severity, summary
                FROM incidents ORDER BY id DESC LIMIT ?
                """,
                (max(1, min(limit, 20)),),
            ).fetchall()
        return [dict(row) for row in rows]
