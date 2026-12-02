from __future__ import annotations

import json

from agent.history import IncidentHistoryStore


def sample_report(summary: str = "ALB latency increased for checkout") -> dict:
    return {
        "overall_status": "degraded",
        "severity": "medium",
        "incident_detected": True,
        "summary": summary,
        "affected_services": ["ALB", "EC2"],
        "findings": [
            {
                "service": "ALB",
                "severity": "medium",
                "observation": "Target health degraded",
                "evidence": ["Instance i-0123456789abcdef0 had elevated CPU"],
                "likely_cause": "Possible application saturation",
                "confidence": 0.65,
                "recommended_checks": ["Review application logs"],
            }
        ],
        "cross_service_correlations": ["ALB target and EC2 metric correlation"],
        "evidence_gaps": ["No application traces supplied"],
        "recommended_next_steps": ["Review recent deployment"],
        "human_review_required": True,
        "safety_note": "Advisory only",
    }


def test_save_and_search_stores_sanitized_report(tmp_path):
    store = IncidentHistoryStore(tmp_path / "history.sqlite3")
    report = sample_report(
        "ALB latency for i-0123456789abcdef0 from 10.0.0.8; "
        "contact ops@example.com; access_key_id=AKIA1234567890ABCDEF"
    )

    incident_id = store.save(report)
    matches = store.search("ALB latency", limit=5)

    assert incident_id == 1
    assert len(matches) == 1
    serialized = json.dumps(matches[0])
    assert "i-0123456789abcdef0" not in serialized
    assert "10.0.0.8" not in serialized
    assert "ops@example.com" not in serialized
    assert "AKIA1234567890ABCDEF" not in serialized
    assert "[REDACTED_INSTANCE_ID]" in serialized
    assert "evidence" not in matches[0]["report"]["findings"][0]


def test_search_is_parameterized_and_returns_no_match(tmp_path):
    store = IncidentHistoryStore(tmp_path / "history.sqlite3")
    store.save(sample_report())

    assert store.search("' OR 1=1 --") == []
    assert store.search("nonexistent database symptom") == []


def test_recent_history_and_max_record_retention(tmp_path):
    store = IncidentHistoryStore(
        tmp_path / "history.sqlite3",
        max_records=2,
        retention_days=90,
    )
    store.save(sample_report("First ALB event"))
    store.save(sample_report("Second RDS event"))
    store.save(sample_report("Third EC2 event"))

    recent = store.recent(limit=10)
    assert len(recent) == 2
    assert recent[0]["summary"] == "Third EC2 event"
    assert recent[1]["summary"] == "Second RDS event"


def test_invalid_retention_settings_are_rejected(tmp_path):
    try:
        IncidentHistoryStore(tmp_path / "history.sqlite3", retention_days=0)
    except ValueError as exc:
        assert "positive" in str(exc)
    else:
        raise AssertionError("Expected invalid retention settings to fail")
