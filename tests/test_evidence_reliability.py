from unittest.mock import Mock

import pytest

import agent.evidence as evidence_module
from aws.health import get_health_snapshot


def test_health_snapshot_keeps_successful_collectors_when_one_fails(monkeypatch):
    import aws.health as health

    monkeypatch.setattr(health, "list_instances", lambda clients: [{"id": "i-1"}])
    monkeypatch.setattr(health, "list_auto_scaling_groups", lambda clients: [])
    monkeypatch.setattr(health, "list_volumes", lambda clients: (_ for _ in ()).throw(PermissionError()))
    monkeypatch.setattr(health, "list_db_instances", lambda clients: [])
    monkeypatch.setattr(health, "_collect_albs", lambda clients: [])

    result = get_health_snapshot(Mock(region="us-east-1"))

    assert result["ec2"] == [{"id": "i-1"}]
    assert result["collection"]["ebs"]["status"] == "FAILED"
    assert result["collection"]["ec2"]["status"] == "SUCCESS"
    assert result["collection"]["overall"] == "PARTIAL"


def test_evidence_includes_collection_time_and_source_provenance(monkeypatch):
    snapshot = {
        "region": "us-east-1",
        "ec2": [], "alb": [], "ebs": [], "rds": [], "asg": [],
        "collection": {
            "ec2": {"status": "SUCCESS"}, "alb": {"status": "SUCCESS"},
            "ebs": {"status": "SUCCESS"}, "rds": {"status": "SUCCESS"},
            "asg": {"status": "SUCCESS"}, "overall": "SUCCESS",
        },
    }
    monkeypatch.setattr(evidence_module, "get_health_snapshot", lambda clients: snapshot)
    monkeypatch.setattr(evidence_module, "get_ec2_evidence", lambda *args: [])
    monkeypatch.setattr(evidence_module, "get_alb_evidence", lambda *args: [])
    monkeypatch.setattr(evidence_module, "get_ebs_evidence", lambda *args: [])
    monkeypatch.setattr(evidence_module, "get_rds_evidence", lambda *args: [])

    clients = Mock()
    clients.session.client.return_value.get_caller_identity.return_value = {"Account": "123456789012"}
    result = evidence_module.build_evidence(clients)

    assert result["collected_at"]
    assert result["provenance"]["account_id"] == "123456789012"
    assert result["provenance"]["metric_period_seconds"] == 300
    assert result["provenance"]["sources"]["inventory"]["ec2"] == "ec2:DescribeInstances"
    assert result["collection"]["overall"] == "SUCCESS"


def test_evidence_refuses_diagnosis_when_every_collector_fails(monkeypatch):
    snapshot = {
        "region": "us-east-1",
        "ec2": [], "alb": [], "ebs": [], "rds": [], "asg": [],
        "collection": {
            "ec2": {"status": "FAILED"}, "alb": {"status": "FAILED"},
            "ebs": {"status": "FAILED"}, "rds": {"status": "FAILED"},
            "asg": {"status": "FAILED"}, "overall": "FAILED",
        },
    }
    monkeypatch.setattr(evidence_module, "get_health_snapshot", lambda clients: snapshot)

    with pytest.raises(RuntimeError, match="All AWS inventory and metric collectors failed"):
        evidence_module.build_evidence(Mock())
