"""Strands-based, read-only AWS troubleshooting agent.

This adapter reuses InfraBuddy's existing boto3 collectors. It does not
replace the legacy LLM pipeline and it does not expose mutating AWS tools.
"""

from __future__ import annotations

import json
from typing import Any

import boto3

from aws.alb import get_target_groups, get_target_health, list_load_balancers
from aws.cloudwatch import get_ec2_cpu, get_rds_metric
from aws.ec2 import list_instances
from aws.health import get_health_snapshot
from aws.rds import list_db_instances


SYSTEM_PROMPT = """You are InfraBuddy, an AWS infrastructure troubleshooting assistant.

Use the available read-only tools to gather current evidence before diagnosing.
Base every finding on tool output. Clearly separate observed facts from
hypotheses, state when evidence is missing, and recommend the next safe
investigation step. Never claim that an action was performed. Never attempt
to modify AWS resources, change configuration, restart services, or expose
credentials or secrets. Do not ask the user to paste credentials.
"""


def create_strands_agent(
    clients: Any,
    *,
    model_id: str = "amazon.nova-pro-v1:0",
    region: str = "us-east-1",
    profile: str | None = None,
) -> Any:
    """Create a Strands Agent using existing InfraBuddy AWS collectors.

    Strands is imported lazily so the legacy InfraBuddy CLI and provider
    abstraction remain usable independently of this integration.
    """
    try:
        from strands import Agent, tool
        from strands.models import BedrockModel
    except ImportError as exc:
        raise RuntimeError(
            "Strands is not installed. Install project dependencies with "
            "`uv sync` or `pip install -e .`."
        ) from exc

    session = boto3.Session(profile_name=profile, region_name=region)
    model = BedrockModel(
        model_id=model_id,
        boto_session=session,
        temperature=0.2,
        max_tokens=4096,
    )

    @tool
    def get_infrastructure_snapshot() -> str:
        """Collect a read-only overview of EC2, ALB target health, ASG, EBS and RDS.

        Use this first for broad AWS environment health and infrastructure
        troubleshooting questions. The snapshot is collected from the
        configured AWS region using InfraBuddy's existing collectors.
        """
        snapshot = get_health_snapshot(clients)
        return json.dumps(snapshot, indent=2, default=str)

    @tool
    def get_ec2_cpu_metrics(instance_id: str, minutes: int = 30) -> str:
        """Get recent CloudWatch CPUUtilization datapoints for an EC2 instance.

        Args:
            instance_id: EC2 instance ID, such as i-0123456789abcdef0.
            minutes: Lookback window in minutes (1 to 360).
        """
        if not 1 <= minutes <= 360:
            raise ValueError("minutes must be between 1 and 360")
        instances = list_instances(clients)
        if not any(item["id"] == instance_id for item in instances):
            return json.dumps({"error": "Instance not found in configured region"})
        datapoints = get_ec2_cpu(clients, instance_id, minutes=minutes)
        return json.dumps(
            {"instance_id": instance_id, "minutes": minutes, "datapoints": datapoints},
            indent=2,
            default=str,
        )

    @tool
    def get_rds_metrics(db_instance_identifier: str, minutes: int = 30) -> str:
        """Get CPU, database connection and free-storage metrics for an RDS instance.

        Args:
            db_instance_identifier: Exact RDS DB instance identifier.
            minutes: Lookback window in minutes (1 to 360).
        """
        if not 1 <= minutes <= 360:
            raise ValueError("minutes must be between 1 and 360")
        databases = list_db_instances(clients)
        if not any(db["identifier"] == db_instance_identifier for db in databases):
            return json.dumps({"error": "RDS instance not found in configured region"})

        metrics = {}
        for metric_name in (
            "CPUUtilization",
            "DatabaseConnections",
            "FreeStorageSpace",
        ):
            metrics[metric_name] = get_rds_metric(
                clients,
                db_instance_identifier,
                metric_name,
                minutes=minutes,
            )
        return json.dumps(
            {
                "db_instance_identifier": db_instance_identifier,
                "minutes": minutes,
                "metrics": metrics,
            },
            indent=2,
            default=str,
        )

    @tool
    def get_load_balancer_target_health(load_balancer_name: str) -> str:
        """Get target-group membership and target health for an Application Load Balancer.

        Args:
            load_balancer_name: Exact load balancer name in the configured region.
        """
        load_balancer = next(
            (
                item
                for item in list_load_balancers(clients)
                if item["name"] == load_balancer_name
            ),
            None,
        )
        if load_balancer is None:
            return json.dumps({"error": "Load balancer not found in configured region"})

        target_groups = get_target_groups(clients, load_balancer["arn"])
        result = []
        for target_group in target_groups:
            result.append(
                {
                    "target_group_arn": target_group["TargetGroupArn"],
                    "target_group_name": target_group["TargetGroupName"],
                    "targets": get_target_health(
                        clients,
                        target_group["TargetGroupArn"],
                    ),
                }
            )
        return json.dumps(
            {
                "load_balancer": load_balancer_name,
                "state": load_balancer["state"],
                "target_groups": result,
            },
            indent=2,
            default=str,
        )

    return Agent(
        model=model,
        tools=[
            get_infrastructure_snapshot,
            get_ec2_cpu_metrics,
            get_rds_metrics,
            get_load_balancer_target_health,
        ],
        system_prompt=SYSTEM_PROMPT,
        callback_handler=None,
    )
