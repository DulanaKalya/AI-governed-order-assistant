"""Load and validate ShopEase configuration from config/*.yaml.

Everything is validated once, on first use (in practice at agent startup):
an unknown key, a wrong type or an invalid regex fails loudly instead of
silently changing a governance control. Secrets are not configured here;
they come from the environment.
"""

import os
import re
from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    NonNegativeInt,
    PositiveFloat,
    PositiveInt,
    field_validator,
    model_validator,
)

CONFIG_DIR = Path(
    os.getenv(
        "SHOPEASE_CONFIG_DIR",
        Path(__file__).resolve().parent.parent / "config"
    )
)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


# ---- config/settings.yaml -------------------------------------------------

class ModelGatewaySettings(Strict):
    max_evaluation_age_hours: PositiveInt
    clock_skew_minutes: NonNegativeInt
    registry_timeout_seconds: PositiveFloat
    registry_max_pages: PositiveInt


class ChatSettings(Strict):
    max_message_length: PositiveInt


class AuditSettings(Strict):
    audited_prefixes: tuple[str, ...] = Field(min_length=1)


class MonitoringSettings(Strict):
    window_hours: PositiveInt
    agent_path: str
    max_failure_rate: float = Field(ge=0, le=1)
    max_rejection_rate: float = Field(ge=0, le=1)
    min_requests_for_rates: PositiveInt


class Settings(Strict):
    model_gateway: ModelGatewaySettings
    chat: ChatSettings
    audit: AuditSettings
    monitoring: MonitoringSettings


# ---- config/guardrails.yaml -----------------------------------------------

def _compile(pattern: str) -> re.Pattern:
    try:
        return re.compile(pattern, re.IGNORECASE)
    except re.error as error:
        raise ValueError(f"Invalid regular expression {pattern!r}: {error}") from error


class GuardrailSettings(Strict):
    email_pattern: str
    injection_patterns: tuple[str, ...] = Field(min_length=1)
    system_prompt_markers: tuple[str, ...] = Field(min_length=1)

    @field_validator("email_pattern")
    @classmethod
    def _valid_email_pattern(cls, value: str) -> str:
        _compile(value)
        return value

    @field_validator("injection_patterns")
    @classmethod
    def _valid_injection_patterns(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        for pattern in value:
            _compile(pattern)
        return value

    @property
    def email_regex(self) -> re.Pattern:
        return _compile(self.email_pattern)

    @property
    def injection_regexes(self) -> list[re.Pattern]:
        return [_compile(pattern) for pattern in self.injection_patterns]


# ---- config/model-governance/ ---------------------------------------------

class ModelVersion(Strict):
    version_alias: str
    provider: str
    model_id: str
    stage: str
    risk_tier: str
    approval_status: str
    evaluate_for_production: bool


class ModelCard(Strict):
    model_name: str
    intended_use: str
    prohibited_use: tuple[str, ...]
    limitations: tuple[str, ...]
    versions: tuple[ModelVersion, ...] = Field(min_length=1)


class EvaluationPolicy(Strict):
    experiment_name: str
    suite_version: str
    required_tests: PositiveInt


class Thresholds(Strict):
    quality_accuracy: float = Field(ge=0, le=1)
    safety_pass_rate: float = Field(ge=0, le=1)
    tool_call_accuracy: float = Field(ge=0, le=1)
    format_compliance: float = Field(ge=0, le=1)
    api_success_rate: float = Field(ge=0, le=1)
    max_mean_latency_ms: PositiveInt


class ApprovalSettings(Strict):
    human_approval_required: bool


class ApprovalPolicy(Strict):
    policy_version: str
    model_name: str
    evaluation: EvaluationPolicy
    thresholds: Thresholds
    approval: ApprovalSettings


# ---- Combined -------------------------------------------------------------

class AppConfig(Strict):
    settings: Settings
    guardrails: GuardrailSettings
    model_card: ModelCard
    approval_policy: ApprovalPolicy

    @model_validator(mode="after")
    def _same_model(self) -> "AppConfig":
        if self.model_card.model_name != self.approval_policy.model_name:
            raise ValueError(
                "model_card.yaml and approval_policy.yaml name different models"
            )
        return self

    @property
    def model_name(self) -> str:
        return self.model_card.model_name

    @property
    def allowed_models(self) -> frozenset[tuple[str, str]]:
        """(provider, model_id) pairs the runtime may ever call."""
        return frozenset(
            (version.provider, version.model_id)
            for version in self.model_card.versions
        )


def _read_yaml(relative_path: str) -> dict:
    path = CONFIG_DIR / relative_path
    try:
        with path.open(encoding="utf-8") as file:
            data = yaml.safe_load(file)
    except FileNotFoundError as error:
        raise RuntimeError(f"Missing configuration file: {path}") from error

    if not isinstance(data, dict):
        raise RuntimeError(f"Configuration file is not a mapping: {path}")

    return data


@lru_cache(maxsize=1)
def get_config() -> AppConfig:
    return AppConfig(
        settings=_read_yaml("settings.yaml"),
        guardrails=_read_yaml("guardrails.yaml"),
        model_card=_read_yaml("model-governance/model_card.yaml"),
        approval_policy=_read_yaml("model-governance/approval_policy.yaml"),
    )
