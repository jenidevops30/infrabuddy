from aws.client import AWSClients


def list_volumes(clients: AWSClients):
    paginator = clients.ec2.get_paginator("describe_volumes")
    volumes = []
    for page in paginator.paginate():
        for volume in page.get("Volumes", []):
            attachments = [
                {
                    "instance_id": attachment.get("InstanceId"),
                    "device": attachment.get("Device"),
                    "state": attachment.get("State"),
                }
                for attachment in volume.get("Attachments", [])
            ]
            volumes.append(
                {
                    "id": volume["VolumeId"],
                    "size_gb": volume["Size"],
                    "volume_type": volume["VolumeType"],
                    "state": volume["State"],
                    "iops": volume.get("Iops"),
                    "throughput": volume.get("Throughput"),
                    "attachments": attachments,
                }
            )
    return volumes
