"""Build source-attributed AWS evidence with explicit partial-collection status."""
from datetime import datetime, timezone
from aws.health import get_health_snapshot
from aws.metrics import get_alb_evidence, get_ec2_evidence, get_ebs_evidence, get_rds_evidence


def build_evidence(clients):
    infrastructure = get_health_snapshot(clients)
    try:
        account_id = clients.session.client("sts", region_name=clients.region).get_caller_identity().get("Account")
    except Exception:
        account_id = None
    metrics = {}
    collection = {"inventory": infrastructure.get("collection", {}), "metrics": {}}
    collectors = {
        "ec2": lambda: get_ec2_evidence(clients, infrastructure["ec2"]),
        "alb": lambda: get_alb_evidence(clients, infrastructure["alb"]),
        "ebs": lambda: get_ebs_evidence(clients, infrastructure["ebs"]),
        "rds": lambda: get_rds_evidence(clients, infrastructure["rds"]),
    }
    for service, collector in collectors.items():
        if infrastructure.get("collection", {}).get(service, {}).get("status") == "FAILED":
            collection["metrics"][service] = {"status": "SKIPPED", "reason": "Inventory collection failed"}
            continue
        try:
            metrics[service] = collector()
            collection["metrics"][service] = {"status": "SUCCESS", "resource_count": len(metrics[service])}
        except Exception as exc:
            metrics[service] = []
            collection["metrics"][service] = {"status": "FAILED", "error_type": type(exc).__name__}

    statuses = [entry["status"] for group in collection.values() for entry in group.values() if isinstance(entry, dict) and "status" in entry]
    collection["overall"] = (
        "SUCCESS" if statuses and all(status == "SUCCESS" for status in statuses)
        else "PARTIAL" if any(status == "SUCCESS" for status in statuses)
        else "FAILED"
    )
    if collection["overall"] == "FAILED":
        raise RuntimeError("All AWS inventory and metric collectors failed; refusing to generate a diagnosis.")

    return {
        "region": infrastructure["region"],
        "collected_at": datetime.now(timezone.utc).isoformat(),
        "provenance": {
            "collector": "infrabuddy.aws",
            "region": infrastructure["region"],
            "account_id": account_id,
            "metric_period_seconds": 300,
            "sources": {
                "inventory": {
                    "ec2": "ec2:DescribeInstances",
                    "alb": "elasticloadbalancing:DescribeLoadBalancers/DescribeTargetGroups/DescribeTargetHealth",
                    "asg": "autoscaling:DescribeAutoScalingGroups",
                    "ebs": "ec2:DescribeVolumes",
                    "rds": "rds:DescribeDBInstances",
                },
                "metrics": {
                    "ec2": "cloudwatch:GetMetricStatistics AWS/EC2",
                    "alb": "cloudwatch:GetMetricStatistics AWS/ApplicationELB",
                    "ebs": "cloudwatch:GetMetricStatistics AWS/EBS",
                    "rds": "cloudwatch:GetMetricStatistics AWS/RDS",
                },
            },
        },
        "collection": collection,
        "infrastructure": {key: value for key, value in infrastructure.items() if key not in ("region", "collection")},
        "metrics": metrics,
    }
