from chatops.core import _filter_evidence


def test_cloudwatch_filter_keeps_all_metric_groups():
    evidence = {
        "region": "us-east-1",
        "infrastructure": {"ec2": [{"id": "i-1"}], "rds": [{"id": "db-1"}]},
        "metrics": {"ec2": [{"cpu": 50}], "rds": [{"cpu": 20}]},
    }
    filtered = _filter_evidence(evidence, "cloudwatch")
    assert filtered["infrastructure"] == {}
    assert filtered["metrics"] == evidence["metrics"]
