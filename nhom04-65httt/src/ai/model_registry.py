
"""Commit 21 - Manage the active Owner Score model."""

import hashlib
import os

from dataclasses import dataclass
from pathlib import Path

from owner_baseline import (
    MODEL_NAME as BASELINE_NAME,
    MODEL_VERSION as BASELINE_VERSION,
    predict_owner
)


# ============================================================
# 1. REGISTRY CONFIGURATION
# ============================================================

MODEL_DIR_ENV = "AI_OWNER_MODEL_DIR"

MODEL_CONFIG_ENV = "AI_OWNER_MODEL_CONFIG"

VALID_CONFIGURATIONS = (
    "LR1",
    "LR1B",
    "LR2"
)


# ============================================================
# 2. ACTIVE MODEL REGISTRY
# ============================================================

@dataclass
class ModelRegistry:

    mode: str = "baseline"

    model_name: str = BASELINE_NAME

    model_version: str = BASELINE_VERSION

    artifact: dict | None = None

    @property
    def trained_model_loaded(self):

        return self.artifact is not None

    def predict(
        self,
        source,
        features,
        texts,
        description=None
    ):

        if self.artifact is None:

            return predict_owner(
                texts=texts,
                description=description,
                source=source,
                features=features
            )

        # Lazy import: baseline mode does not
        # need to load scikit-learn.

        from owner_model import predict_owner_model

        result = predict_owner_model(
            self.artifact,
            features=features,
            texts=texts,
            description=description
        )

        # Identify the exact deployed model run.

        return {
            **result,
            "model_name": self.model_name,
            "model_version": self.model_version
        }


# ============================================================
# 3. ARTIFACT FINGERPRINT
# ============================================================

def file_fingerprint(path):

    with Path(path).open("rb") as file:

        return hashlib.file_digest(
            file,
            "sha256"
        ).hexdigest()


# ============================================================
# 4. LOAD THE CONFIGURED MODEL
# ============================================================

def load_registry(
    model_dir=None,
    configuration=None
):

    if model_dir is None:

        model_dir = os.getenv(
            MODEL_DIR_ENV,
            ""
        )

    if configuration is None:

        configuration = os.getenv(
            MODEL_CONFIG_ENV,
            ""
        )

    model_dir = str(model_dir).strip()

    configuration = str(configuration).strip()

    # Default mode: use the existing baseline.

    if not model_dir and not configuration:

        return ModelRegistry()

    # Incomplete deployment configuration
    # is treated as a startup error.

    if not model_dir or not configuration:

        raise ValueError(
            "Both model directory and configuration are required"
        )

    if configuration not in VALID_CONFIGURATIONS:

        raise ValueError(
            "Unsupported model configuration"
        )

    directory = Path(model_dir)

    if not directory.is_dir():

        raise ValueError(
            "Model directory does not exist"
        )

    # Import ML dependencies only when a trained
    # model is explicitly configured.

    from owner_dataset import read_json

    from evaluate_owner_models import (
        load_artifacts,
        prediction_confidence
    )

    from owner_model import predict_owner_model

    split = read_json(
        directory / "split.json"
    )

    if (
        split.get("schema_version") != 1
        or split.get("dataset_type")
        != "manual_group_split"
    ):
        raise ValueError(
            "Invalid model split metadata"
        )

    train_groups = set(
        split["train_groups"]
    )

    test_groups = set(
        split["test_groups"]
    )

    weak_groups = set(
        split["weak_train_groups"]
    )

    if not train_groups or not test_groups:

        raise ValueError(
            "Invalid empty train/test groups"
        )

    if (
        train_groups & test_groups
        or train_groups & weak_groups
        or test_groups & weak_groups
    ):

        raise ValueError(
            "Model metadata contains overlapping groups"
        )

    expected_configurations = [
        "LR1",
        "LR1B"
    ]

    if weak_groups:

        expected_configurations.append("LR2")

    if configuration not in expected_configurations:

        raise ValueError(
            "Requested model configuration is unavailable"
        )

    # Reuse the artifact validation implemented
    # in commit 20.
    #
    # Only trusted local Joblib files are allowed.

    artifacts = load_artifacts(
        directory,
        split,
        expected_configurations
    )

    artifact = artifacts[configuration]

    # Startup smoke test using empty synthetic input.
    # No user data is read.

    sample = predict_owner_model(
        artifact,
        features={},
        texts=[]
    )

    prediction_confidence(sample)

    # Add an artifact fingerprint to distinguish
    # different training runs of the same model.

    fingerprint = file_fingerprint(
        directory / f"{configuration}.joblib"
    )

    deployed_version = (
        f"{artifact['model_version']}"
        f"-{fingerprint[:12]}"
    )

    return ModelRegistry(

        mode="logistic_regression",

        model_name=artifact["model_name"],

        model_version=deployed_version,

        artifact=artifact
    )
