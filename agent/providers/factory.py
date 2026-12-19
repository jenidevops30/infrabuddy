"""Model provider factory."""

import logging
from typing import Optional

from agent.config import get_settings
from agent.providers.base import ModelProvider, ProviderType
from agent.providers.bedrock import BedrockProvider
from agent.providers.nvidia import NVIDIAProvider
from agent.providers.sample import SampleProvider

logger = logging.getLogger(__name__)


def create_provider(
    provider_type: Optional[ProviderType] = None,
    model: Optional[str] = None,
    **kwargs,
) -> ModelProvider:
    settings = get_settings()
    if provider_type is None:
        provider_type = ProviderType(settings.model_provider)
    if model is None:
        model = settings.model_name

    logger.info("Creating provider: type=%s model=%s", provider_type.value, model)
    if provider_type == ProviderType.BEDROCK:
        return BedrockProvider(
            model=model,
            region=settings.bedrock_region or settings.aws_region,
            profile=settings.aws_profile,
            **kwargs,
        )
    if provider_type == ProviderType.NVIDIA:
        if not settings.nvidia_api_key:
            if settings.enable_sample_mode:
                logger.warning("NVIDIA API key missing; explicit sample-mode fallback enabled.")
                return SampleProvider(model=model, **kwargs)
            raise ValueError("NVIDIA_API_KEY is required when MODEL_PROVIDER=nvidia.")
        return NVIDIAProvider(
            model=model,
            api_key=settings.nvidia_api_key,
            base_url=settings.nvidia_base_url,
            timeout=settings.model_timeout,
            max_retries=settings.model_max_retries,
            **kwargs,
        )
    if provider_type == ProviderType.SAMPLE:
        if not settings.enable_sample_mode:
            raise ValueError("Sample provider requested but ENABLE_SAMPLE_MODE is disabled.")
        return SampleProvider(model=model, **kwargs)
    raise ValueError("Unknown model provider: %s" % provider_type)


def _create_sample_provider(model: str, **kwargs) -> SampleProvider:
    return SampleProvider(model=model, **kwargs)


async def create_provider_with_fallback(
    provider_type: Optional[ProviderType] = None,
    model: Optional[str] = None,
    **kwargs,
) -> ModelProvider:
    settings = get_settings()
    provider = create_provider(provider_type, model, **kwargs)
    if provider.provider_type == ProviderType.SAMPLE:
        return provider

    try:
        healthy = await provider.health_check()
    except Exception:
        logger.exception("Provider health check failed")
        healthy = False

    if not healthy:
        if not settings.enable_sample_mode:
            raise RuntimeError(
                "Configured model provider failed its health check and sample fallback is disabled."
            )
        logger.warning("Provider health check failed; falling back to explicitly enabled sample mode.")
        return SampleProvider(model=model or "sample-model", **kwargs)
    return provider
