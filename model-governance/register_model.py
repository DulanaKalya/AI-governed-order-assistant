import time
import warnings
from pathlib import Path

import mlflow
import mlflow.pyfunc
import yaml
from mlflow.exceptions import MlflowException
from mlflow.models import ModelSignature
from mlflow.tracking import MlflowClient
from mlflow.types import ColSpec, Schema

from agent.llm_client import chat

MODEL_NAME = "shopease-support-model"
EXPERIMENT_NAME = "shopease-model-registry"
CARD_PATH = Path(__file__).with_name("model_card.yaml")

# The agent package is shipped with each registered model so the wrapper
# can be loaded and executed outside this container.
AGENT_CODE_PATH = Path(__file__).resolve().parent.parent / "agent"


# Stages are deprecated in MLflow but intentionally used with MLflow 2.16.
warnings.filterwarnings(
    "ignore", message=".*Model registry stages", category=FutureWarning
)

class LLMProxyModel(mlflow.pyfunc.PythonModel):
    """Executable wrapper around an externally hosted LLM.

    No weights or API keys are stored: the provider API key is read from
    the environment each time the model is called.
    """

    def __init__(self, provider, model_id):
        self.provider = provider
        self.model_id = model_id

    def predict(self, context, model_input, params=None):
        return [
            chat(
                provider=self.provider,
                model_id=self.model_id,
                prompt=prompt
            )
            for prompt in model_input["prompt"]
        ]


SIGNATURE = ModelSignature(
    inputs=Schema([ColSpec("string", "prompt")]),
    outputs=Schema([ColSpec("string")])
)


def ensure_registered_model(client, card):

    try:
        client.get_registered_model(MODEL_NAME)

    except MlflowException:
        client.create_registered_model(
            MODEL_NAME,
            description=card["intended_use"].strip()
        )


def registered_aliases(client):

    return {
        version.tags.get("version_alias")
        for version in client.search_model_versions(
            f"name='{MODEL_NAME}'"
        )
    }


def wait_until_ready(client, version, timeout=60):

    deadline = time.time() + timeout

    while time.time() < deadline:

        status = client.get_model_version(MODEL_NAME, version).status

        if status == "READY":
            return

        if status == "FAILED_REGISTRATION":
            raise RuntimeError(f"Registration of version {version} failed")

        time.sleep(1)

    raise TimeoutError(f"Version {version} was not ready in {timeout}s")


def register_candidate(client, card, candidate):

    alias = candidate["version_alias"]

    with mlflow.start_run(run_name=f"{alias}-registration") as run:

        mlflow.log_params({
            "provider": candidate["provider"],
            "model_id": candidate["model_id"],
            "version_alias": alias
        })

        mlflow.log_dict(card, "model_card.yaml")

        mlflow.pyfunc.log_model(
            artifact_path="model",
            python_model=LLMProxyModel(
                candidate["provider"],
                candidate["model_id"]
            ),
            code_paths=[str(AGENT_CODE_PATH)],
            signature=SIGNATURE,
            pip_requirements=[
                "openai==1.57.4",
                "httpx==0.27.2"
            ]
        )

    version = client.create_model_version(
        name=MODEL_NAME,
        source=f"{run.info.artifact_uri}/model",
        run_id=run.info.run_id,
        description=(
            f"{candidate['provider']} {candidate['model_id']}"
        )
    ).version

    wait_until_ready(client, version)

    tags = {
        "version_alias": alias,
        "provider": candidate["provider"],
        "model_id": candidate["model_id"],
        "risk_tier": candidate["risk_tier"],
        "approval_status": candidate["approval_status"],
        "evaluate_for_production": str(
            candidate["evaluate_for_production"]
        ).lower()
    }

    for key, value in tags.items():
        client.set_model_version_tag(MODEL_NAME, version, key, value)

    client.transition_model_version_stage(
        name=MODEL_NAME,
        version=version,
        stage=candidate["stage"]
    )

    return version


def main():

    with open(CARD_PATH, encoding="utf-8") as file:
        card = yaml.safe_load(file)

    mlflow.set_experiment(EXPERIMENT_NAME)

    client = MlflowClient()

    ensure_registered_model(client, card)

    existing = registered_aliases(client)

    for candidate in card["versions"]:

        alias = candidate["version_alias"]

        if alias in existing:
            print(f"Skipped {alias}: already registered")
            continue

        version = register_candidate(client, card, candidate)

        print(f"Registered {alias} as version {version}")


if __name__ == "__main__":
    main()
