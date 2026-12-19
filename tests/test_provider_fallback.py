import pytest

from agent.config import get_settings
from agent.providers.base import ProviderType
from agent.providers.factory import create_provider
from agent.providers.sample import SampleProvider


def test_sample_provider_requires_explicit_enablement(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "enable_sample_mode", False)
    with pytest.raises(ValueError, match="Sample provider requested"):
        create_provider(provider_type=ProviderType.SAMPLE)


def test_sample_provider_can_be_enabled_explicitly(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "enable_sample_mode", True)
    assert isinstance(create_provider(provider_type=ProviderType.SAMPLE), SampleProvider)


def test_nvidia_missing_key_fails_closed_when_sample_mode_disabled(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "enable_sample_mode", False)
    monkeypatch.setattr(settings, "nvidia_api_key", None)
    with pytest.raises(ValueError, match="NVIDIA_API_KEY"):
        create_provider(provider_type=ProviderType.NVIDIA)
