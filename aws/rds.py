from aws.client import AWSClients


def list_db_instances(clients: AWSClients):
    paginator = clients.rds.get_paginator("describe_db_instances")
    databases = []
    for page in paginator.paginate():
        for db in page.get("DBInstances", []):
            endpoint = db.get("Endpoint", {})
            databases.append(
                {
                    "identifier": db["DBInstanceIdentifier"],
                    "engine": db["Engine"],
                    "engine_version": db["EngineVersion"],
                    "status": db["DBInstanceStatus"],
                    "instance_class": db["DBInstanceClass"],
                    "availability_zone": db.get("AvailabilityZone"),
                    "multi_az": db.get("MultiAZ"),
                    "storage_type": db.get("StorageType"),
                    "allocated_storage_gb": db.get("AllocatedStorage"),
                    "storage_encrypted": db.get("StorageEncrypted"),
                    "endpoint": endpoint.get("Address"),
                    "port": endpoint.get("Port"),
                }
            )
    return databases
