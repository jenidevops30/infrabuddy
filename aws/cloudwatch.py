from datetime import datetime, timedelta, timezone

from aws.client import AWSClients


def _metric_datapoints(response: dict, statistic: str) -> list[dict]:
    """Normalize CloudWatch datapoints to the shared timestamp/value contract."""
    datapoints = sorted(response.get("Datapoints", []), key=lambda point: point["Timestamp"])
    return [
        {"timestamp": point["Timestamp"], "value": round(float(point[statistic]), 2)}
        for point in datapoints
        if statistic in point
    ]


def get_ec2_cpu(clients: AWSClients, instance_id: str, minutes: int = 30):
    end_time = datetime.now(timezone.utc)
    response = clients.cloudwatch.get_metric_statistics(
        Namespace="AWS/EC2",
        MetricName="CPUUtilization",
        Dimensions=[{"Name": "InstanceId", "Value": instance_id}],
        StartTime=end_time - timedelta(minutes=minutes),
        EndTime=end_time,
        Period=300,
        Statistics=["Average"],
    )
    return _metric_datapoints(response, "Average")


def get_alb_metric(
    clients: AWSClients, load_balancer_arn_suffix: str, metric_name: str, minutes: int = 30
):
    end_time = datetime.now(timezone.utc)
    response = clients.cloudwatch.get_metric_statistics(
        Namespace="AWS/ApplicationELB",
        MetricName=metric_name,
        Dimensions=[{"Name": "LoadBalancer", "Value": load_balancer_arn_suffix}],
        StartTime=end_time - timedelta(minutes=minutes),
        EndTime=end_time,
        Period=300,
        Statistics=["Sum"],
    )
    return _metric_datapoints(response, "Sum")


def get_target_group_metric(
    clients: AWSClients,
    load_balancer_arn_suffix: str,
    target_group_arn: str,
    metric_name: str,
    minutes: int = 30,
    statistic: str | None = None,
):
    end_time = datetime.now(timezone.utc)
    if statistic is None:
        statistic = "Sum" if metric_name.endswith("_Count") else "Average"
    target_group_suffix = target_group_arn.split("targetgroup/")[-1]
    response = clients.cloudwatch.get_metric_statistics(
        Namespace="AWS/ApplicationELB",
        MetricName=metric_name,
        Dimensions=[
            {"Name": "LoadBalancer", "Value": load_balancer_arn_suffix},
            {"Name": "TargetGroup", "Value": target_group_suffix},
        ],
        StartTime=end_time - timedelta(minutes=minutes),
        EndTime=end_time,
        Period=300,
        Statistics=[statistic],
    )
    return _metric_datapoints(response, statistic)


def get_rds_metric(
    clients: AWSClients, db_instance_identifier: str, metric_name: str, minutes: int = 30
):
    end_time = datetime.now(timezone.utc)
    response = clients.cloudwatch.get_metric_statistics(
        Namespace="AWS/RDS",
        MetricName=metric_name,
        Dimensions=[{"Name": "DBInstanceIdentifier", "Value": db_instance_identifier}],
        StartTime=end_time - timedelta(minutes=minutes),
        EndTime=end_time,
        Period=300,
        Statistics=["Average"],
    )
    return _metric_datapoints(response, "Average")


def get_ebs_metric(
    clients: AWSClients, volume_id: str, metric_name: str, minutes: int = 30
):
    end_time = datetime.now(timezone.utc)
    # EBS byte counters are additive over the period; queue length is a gauge.
    statistic = "Sum" if metric_name in {"VolumeReadBytes", "VolumeWriteBytes"} else "Average"
    response = clients.cloudwatch.get_metric_statistics(
        Namespace="AWS/EBS",
        MetricName=metric_name,
        Dimensions=[{"Name": "VolumeId", "Value": volume_id}],
        StartTime=end_time - timedelta(minutes=minutes),
        EndTime=end_time,
        Period=300,
        Statistics=[statistic],
    )
    return _metric_datapoints(response, statistic)


def bytes_to_gb(value: float) -> float:
    return round(value / (1024 ** 3), 2)
