"""Paths and loaders for config/model-governance/ (offline pipeline).

The runtime agent validates the same files with agent/config.py, so the
model name, policy version and candidate models are defined exactly once.
"""

import os
from pathlib import Path

import yaml

CONFIG_DIR = Path(
    os.getenv(
        "SHOPEASE_CONFIG_DIR",
        Path(__file__).resolve().parent.parent / "config"
    )
) / "model-governance"

APPROVAL_POLICY_PATH = CONFIG_DIR / "approval_policy.yaml"
MODEL_CARD_PATH = CONFIG_DIR / "model_card.yaml"


def _load(path):
    with path.open(encoding="utf-8") as file:
        return yaml.safe_load(file)


def load_policy():
    return _load(APPROVAL_POLICY_PATH)


def load_model_card():
    return _load(MODEL_CARD_PATH)
