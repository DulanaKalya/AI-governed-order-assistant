"""The YAML configuration must load, and bad values must be rejected."""

import pytest
from pydantic import ValidationError

from agent.config import AppConfig, GuardrailSettings, Settings, get_config


def test_repository_config_is_valid():
    config = get_config()

    assert config.model_name == "shopease-support-model"
    assert config.approval_policy.policy_version
    assert config.settings.model_gateway.max_evaluation_age_hours > 0


def test_allowed_models_come_from_the_model_card():
    config = get_config()

    assert config.allowed_models == {
        (version.provider, version.model_id)
        for version in config.model_card.versions
    }


def test_unknown_setting_is_rejected():
    data = get_config().settings.model_dump()
    data["chat"]["max_message_lenght"] = 10  # typo

    with pytest.raises(ValidationError):
        Settings(**data)


def test_invalid_guardrail_regex_is_rejected():
    with pytest.raises(ValidationError):
        GuardrailSettings(
            email_pattern=r"\b\w+@\w+\.\w+\b",
            injection_patterns=["ignore (all"],  # unbalanced group
            system_prompt_markers=["marker"],
        )


def test_threshold_outside_zero_to_one_is_rejected():
    data = get_config().settings.model_dump()
    data["monitoring"]["max_failure_rate"] = 5

    with pytest.raises(ValidationError):
        Settings(**data)


def test_card_and_policy_must_name_the_same_model():
    config = get_config()
    policy = config.approval_policy.model_dump()
    policy["model_name"] = "some-other-model"

    with pytest.raises(ValidationError):
        AppConfig(
            settings=config.settings,
            guardrails=config.guardrails,
            model_card=config.model_card,
            approval_policy=policy,
        )
