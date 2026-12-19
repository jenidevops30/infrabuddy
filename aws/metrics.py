"""CloudWatch evidence aggregation for supported AWS resource types."""

from statistics import mean

from aws.cloudwatch import (
    get_alb_metric,
    get_ec2_cpu,
    get_ebs_metric,
    get_rds_metric,
    get_target_group_metric,
)


def summarize_metric(datapoints: list[dict]) -> dict:
    """Summarize normalized CloudWatch datapoints (timestamp/value)."""
    if not datapoints:
        return {"count": 0, "average": None, "minimum": None, "maximum": None, "latest": None}
    values = [float(point["value"]) for point in datapoints]
    return {
        "count": len(values),
        "average": round(mean(values), 2),
        "minimum": round(min(values), 2),
        "maximum": round(max(values), 2),
        "latest": values[-1],
    }


def get_ec2_evidence(clients, instances):
    evidence = []
    for instance in instances:
        item = {
            "instance_id": instance["id"],
            "state": instance["state"],
            "instance_type": instance["type"],
        }
        if instance["state"] == "running":
            item["cpu_30m"] = summarize_metric(get_ec2_cpu(clients, instance["id"], minutes=30))
        evidence.append(item)
    return evidence


def get_rds_evidence(clients, databases):
    evidence = []
    for db in databases:
        identifier = db["identifier"]
        evidence.append(
            {
                "identifier": identifier,
                "status": db["status"],
                "engine": db["engine"],
                "instance_class": db["instance_class"],
                "multi_az": db["multi_az"],
                "cpu_30m": summarize_metric(get_rds_metric(clients, identifier, "CPUUtilization")),
                "connections_30m": summarize_metric(get_rds_metric(clients, identifier, "DatabaseConnections")),
                "free_storage_bytes_30m": summarize_metric(get_rds_metric(clients, identifier, "FreeStorageSpace")),
            }
        )
    return evidence


def get_alb_evidence(clients, load_balancers):
    evidence = []
    for lb in load_balancers:
        suffix = lb.get("arn_suffix")
        if not suffix:
            continue
        item = {
            "name": lb["name"],
            "state": lb["state"],
            "type": lb["type"],
            "request_count_30m": summarize_metric(
                get_alb_metric(clients, suffix, "RequestCount")
            ),
            "elb_5xx_30m": summarize_metric(
                get_alb_metric(clients, suffix, "HTTPCode_ELB_5XX_Count")
            ),
            "target_groups": [],
        }
        for target_group in lb.get("target_groups", []):
            arn = target_group.get("arn")
            target = {"name": target_group["name"]}
            if arn:
                target["response_time_30m"] = summarize_metric(
                    get_target_group_metric(clients, suffix, arn, "TargetResponseTime")
                )
                target["healthy_hosts_30m"] = summarize_metric(
                    get_target_group_metric(clients, suffix, arn, "HealthyHostCount")
                )
                target["target_5xx_30m"] = summarize_metric(
                    get_target_group_metric(clients, suffix, arn, "HTTPCode_Target_5XX_Count")
                )
            item["target_groups"].append(target)
        evidence.append(item)
    return evidence


def get_ebs_evidence(clients, volumes):
    evidence = []
    metric_names = ("VolumeReadBytes", "VolumeWriteBytes", "VolumeQueueLength")
    for volume in volumes:
        item = {
            "volume_id": volume["id"],
            "size_gb": volume["size_gb"],
            "volume_type": volume["volume_type"],
            "state": volume["state"],
            "metrics_30m": {},
        }
        for metric_name in metric_names:
            item["metrics_30m"][metric_name] = summarize_metric(
                get_ebs_metric(clients, volume["id"], metric_name)
            )
        evidence.append(item)
    return evidence
