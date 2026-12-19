#!/usr/bin/env python3
"""InfraBuddy AWS infrastructure analysis CLI."""

import asyncio
import logging
import sys

from agent.config import get_settings
from agent.llm import LLM
from agent.prompts import build_health_prompt
from aws.client import AWSClients
from agent.evidence import build_evidence

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def main():
    settings = get_settings()
    logger.info("Starting InfraBuddy analysis (region=%s)", settings.aws_region)
    logger.info("Model provider: %s, model: %s", settings.model_provider, settings.model_name)

    print("Collecting AWS evidence...")
    try:
        evidence = build_evidence(
            AWSClients(settings.aws_region, profile=settings.aws_profile)
        )
    except Exception:
        logger.exception("Failed to collect AWS evidence")
        print("\nAWS evidence collection failed. No diagnosis will be generated from synthetic data.")
        sys.exit(1)

    collection_status = evidence.get("collection", {}).get("overall", "UNKNOWN")
    if collection_status != "SUCCESS":
        print(f"\nWARNING: AWS evidence collection status is {collection_status}; some findings may be incomplete.")

    prompt = build_health_prompt(evidence)
    llm = LLM()
    print("Analyzing infrastructure...")
    try:
        response = llm.analyze(prompt)
    except Exception:
        logger.exception("Analysis failed")
        print("\nAnalysis failed or the model returned an invalid diagnosis.")
        sys.exit(1)
    finally:
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                loop.create_task(llm.close())
            else:
                loop.run_until_complete(llm.close())
        except Exception:
            logger.debug("Provider cleanup deferred or unavailable", exc_info=True)

    if llm.provider_info.get("provider") == "sample":
        print("\n*** SAMPLE MODEL OUTPUT — NOT A LIVE AI DIAGNOSIS ***")

    print("\n" + "=" * 70)
    print("AI DEVOPS ANALYSIS")
    print("=" * 70 + "\n")
    print(response)
    provider_info = llm.provider_info
    print("\n" + "-" * 70)
    print("Provider: %s" % provider_info.get("provider", "unknown"))
    print("Model: %s" % provider_info.get("model", "unknown"))


if __name__ == "__main__":
    main()
