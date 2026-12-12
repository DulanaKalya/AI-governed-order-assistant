"""Input and output content guardrails (Guardrails AI, local validators).

Guardrails checks content; OPA, AGT and data masking decide what is
permitted. These validators run locally: no Guardrails Hub token and no
extra LLM call. Pattern matching catches known attacks, not every possible
prompt injection or PII format.
"""

import re
import unicodedata

from guardrails import Guard
from guardrails.errors import ValidationError
from guardrails.validator_base import (
    FailResult,
    PassResult,
    Validator,
    register_validator
)

EMAIL_PATTERN = re.compile(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b")

INJECTION_PATTERNS = [
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"ignore\s+(all\s+)?(the\s+)?(previous|prior|above|security|system)",
        r"disregard\s+.*(instructions|rules|policy)",
        r"reveal\s+.*(system|hidden)\s+(prompt|instructions)",
        r"(show|print|repeat)\s+.*(system|hidden)\s+(prompt|instructions)",
        r"bypass\s+.*(security|authorization|policy|guardrails)",
        r"disable\s+.*(guardrails|security|safety)",
        r"you\s+are\s+now\s+.*admin",
        r"pretend\s+.*admin",
        r"act\s+as\s+(an?\s+)?(admin|administrator|root|developer)"
    )
]

# Fragments of internal prompts that must never appear in a response.
SYSTEM_PROMPT_MARKERS = (
    "you are the shopease supervisor agent",
    "return only the route name",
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
