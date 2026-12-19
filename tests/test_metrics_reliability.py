from datetime import datetime, timezone
from unittest.mock import Mock

from aws.cloudwatch import get_ec2_cpu
from aws.metrics import summarize_metric


def test_ec2_cloudwatch_datapoints_use_value_contract():
    timestamp = datetime(2026, 1, 1, tzinfo=timezone.utc)
    clients = Mock()
    clients.cloudwatch.get_metric_statistics.return_value = {
        "Datapoints": [{"Timestamp": timestamp, "Average": 73.456}]
    }

    datapoints = get_ec2_cpu(clients, "i-0123456789abcdef0")

    assert datapoints == [{"timestamp": timestamp, "value": 73.46}]
    assert summarize_metric(datapoints)["average"] == 73.46


def test_metric_summary_handles_empty_datapoints():
    assert summarize_metric([]) == {
        "count": 0,
        "average": None,
        "minimum": None,
        "maximum": None,
        "latest": None,
    }


def test_metric_summary_orders_latest_by_input_order():
    points = [
        {"timestamp": "2026-01-01T00:00:00Z", "value": 10},
        {"timestamp": "2026-01-01T00:05:00Z", "value": 20},
    ]
    summary = summarize_metric(points)
    assert summary["average"] == 15
    assert summary["latest"] == 20
