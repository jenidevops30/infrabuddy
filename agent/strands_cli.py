"""Command-line entry point for the Strands-powered InfraBuddy agent."""

from __future__ import annotations

import argparse
import json
import logging

from agent.config import get_settings
from agent.history import IncidentHistoryStore
from agent.investigation_trace import ToolExecutionTrace
from agent.strands_agent import create_strands_agent
from aws.client import AWSClients


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run an evidence-driven InfraBuddy investigation with Strands."
    )
    parser.add_argument(
        "--history",
        action="store_true",
        help="Opt in to local sanitized incident history and historical comparisons.",
    )
    parser.add_argument(
        "prompt",
        nargs="?",
        default="Investigate the health of my AWS infrastructure and correlate related findings.",
        help="Troubleshooting request for InfraBuddy.",
    )
    args = parser.parse_args()

    settings = get_settings()
    if settings.model_provider.lower() != "bedrock":
        parser.error(
            "The Strands integration uses Amazon Bedrock. Set MODEL_PROVIDER=bedrock; "
            "the legacy CLI still supports the existing provider abstraction."
        )

    logging.basicConfig(level=settings.log_level.upper())
    clients = AWSClients(settings.aws_region, profile=settings.aws_profile)
    trace = ToolExecutionTrace()
    history_store = IncidentHistoryStore() if args.history else None
    agent = create_strands_agent(
        clients,
        model_id=settings.model_name,
        region=settings.bedrock_region or settings.aws_region,
        profile=settings.aws_profile,
        trace=trace,
        history_store=history_store,
    )

    result = agent(args.prompt)
    report = result.structured_output
    if report is None:
        raise RuntimeError(
            "Strands did not return a validated IncidentReport. "
            "Review the model response and retry."
        )

    history_id = history_store.save(report) if history_store is not None else None
    output = {
        "report": report.model_dump(mode="json"),
        "history_enabled": history_store is not None,
        "history_id": history_id,
        "tool_trace": trace.as_list(),
        "stop_reason": result.stop_reason,
    }
    print(json.dumps(output, indent=2, default=str))


if __name__ == "__main__":
    main()
