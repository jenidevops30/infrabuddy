from unittest.mock import Mock

import pytest

from aws.cloudwatch import get_ebs_metric, get_target_group_metric
from aws.metrics import get_alb_evidence, get_ebs_evidence


def test_target_group_count_metrics_use_sum_statistic():
    clients = Mock()
    clients.cloudwatch.get_metric_statistics.return_value = {"Datapoints": []}

    get_target_group_metric(
        clients,
        "app/lb/123",
        "targetgroup/tg/456",
        "HTTPCode_Target_5XX_Count",
    )

    assert clients.cloudwatch.get_metric_statistics.call_args.kwargs["Statistics"] == ["Sum"]


def test_target_group_gauge_metrics_use_average_statistic():
    clients = Mock()
    clients.cloudwatch.get_metric_statistics.return_value = {"Datapoints": []}

    get_target_group_metric(
        clients,
        "app/lb/123",
        "targetgroup/tg/456",
        "TargetResponseTime",
    )

    assert clients.cloudwatch.get_metric_statistics.call_args.kwargs["Statistics"] == ["Average"]


@pytest.mark.parametrize(
    ("metric_name", "expected_statistic"),
    [
        ("VolumeReadBytes", "Sum"),
        ("VolumeWriteBytes", "Sum"),
        ("VolumeQueueLength", "Average"),
    ],
)
def test_ebs_metric_uses_semantically_correct_statistic(metric_name, expected_statistic):
    clients = Mock()
    clients.cloudwatch.get_metric_statistics.return_value = {"Datapoints": []}

    get_ebs_metric(clients, "vol-123", metric_name)

    assert clients.cloudwatch.get_metric_statistics.call_args.kwargs["Statistics"] == [
        expected_statistic
    ]


def test_alb_evidence_collects_load_balancer_and_target_group_metrics(monkeypatch):
    import aws.metrics as metrics

    monkeypatch.setattr(metrics, "get_alb_metric", lambda *args: [{"timestamp": "t", "value": 3}])
    monkeypatch.setattr(metrics, "get_target_group_metric", lambda *args: [{"timestamp": "t", "value": 2}])
    result = get_alb_evidence(
        Mock(),
        [{
            "name": "public", "state": "active", "type": "application", "arn_suffix": "app/public/123",
            "target_groups": [{
                "name": "web",
                "arn": "arn:aws:elasticloadbalancing:region:account:targetgroup/web/123",
            }],
        }],
    )
    assert result[0]["request_count_30m"]["latest"] == 3
    assert result[0]["target_groups"][0]["TargetResponseTime_30m"]["latest"] == 2


def test_ebs_evidence_collects_volume_metrics(monkeypatch):
    import aws.metrics as metrics

    monkeypatch.setattr(metrics, "get_ebs_metric", lambda *args: [{"timestamp": "t", "value": 7}])
    result = get_ebs_evidence(
        Mock(),
        [{"id": "vol-123", "size_gb": 20, "volume_type": "gp3", "state": "in-use"}],
    )
    assert result[0]["metrics_30m"]["VolumeReadBytes"]["latest"] == 7
    assert result[0]["metrics_30m"]["VolumeWriteBytes"]["latest"] == 7
