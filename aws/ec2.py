from aws.client import AWSClients


def list_instances(clients: AWSClients):
    paginator = clients.ec2.get_paginator("describe_instances")
    instances = []
    for page in paginator.paginate():
        for reservation in page.get("Reservations", []):
            for instance in reservation.get("Instances", []):
                instances.append(
                    {
                        "id": instance["InstanceId"],
                        "type": instance["InstanceType"],
                        "state": instance["State"]["Name"],
                        "private_ip": instance.get("PrivateIpAddress"),
                        "availability_zone": instance.get("Placement", {}).get("AvailabilityZone"),
                    }
                )
    return instances
