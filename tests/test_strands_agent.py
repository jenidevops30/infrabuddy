from __future__ import annotations

import json
import sys
import types

import pytest

import agent.strands_agent as strands_agent
from agent.history import IncidentHistoryStore
from agent.investigation_trace import ToolExecutionTrace
from agent.report import IncidentReport


class FakeAgent:
    def __init__(self, **kwargs):
        self.kwargs = kwargs
        self.tools = kwargs["tools"]


class FakeBedrockModel:
    def __init__(self, **kwargs):
        self.kwargs = kwargs


def install_fake_strands(monkeypatch):
    strands_module = types.ModuleType("strands")
    strands_module.__path__ = []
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


def make_agent(monkeypatch, clients=None, trace=None, history_store=None):
    install_fake_strands(monkeypatch)
    return strands_agent.create_strands_agent(
        clients if clients is not None else object(),
        model_id="amazon.nova-pro-v1:0",
        region="us-east-1",
        profile="dev",
        trace=trace,
        history_store=history_store,
    )


def install_fake_hooks(monkeypatch):
    class BeforeInvocationEvent:
        pass

    class AfterToolCallEvent:
        pass

    strands_module = types.ModuleType("strands")
    strands_module.__path__ = []
    monkeypatch.setitem(sys.modules, "strands", strands_module)
    hooks_module = types.ModuleType("strands.hooks")
    hooks_module.BeforeInvocationEvent = BeforeInvocationEvent
    hooks_module.AfterToolCallEvent = AfterToolCallEvent
    monkeypatch.setitem(sys.modules, "strands.hooks", hooks_module)
    return BeforeInvocationEvent, AfterToolCallEvent


def test_factory_registers_read_only_tools_and_report_schema(monkeypatch):
    agent = make_agent(monkeypatch)

    assert len(agent.tools) == 4
    assert {tool.__name__ for tool in agent.tools} == {
        "get_infrastructure_snapshot",
        "get_ec2_cpu_metrics",
        "get_rds_metrics",
        "get_load_balancer_target_health",
    }
    assert agent.kwargs["model"].kwargs["model_id"] == "amazon.nova-pro-v1:0"
    assert agent.kwargs["structured_output_model"] is IncidentReport
    assert agent.kwargs["hooks"] == []


def test_factory_registers_optional_trace_hook(monkeypatch):
    trace = ToolExecutionTrace()
    agent = make_agent(monkeypatch, trace=trace)

    assert agent.kwargs["hooks"] == [trace]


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


def test_alb_tool_correlates_instance_targets_with_ec2_cpu(monkeypatch):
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
    monkeypatch.setattr(
        strands_agent,
        "list_instances",
        lambda clients: [{"id": "i-123", "state": "running", "type": "t3.small"}],
    )
    monkeypatch.setattr(
        strands_agent,
        "get_ec2_cpu",
        lambda clients, instance_id, minutes: [{"average": 18.2}],
    )
    agent = make_agent(monkeypatch)
    tool = next(t for t in agent.tools if t.__name__ == "get_load_balancer_target_health")

    result = json.loads(tool("public-alb"))
    target = result["target_groups"][0]["targets"][0]
    assert target["state"] == "healthy"
    assert target["ec2_correlation"]["matched"] is True
    assert target["ec2_correlation"]["cpu_30m"] == [{"average": 18.2}]
    assert json.loads(tool("missing-alb"))["error"]


def test_alb_tool_marks_unmapped_targets(monkeypatch):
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
        lambda clients, arn: [{"target_id": "10.0.0.8", "state": "healthy"}],
    )
    monkeypatch.setattr(strands_agent, "list_instances", lambda clients: [])
    agent = make_agent(monkeypatch)
    tool = next(t for t in agent.tools if t.__name__ == "get_load_balancer_target_health")

    result = json.loads(tool("public-alb"))
    correlation = result["target_groups"][0]["targets"][0]["ec2_correlation"]
    assert correlation["matched"] is False


def test_incident_report_schema_rejects_invalid_confidence():
    report = {
        "overall_status": "degraded",
        "severity": "medium",
        "incident_detected": True,
        "summary": "ALB targets are degraded.",
        "affected_services": ["ALB"],
        "findings": [
            {
                "service": "ALB",
                "severity": "medium",
                "observation": "One target is unhealthy.",
                "evidence": ["Target health state: unhealthy"],
                "likely_cause": "Not established.",
                "confidence": 0.7,
                "recommended_checks": ["Inspect target health reason."],
            }
        ],
        "cross_service_correlations": [],
        "evidence_gaps": [],
        "recommended_next_steps": ["Inspect the unhealthy target."],
        "human_review_required": True,
        "safety_note": "Advisory only; no AWS changes were made.",
    }
    assert IncidentReport.model_validate(report).severity == "medium"
    report["findings"][0]["confidence"] = 1.5
    with pytest.raises(ValueError):
        IncidentReport.model_validate(report)


def test_tool_trace_records_only_tool_metadata(monkeypatch):
    BeforeInvocationEvent, AfterToolCallEvent = install_fake_hooks(monkeypatch)

    class Registry:
        def __init__(self):
            self.callbacks = {}

        def add_callback(self, event_type, callback):
            self.callbacks[event_type] = callback

    trace = ToolExecutionTrace()
    registry = Registry()
    trace.register_hooks(registry)

    registry.callbacks[BeforeInvocationEvent](BeforeInvocationEvent())
    event = types.SimpleNamespace(
        tool_use={"name": "get_rds_metrics", "input": {"db_instance_identifier": "private-db"}},
        result={"status": "success", "content": [{"text": "sensitive payload"}]},
        duration=0.125,
    )
    registry.callbacks[AfterToolCallEvent](event)

    recorded = trace.as_list()
    assert recorded == [
        {"tool": "get_rds_metrics", "status": "success", "duration_ms": 125.0}
    ]
    assert "private-db" not in json.dumps(recorded)
    assert "sensitive payload" not in json.dumps(recorded)


def test_tool_trace_resets_between_invocations(monkeypatch):
    BeforeInvocationEvent, AfterToolCallEvent = install_fake_hooks(monkeypatch)

    class Registry:
        def __init__(self):
            self.callbacks = {}

        def add_callback(self, event_type, callback):
            self.callbacks[event_type] = callback

    trace = ToolExecutionTrace()
    registry = Registry()
    trace.register_hooks(registry)
    registry.callbacks[AfterToolCallEvent](
        types.SimpleNamespace(
            tool_use={"name": "first_tool"},
            result={"status": "success"},
            duration=0.01,
        )
    )
    assert len(trace.as_list()) == 1

    registry.callbacks[BeforeInvocationEvent](BeforeInvocationEvent())
    assert trace.as_list() == []



def test_alb_tool_caps_automatic_cpu_metric_requests(monkeypatch):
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
    targets = [
        {"target_id": f"i-{index:03d}", "state": "healthy"}
        for index in range(11)
    ]
    instances = [
        {"id": f"i-{index:03d}", "state": "running", "type": "t3.small"}
        for index in range(11)
    ]
    monkeypatch.setattr(strands_agent, "get_target_health", lambda clients, arn: targets)
    monkeypatch.setattr(strands_agent, "list_instances", lambda clients: instances)
    metric_calls = []
    monkeypatch.setattr(
        strands_agent,
        "get_ec2_cpu",
        lambda clients, instance_id, minutes: (
            metric_calls.append(instance_id) or []
        ),
    )
    agent = make_agent(monkeypatch)
    tool = next(t for t in agent.tools if t.__name__ == "get_load_balancer_target_health")

    result = json.loads(tool("public-alb"))
    output_targets = result["target_groups"][0]["targets"]
    assert len(metric_calls) == 10
    assert output_targets[10]["ec2_correlation"]["cpu_metrics_skipped"]



def test_history_search_tool_is_only_registered_when_enabled(monkeypatch, tmp_path):
    store = IncidentHistoryStore(tmp_path / "history.sqlite3")
    store.save(
        {
            "overall_status": "degraded",
            "severity": "medium",
            "summary": "ALB latency increased",
            "affected_services": ["ALB"],
            "findings": [],
            "cross_service_correlations": [],
            "evidence_gaps": [],
        }
    )
    agent = make_agent(monkeypatch, history_store=store)
    tool = next(t for t in agent.tools if t.__name__ == "search_incident_history")

    result = json.loads(tool("ALB latency"))
    assert result["count"] == 1
    assert result["matches"][0]["summary"] == "ALB latency increased"

    disabled_agent = make_agent(monkeypatch)
    assert "search_incident_history" not in {
        registered_tool.__name__ for registered_tool in disabled_agent.tools
    }
