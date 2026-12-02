from __future__ import annotations

import json
import sys
import types

import pytest

import agent.strands_agent as strands_agent


class FakeAgent:
    def __init__(self, **kwargs):
        self.kwargs = kwargs
        self.tools = kwargs["tools"]


class FakeBedrockModel:
    def __init__(self, **kwargs):
        self.kwargs = kwargs


def make_agent(monkeypatch, clients=object()):
    strands_module = types.ModuleType("strands")
    strands_module.Agent = FakeAgent
    strands_module.tool = lambda function: function

    models_module = types.ModuleType("strands.models")
    models_module.BedrockModel = FakeBedrockModel

    monkeypatch.setitem(sys.modules, "strands", strands_module)
    monkeypatch.setitem(sys.modules, "strands.models", models_module)
    monkeypatch.setattr(
        strands_agent.boto3,
        "Session",
        lambda **kwargs: {"session_config": kwargs},
    )

    return strands_agent.create_strands_agent(
        clients,
        model_id="amazon.nova-pro-v1:0",
        region="us-east-1",
        profile="dev",
    )


def test_factory_registers_read_only_tools(monkeypatch):
    agent = make_agent(monkeypatch)

    assert len(agent.tools) == 4
    assert {tool.__name__ for tool in agent.tools} == {
        "get_infrastructure_snapshot",
        "get_ec2_cpu_metrics",
        "get_rds_metrics",
        "get_load_balancer_target_health",
    }
    assert agent.kwargs["model"].kwargs["model_id"] == "amazon.nova-pro-v1:0"


def test_snapshot_tool_reuses_existing_health_collector(monkeypatch):
    expected = {"region": "us-east-1", "ec2": [], "alb": []}
    monkeypatch.setattr(
        strands_agent,
        "get_health_snapshot",
        lambda clients: expected,
    )
    agent = make_agent(monkeypatch)
    tool = next(t for t in agent.tools if t.__name__ == "get_infrastructure_snapshot")

    assert json.loads(tool()) == expected


def test_ec2_metrics_tool_validates_resource_and_window(monkeypatch):
    monkeypatch.setattr(
        strands_agent,
        "list_instances",
        lambda clients: [{"id": "i-123", "state": "running"}],
    )
    monkeypatch.setattr(
        strands_agent,
        "get_ec2_cpu",
        lambda clients, instance_id, minutes: [{"average": 12.5}],
    )
    agent = make_agent(monkeypatch)
    tool = next(t for t in agent.tools if t.__name__ == "get_ec2_cpu_metrics")

    result = json.loads(tool("i-123", 60))
    assert result["datapoints"] == [{"average": 12.5}]
    assert json.loads(tool("i-missing"))["error"]

    with pytest.raises(ValueError):
        tool("i-123", 0)


def test_rds_tool_uses_existing_metric_collector(monkeypatch):
    monkeypatch.setattr(
        strands_agent,
        "list_db_instances",
        lambda clients: [{"identifier": "orders-db"}],
    )
    calls = []
    monkeypatch.setattr(
        strands_agent,
        "get_rds_metric",
        lambda clients, identifier, metric_name, minutes: (
            calls.append((identifier, metric_name, minutes)) or []
        ),
    )
    agent = make_agent(monkeypatch)
    tool = next(t for t in agent.tools if t.__name__ == "get_rds_metrics")

    result = json.loads(tool("orders-db", 45))
    assert set(result["metrics"]) == {
        "CPUUtilization",
        "DatabaseConnections",
        "FreeStorageSpace",
    }
    assert len(calls) == 3
    assert all(call[0] == "orders-db" and call[2] == 45 for call in calls)


def test_alb_tool_reuses_existing_target_health_collectors(monkeypatch):
    monkeypatch.setattr(
        strands_agent,
        "list_load_balancers",
        lambda clients: [{"name": "public-alb", "arn": "arn:lb", "state": "active"}],
    )
    monkeypatch.setattr(
        strands_agent,
        "get_target_groups",
        lambda clients, arn: [
            {"TargetGroupArn": "arn:tg", "TargetGroupName": "web"}
        ],
    )
    monkeypatch.setattr(
        strands_agent,
        "get_target_health",
        lambda clients, arn: [{"target_id": "i-123", "state": "healthy"}],
    )
    agent = make_agent(monkeypatch)
    tool = next(t for t in agent.tools if t.__name__ == "get_load_balancer_target_health")

    result = json.loads(tool("public-alb"))
    assert result["target_groups"][0]["targets"][0]["state"] == "healthy"
    assert json.loads(tool("missing-alb"))["error"]
