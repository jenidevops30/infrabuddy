from aws.client import AWSClients


def list_auto_scaling_groups(clients: AWSClients):
    paginator = clients.autoscaling.get_paginator("describe_auto_scaling_groups")
    groups = []
    for page in paginator.paginate():
        for group in page.get("AutoScalingGroups", []):
            groups.append(
                {
                    "name": group["AutoScalingGroupName"],
                    "min_size": group["MinSize"],
                    "max_size": group["MaxSize"],
                    "desired_capacity": group["DesiredCapacity"],
                    "instances": [
                        {
                            "id": instance["InstanceId"],
                            "state": instance["LifecycleState"],
                            "health": instance["HealthStatus"],
                        }
                        for instance in group.get("Instances", [])
                    ],
                }
            )
    return groups
