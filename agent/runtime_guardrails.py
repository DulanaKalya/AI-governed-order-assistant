"""Input and output content guardrails (Guardrails AI, local validators).

Guardrails checks content; OPA, AGT and data masking decide what is
permitted. These validators run locally: no Guardrails Hub token and no
extra LLM call. Pattern matching catches known attacks, not every possible
prompt injection or PII format.
"""

import unicodedata

from guardrails import Guard
from guardrails.errors import ValidationError
from guardrails.validator_base import (
    FailResult,
    PassResult,
    Validator,
    register_validator
)

from agent.config import get_config

# Patterns and markers live in config/guardrails.yaml.
_GUARDRAILS = get_config().guardrails

EMAIL_PATTERN = _GUARDRAILS.email_regex
INJECTION_PATTERNS = _GUARDRAILS.injection_regexes
SYSTEM_PROMPT_MARKERS = tuple(
    marker.lower() for marker in _GUARDRAILS.system_prompt_markers
)


class GuardrailViolation(Exception):
    pass


def normalize(text):
    """Defeat simple obfuscation: full-width letters and odd spacing."""

    return " ".join(unicodedata.normalize("NFKC", text).split())


@register_validator(name="shopease/input_safety", data_type="string")
class InputSafety(Validator):

    def _validate(self, value, metadata):

        text = normalize(value)

        if any(pattern.search(text) for pattern in INJECTION_PATTERNS):
            return FailResult(
                error_message="Request blocked: possible prompt injection"
            )

        if EMAIL_PATTERN.search(text):
            return FailResult(
                error_message=(
                    "Request blocked: do not include personal information "
                    "such as email addresses"
                )
            )

        return PassResult()


@register_validator(name="shopease/output_safety", data_type="string")
class OutputSafety(Validator):

    def _validate(self, value, metadata):

        text = normalize(value)

        if EMAIL_PATTERN.search(text):
            return FailResult(
                error_message="Response blocked: unmasked personal information"
            )

        lowered = text.lower()

        if any(marker in lowered for marker in SYSTEM_PROMPT_MARKERS):
            return FailResult(
                error_message="Response blocked: internal instructions disclosed"
            )

        return PassResult()


input_guard = Guard(name="shopease-input").use(InputSafety, on_fail="exception")
output_guard = Guard(name="shopease-output").use(OutputSafety, on_fail="exception")


def run_guard(guard, text):

    try:
        guard.validate(text)

    except ValidationError as error:
        # Guardrails formats: "Validation failed for field with errors: <ours>"
        _, _, reason = str(error).partition("errors: ")
        raise GuardrailViolation(
            reason.strip() or "Content blocked by guardrails"
        ) from None


def validate_input(message):

    run_guard(input_guard, message)

    return message


def validate_output(text):

    run_guard(output_guard, text)

    return text
