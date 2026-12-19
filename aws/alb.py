from aws.client import AWSClients


def list_load_balancers(clients: AWSClients):
    paginator = clients.elbv2.get_paginator("describe_load_balancers")
    load_balancers = []
    for page in paginator.paginate():
        for lb in page.get("LoadBalancers", []):
            arn = lb["LoadBalancerArn"]
            load_balancers.append(
                {
                    "name": lb["LoadBalancerName"],
                    "arn": arn,
                    "arn_suffix": arn.split("loadbalancer/")[1],
                    "dns_name": lb["DNSName"],
                    "state": lb["State"]["Code"],
                    "type": lb["Type"],
                }
            )
    return load_balancers


def get_target_groups(clients: AWSClients, load_balancer_arn: str):
    paginator = clients.elbv2.get_paginator("describe_target_groups")
    groups = []
    for page in paginator.paginate(LoadBalancerArn=load_balancer_arn):
        groups.extend(page.get("TargetGroups", []))
    return groups


def get_target_health(clients: AWSClients, target_group_arn: str):
    response = clients.elbv2.describe_target_health(TargetGroupArn=target_group_arn)
    targets = []
    for target in response.get("TargetHealthDescriptions", []):
        targets.append(
            {
                "target_id": target["Target"]["Id"],
                "port": target["Target"].get("Port"),
                "state": target["TargetHealth"]["State"],
                "reason": target["TargetHealth"].get("Reason"),
                "description": target["TargetHealth"].get("Description"),
            }
        )
    return targets
