"""Command-line entry point for the Strands-powered InfraBuddy agent."""

from __future__ import annotations

import argparse
import logging

from agent.config import get_settings
from agent.strands_agent import create_strands_agent
from aws.client import AWSClients


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run InfraBuddy with the Strands Agents SDK."
    )
    parser.add_argument(
        "prompt",
        nargs="?",
        default="Analyze the health of my AWS infrastructure. Gather evidence first.",
        help="Troubleshooting request for InfraBuddy.",
    )
    args = parser.parse_args()

    settings = get_settings()
    if settings.model_provider.lower() != "bedrock":
        parser.error(
            "The initial Strands integration uses Amazon Bedrock. "
            "Set MODEL_PROVIDER=bedrock; the legacy CLI still supports "
            "the existing provider abstraction."
        )

    logging.basicConfig(level=settings.log_level.upper())
    clients = AWSClients(settings.aws_region, profile=settings.aws_profile)
    agent = create_strands_agent(
        clients,
        model_id=settings.model_name,
        region=settings.bedrock_region or settings.aws_region,
        profile=settings.aws_profile,
    )

    result = agent(args.prompt)
    print(result)


if __name__ == "__main__":
    main()
