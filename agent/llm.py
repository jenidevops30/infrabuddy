"""
LLM Interface with validated diagnosis output.
"""

import asyncio
import logging
from typing import Optional

from agent.config import get_settings
from agent.diagnosis import validate_diagnosis_content
from agent.providers.base import ModelProvider, ModelResponse, ProviderType
from agent.providers.factory import create_provider_with_fallback

logger = logging.getLogger(__name__)


class LLM:
    def __init__(
        self,
        provider: Optional[ModelProvider] = None,
        provider_type: Optional[ProviderType] = None,
        model: Optional[str] = None,
    ):
        self._provider = provider
        self._provider_type = provider_type
        self._model = model
        self._initialized = False

    async def _ensure_provider(self) -> ModelProvider:
        if self._provider is None:
            self._provider = await create_provider_with_fallback(
                provider_type=self._provider_type,
                model=self._model,
            )
            self._initialized = True
            logger.info("Initialized LLM with provider: %s", self._provider.provider_type.value)
        return self._provider

    async def analyze_async(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
    ) -> ModelResponse:
        provider = await self._ensure_provider()
        default_system = (
            "You are an expert AWS DevOps engineer. Analyze only supplied evidence; "
            "do not invent facts or recommend destructive actions. Return one JSON object "
            "with problem_summary (string), confidence (0..1), evidence (array), "
            "hypotheses (array), and recommended_steps (array of strings)."
        )
        response = await provider.analyze(
            prompt=prompt,
            system_prompt=system_prompt or default_system,
        )
        validate_diagnosis_content(response.content)
        return response

    def analyze(self, evidence: str) -> str:
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        response = loop.run_until_complete(self.analyze_async(evidence))
        return response.content

    @property
    def provider_info(self) -> dict:
        if self._provider:
            return self._provider.get_config_summary()
        return {"status": "not_initialized"}

    async def close(self):
        if self._provider and hasattr(self._provider, "close"):
            await self._provider.close()


def create_llm() -> LLM:
    return LLM()
