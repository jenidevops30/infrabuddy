"""AWS inventory snapshot collection with independent failure boundaries."""

from aws.client import AWSClients
from aws.ec2 import list_instances
from aws.alb import list_load_balancers, get_target_groups, get_target_health
from aws.asg import list_auto_scaling_groups
from aws.ebs import list_volumes
from aws.rds import list_db_instances


def get_health_snapshot(clients: AWSClients):
    """Collect each service independently and preserve partial results."""
    snapshot = {
        "region": clients.region,
        "ec2": [],
        "alb": [],
        "asg": [],
        "ebs": [],
        "rds": [],
        "collection": {},
    }

    collectors = {
        "ec2": lambda: list_instances(clients),
        "asg": lambda: list_auto_scaling_groups(clients),
        "ebs": lambda: list_volumes(clients),
        "rds": lambda: list_db_instances(clients),
        "alb": lambda: _collect_albs(clients),
    }
    for service, collector in collectors.items():
        try:
            snapshot[service] = collector()
            snapshot["collection"][service] = {
                "status": "SUCCESS",
                "resource_count": len(snapshot[service]),
            }
        except Exception as exc:
            snapshot["collection"][service] = {
                "status": "FAILED",
                "resource_count": 0,
                "error_type": type(exc).__name__,
            }
    statuses = [item["status"] for item in snapshot["collection"].values()]
    snapshot["collection"]["overall"] = (
        "SUCCESS" if all(s == "SUCCESS" for s in statuses)
        else "PARTIAL" if any(s == "SUCCESS" for s in statuses)
        else "FAILED"
    )
    return snapshot


def _collect_albs(clients: AWSClients):
    result = []
    for lb in list_load_balancers(clients):
        lb_data = {
            "name": lb["name"],
            "arn": lb["arn"],
            "arn_suffix": lb["arn_suffix"],
            "state": lb["state"],
            "type": lb["type"],
            "target_groups": [],
        }
        for tg in get_target_groups(clients, lb["arn"]):
            targets = get_target_health(clients, tg["TargetGroupArn"])
            lb_data["target_groups"].append(
                {
                    "name": tg["TargetGroupName"],
                    "arn": tg["TargetGroupArn"],
                    "targets": targets,
                }
            )
        result.append(lb_data)
    return result
