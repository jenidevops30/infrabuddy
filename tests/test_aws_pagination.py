from unittest.mock import Mock

from aws.alb import get_target_groups, list_load_balancers
from aws.asg import list_auto_scaling_groups
from aws.ec2 import list_instances
from aws.ebs import list_volumes
from aws.rds import list_db_instances


def _client_with_pages(service, operation, pages):
    client = Mock()
    paginator = Mock()
    paginator.paginate.return_value = pages
    getattr(client, service).get_paginator.return_value = paginator
    return client


def test_ec2_instances_are_collected_across_pages():
    clients = _client_with_pages(
        "ec2",
        "describe_instances",
        [
            {"Reservations": [{"Instances": [{"InstanceId": "i-1", "InstanceType": "t3.micro", "State": {"Name": "running"}}]}]},
            {"Reservations": [{"Instances": [{"InstanceId": "i-2", "InstanceType": "t3.small", "State": {"Name": "stopped"}}]}]},
        ],
    )
    assert [item["id"] for item in list_instances(clients)] == ["i-1", "i-2"]


def test_alb_and_target_groups_are_collected_across_pages():
    clients = _client_with_pages(
        "elbv2",
        "describe_load_balancers",
        [
            {"LoadBalancers": [{"LoadBalancerName": "lb-1", "LoadBalancerArn": "arn:aws:elasticloadbalancing:region:acct:loadbalancer/app/lb-1/abc", "DNSName": "one.example", "State": {"Code": "active"}, "Type": "application"}]},
            {"LoadBalancers": [{"LoadBalancerName": "lb-2", "LoadBalancerArn": "arn:aws:elasticloadbalancing:region:acct:loadbalancer/app/lb-2/def", "DNSName": "two.example", "State": {"Code": "active"}, "Type": "application"}]},
        ],
    )
    assert len(list_load_balancers(clients)) == 2

    paginator = Mock()
    paginator.paginate.return_value = [{"TargetGroups": [{"TargetGroupName": "tg-1"}]}, {"TargetGroups": [{"TargetGroupName": "tg-2"}]}]
    clients.elbv2.get_paginator.return_value = paginator
    assert [x["TargetGroupName"] for x in get_target_groups(clients, "lb-arn")] == ["tg-1", "tg-2"]


def test_asg_groups_are_collected_across_pages():
    clients = _client_with_pages(
        "autoscaling",
        "describe_auto_scaling_groups",
        [
            {"AutoScalingGroups": [{"AutoScalingGroupName": "asg-1", "MinSize": 1, "MaxSize": 2, "DesiredCapacity": 1}]},
            {"AutoScalingGroups": [{"AutoScalingGroupName": "asg-2", "MinSize": 1, "MaxSize": 3, "DesiredCapacity": 2}]},
        ],
    )
    assert [x["name"] for x in list_auto_scaling_groups(clients)] == ["asg-1", "asg-2"]


def test_ebs_volumes_are_collected_across_pages():
    clients = _client_with_pages(
        "ec2",
        "describe_volumes",
        [
            {"Volumes": [{"VolumeId": "vol-1", "Size": 8, "VolumeType": "gp3", "State": "in-use"}]},
            {"Volumes": [{"VolumeId": "vol-2", "Size": 16, "VolumeType": "gp3", "State": "available"}]},
        ],
    )
    assert [x["id"] for x in list_volumes(clients)] == ["vol-1", "vol-2"]


def test_rds_instances_are_collected_across_pages():
    clients = _client_with_pages(
        "rds",
        "describe_db_instances",
        [
            {"DBInstances": [{"DBInstanceIdentifier": "db-1", "Engine": "postgres", "EngineVersion": "16", "DBInstanceStatus": "available", "DBInstanceClass": "db.t3.micro"}]},
            {"DBInstances": [{"DBInstanceIdentifier": "db-2", "Engine": "mysql", "EngineVersion": "8", "DBInstanceStatus": "available", "DBInstanceClass": "db.t3.small"}]},
        ],
    )
    assert [x["identifier"] for x in list_db_instances(clients)] == ["db-1", "db-2"]
