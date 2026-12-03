"""Strands-based, read-only AWS troubleshooting agent.

The Strands agent reuses InfraBuddy's existing boto3 collectors and returns a
validated incident report. It never exposes mutating AWS tools.
"""

from __future__ import annotations

import json
from typing import Any

from botocore.exceptions import BotoCoreError, ClientError

import boto3

from agent.history import IncidentHistoryStore
from agent.investigation_trace import ToolExecutionTrace
from agent.report import IncidentReport
from aws.alb import get_target_groups, get_target_health, list_load_balancers
from aws.cloudwatch import get_ec2_cpu, get_rds_metric
from aws.ec2 import list_instances
from aws.health import get_health_snapshot
from aws.rds import list_db_instances


SYSTEM_PROMPT = """You are InfraBuddy, an evidence-driven AWS infrastructure investigator.

Investigation workflow:
1. When the search_incident_history tool is available, search for relevant
   prior cases when symptoms or services overlap. Treat history as context,
   not current evidence or proof of a shared root cause.
2. For broad health questions, call get_infrastructure_snapshot first.
3. For application errors, latency, or unavailable endpoints, inspect the
   relevant ALB and target health. Correlate registered EC2 instance targets
   with their EC2 state and CPU evidence when available.
4. If targets are healthy but application symptoms persist, inspect EC2 CPU
   and RDS CPU, DatabaseConnections, and FreeStorageSpace metrics as relevant.
   Use the resource identifiers returned by inventory tools; do not guess IDs.
5. Compare timestamps and service relationships before proposing a likely
   cause. A correlation is not proof of causation.
6. Gather enough evidence to support or reject plausible hypotheses, then
   return the requested structured incident report.

Evidence rules:
- Use only tool output. Do not invent resource names, metric values, thresholds,
  timestamps, topology, or relationships.
- Distinguish observed facts from hypotheses and state confidence honestly.
- Treat empty or missing CloudWatch datapoints as unavailable evidence, not zero.
- If an identifier is an IP address or otherwise cannot be mapped to an EC2
  instance, explicitly say the instance-level correlation is unavailable.
- Report evidence gaps and safe next investigation steps.

Safety rules:
- All AWS tools are read-only. Never attempt to modify AWS resources, restart
  services, change configuration, deploy code, or execute remediation.
- Never claim an action was performed unless a read-only tool returned evidence.
- Do not expose credentials, secrets, or sensitive request parameters.
- Recommendations are advisory and require operator review.
"""


def create_strands_agent(
    clients: Any,
    *,
    model_id: str = "amazon.nova-pro-v1:0",
    region: str = "us-east-1",
    profile: str | None = None,
    trace: ToolExecutionTrace | None = None,
    history_store: IncidentHistoryStore | None = None,
) -> Any:
    """Create a Strands Agent using existing InfraBuddy AWS collectors.

    Strands is imported lazily so the legacy InfraBuddy CLI and provider
    abstraction remain usable independently of this integration. Pass a
    ToolExecutionTrace to capture safe per-tool metadata for the invocation.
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
        """Get ALB target health and correlate instance targets with EC2 state and CPU.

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

        instances_by_id = {item["id"]: item for item in list_instances(clients)}
        target_groups = get_target_groups(clients, load_balancer["arn"])
        result = []
        cpu_metric_targets = 0
        max_cpu_metric_targets = 10
        for target_group in target_groups:
            targets = get_target_health(clients, target_group["TargetGroupArn"])
            for target in targets:
                instance = instances_by_id.get(target["target_id"])
                if instance is None:
                    target["ec2_correlation"] = {
                        "matched": False,
                        "reason": "Target is not mapped to an EC2 instance ID in this region",
                    }
                    continue

                correlation: dict[str, Any] = {
                    "matched": True,
                    "instance_state": instance["state"],
                    "instance_type": instance["type"],
                }
                if instance["state"] == "running" and cpu_metric_targets < max_cpu_metric_targets:
                    try:
                        correlation["cpu_30m"] = get_ec2_cpu(
                            clients,
                            instance["id"],
                            minutes=30,
                        )
                    except (BotoCoreError, ClientError) as exc:
                        correlation["cpu_metrics_unavailable"] = type(exc).__name__
                    cpu_metric_targets += 1
                elif instance["state"] == "running":
                    correlation["cpu_metrics_skipped"] = (
                        "Per-ALB collection limit reached; use get_ec2_cpu_metrics "
                        "for a specific instance if more evidence is needed."
                    )
                target["ec2_correlation"] = correlation

            result.append(
                {
                    "target_group_arn": target_group["TargetGroupArn"],
                    "target_group_name": target_group["TargetGroupName"],
                    "targets": targets,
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

    tools = [
        get_infrastructure_snapshot,
        get_ec2_cpu_metrics,
        get_rds_metrics,
        get_load_balancer_target_health,
    ]

    if history_store is not None:
        @tool
        def search_incident_history(query: str) -> str:
            """Search prior sanitized InfraBuddy investigations for similar incidents.

            Use this when history is enabled and prior cases may help compare
            symptoms or recurring patterns. Historical similarity is context,
            not proof that the same cause applies to the current incident.
            """
            matches = history_store.search(query, limit=5)
            return json.dumps(
                {"matches": matches, "count": len(matches)},
                indent=2,
                default=str,
            )

        tools.append(search_incident_history)

    hooks = [trace] if trace is not None else []
    return Agent(
        model=model,
        tools=tools,
        system_prompt=SYSTEM_PROMPT,
        structured_output_model=IncidentReport,
        hooks=hooks,
        callback_handler=None,
    )
