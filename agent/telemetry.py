"""Langfuse observability for agent runs and governed LLM calls.

Privacy: traces carry model metadata, routing, status, token usage and
latency only. Prompts, responses and database records are never sent.
Telemetry is disabled unless both Langfuse keys are configured.
"""

import os
from contextlib import nullcontext

from langfuse import get_client

from agent.llm_client import chat


def telemetry_enabled():

    return bool(
        os.getenv("LANGFUSE_PUBLIC_KEY")
        and os.getenv("LANGFUSE_SECRET_KEY")
    )


def agent_trace():
    """Root span for one agent request, or a no-op when disabled."""

    if not telemetry_enabled():
        return nullcontext(None)

    return get_client().start_as_current_observation(
        name="shopease-agent",
        as_type="span"
    )


def observed_chat(model, prompt, system=None):
    """Call the approved model, recording a generation observation."""

    if not telemetry_enabled():
        return chat(
            model["provider"],
            model["model_id"],
            prompt,
            system=system
        )

    with get_client().start_as_current_observation(
        name="governed-llm-inference",
        as_type="generation",
        model=model["model_id"],
        metadata={
            "provider": model["provider"],
            "registry_version": model.get("version"),
            "risk_tier": model.get("risk_tier"),
            "approval_status": model.get("approval_status")
        }
    ) as generation:

        try:
            answer, usage = chat(
                model["provider"],
                model["model_id"],
                prompt,
                system=system,
                return_usage=True
            )

        except Exception as error:
            generation.update(
                level="ERROR",
                status_message=type(error).__name__
            )
            raise

        generation.update(usage_details=usage or None)

    return answer


def flush():

    if telemetry_enabled():
        get_client().flush()
