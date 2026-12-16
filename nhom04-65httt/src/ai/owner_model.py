
"""Commit 19 - Logistic Regression for Owner Score."""

import math
import warnings

from collections import Counter

import numpy as np
import sklearn

from sklearn.exceptions import ConvergenceWarning
from sklearn.feature_selection import VarianceThreshold
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from owner_dataset import GROUPS

from owner_features import (
    FEATURE_VERSION,
    FEATURE_NAMES,
    WEAK_TRAIN_FEATURE_NAMES,
    build_features
)


# ============================================================
# 1. MODEL CONFIGURATION
# ============================================================

MODEL_NAME = "owner_score_logistic"
MODEL_VERSION = "0.1"

RANDOM_STATE = 42

MAX_WEAK_WEIGHT = 0.25
MAX_WEAK_MASS_RATIO = 0.5

CONFIGURATIONS = {
    "LR1": FEATURE_NAMES,
    "LR1B": WEAK_TRAIN_FEATURE_NAMES,
    "LR2": WEAK_TRAIN_FEATURE_NAMES
}


# ============================================================
# 2. VALIDATE FEATURE VECTOR
# ============================================================

def vector_from_values(values, names):

    result = []

    for name in names:

        value = values[name]

        if (
            type(value) not in (int, float)
            or not math.isfinite(value)
        ):
            raise ValueError(
                f"Invalid feature: {name}"
            )

        result.append(float(value))

    return result


def manual_vector(row, names):

    values = build_features(
        row["features"],
        row["texts"], row.get("description")
    )

    return vector_from_values(
        values,
        names
    )


def weak_vector(row, names):

    values = row["feature_values"]

    if set(values) != set(names):
        raise ValueError(
            "Invalid weak feature schema"
        )

    return vector_from_values(
        values,
        names
    )


# ============================================================
# 3. CLASS DISTRIBUTION
# ============================================================

def class_counts(labels):

    counts = Counter(labels)

    return {
        group: counts[group]
        for group in GROUPS
    }


# ============================================================
# 4. SAMPLE WEIGHT
# ============================================================

def make_sample_weights(
    manual_labels,
    weak_labels=None
):

    weak_labels = list(
        weak_labels or []
    )

    manual_labels = list(
        manual_labels
    )

    counts = class_counts(
        manual_labels
    )

    if any(
        label not in GROUPS
        for label in manual_labels
    ):
        raise ValueError(
            "Invalid manual class"
        )

    if not all(
        counts[group] > 0
        for group in GROUPS
    ):
        raise ValueError(
            "Manual train must contain four classes"
        )

    if any(
        label != "moi_gioi"
        for label in weak_labels
    ):
        raise ValueError(
            "Unexpected weak label"
        )

    # Limit the influence of weak labels.

    weak_weight = 0.0

    if weak_labels:

        weak_weight = min(
            MAX_WEAK_WEIGHT,

            MAX_WEAK_MASS_RATIO
            * counts["moi_gioi"]
            / len(weak_labels)
        )

    labels = (
        manual_labels + weak_labels
    )

    base_weights = (
        [1.0] * len(manual_labels)

        + [weak_weight] * len(weak_labels)
    )

    # Balance weighted mass across classes.

    class_mass = dict.fromkeys(
        GROUPS,
        0.0
    )

    for label, weight in zip(
        labels,
        base_weights
    ):
        class_mass[label] += weight

    target_mass = (
        len(manual_labels)
        / len(GROUPS)
    )

    weights = [

        weight
        * target_mass
        / class_mass[label]

        for label, weight in zip(
            labels,
            base_weights
        )
    ]

    report = {

        "manual_samples":
            len(manual_labels),

        "weak_samples":
            len(weak_labels),

        "weak_base_weight":
            weak_weight,

        "weak_base_total_weight":

            weak_weight
            * len(weak_labels),

        "manual_class_counts":
            counts,

        "effective_class_weight": {

            group: round(
                sum(
                    w
                    for label, w in zip(
                        labels,
                        weights
                    )
                    if label == group
                ),
                6
            )

            for group in GROUPS
        }
    }

    return (
        np.asarray(weights, dtype=float),
        report
    )


# ============================================================
# 5. TRAIN LOGISTIC REGRESSION
# ============================================================

def fit_model(
    manual_rows,
    weak_rows=None,
    configuration="LR1",
    seed=RANDOM_STATE
):

    if configuration not in CONFIGURATIONS:

        raise ValueError(
            "Unknown model configuration"
        )

    weak_rows = list(
        weak_rows or []
    )

    if configuration != "LR2" and weak_rows:

        raise ValueError(
            "Weak labels are only allowed in LR2"
        )

    if configuration == "LR2" and not weak_rows:

        raise ValueError(
            "LR2 requires weak candidates"
        )

    if not manual_rows:

        raise ValueError(
            "Manual training data is empty"
        )

    manual_groups = {
        row["split_group"]
        for row in manual_rows
    }

    weak_groups = {
        row["split_group"]
        for row in weak_rows
    }

    if (
        len(manual_groups) != len(manual_rows)
        or len(weak_groups) != len(weak_rows)
        or manual_groups & weak_groups
    ):

        raise ValueError(
            "Duplicate or overlapping training groups"
        )

    names = CONFIGURATIONS[
        configuration
    ]

    manual_labels = [
        row["label"]
        for row in manual_rows
    ]

    weak_labels = [
        row["label"]
        for row in weak_rows
    ]

    weights, weight_report = (
        make_sample_weights(
            manual_labels,
            weak_labels
        )
    )

    x_manual = np.asarray(

        [
            manual_vector(row, names)
            for row in manual_rows
        ],

        dtype=float
    )

    # Fit preprocessing on MANUAL TRAIN only.

    selector = VarianceThreshold(
        threshold=0.0
    )

    x_manual_selected = (
        selector.fit_transform(x_manual)
    )

    scaler = StandardScaler()

    x_manual_scaled = (
        scaler.fit_transform(
            x_manual_selected
        )
    )

    x_train = x_manual_scaled

    if weak_rows:

        x_weak = np.asarray(

            [
                weak_vector(row, names)
                for row in weak_rows
            ],

            dtype=float
        )

        x_weak_scaled = scaler.transform(
            selector.transform(x_weak)
        )

        x_train = np.vstack([
            x_manual_scaled,
            x_weak_scaled
        ])

    y_train = (
        manual_labels + weak_labels
    )

    # Sample weights already balance classes.
    # Do not apply class_weight a second time.

    classifier = LogisticRegression(

        solver="lbfgs",

        max_iter=2000,

        C=1.0,

        random_state=seed
    )

    with warnings.catch_warnings():

        warnings.simplefilter(
            "error",
            ConvergenceWarning
        )

        classifier.fit(

            x_train,

            y_train,

            sample_weight=weights
        )

    # Combine the already fitted steps.

    pipeline = Pipeline([

        ("variance", selector),

        ("scaler", scaler),

        ("classifier", classifier)
    ])

    retained_features = [

        name

        for name, keep in zip(
            names,
            selector.get_support()
        )

        if keep
    ]

    dropped_features = [

        name

        for name, keep in zip(
            names,
            selector.get_support()
        )

        if not keep
    ]

    return {

        "schema_version": 1,

        "model_name": MODEL_NAME,

        "model_version":
            f"{MODEL_VERSION}-{configuration}",

        "configuration": configuration,

        "feature_version": FEATURE_VERSION,

        "sklearn_version": sklearn.__version__,

        "feature_names": list(names),

        "retained_features": retained_features,

        "dropped_features": dropped_features,

        "classes": [
            str(label)
            for label in classifier.classes_
        ],

        "training_report": {

            "input_feature_count": len(names),

            "retained_feature_count":
                len(retained_features),

            "dropped_feature_count":
                len(dropped_features),

            "manual_train_samples":
                len(manual_rows),

            "weak_train_samples":
                len(weak_rows),

            "total_train_samples":
                len(y_train),

            "train_class_counts":
                class_counts(y_train),

            "iterations": int(
                classifier.n_iter_.max()
            ),

            "sample_weights":
                weight_report
        },

        "pipeline": pipeline
    }


# ============================================================
# 6. EXPLAIN MODEL PREDICTION
# ============================================================

def prediction_reasons(
    artifact,
    vector,
    class_index
):

    pipeline = artifact[
        "pipeline"
    ]

    selector = pipeline.named_steps[
        "variance"
    ]

    scaler = pipeline.named_steps[
        "scaler"
    ]

    classifier = pipeline.named_steps[
        "classifier"
    ]

    transformed = scaler.transform(

        selector.transform([vector])

    )[0]

    coefficients = classifier.coef_

    # Relative contribution to predicted class
    # compared with average class coefficients.

    relative = (

        coefficients[class_index]

        - coefficients.mean(axis=0)
    )

    contributions = (
        transformed * relative
    )

    ranked = sorted(

        zip(
            artifact["retained_features"],
            contributions
        ),

        key=lambda pair: pair[1],

        reverse=True
    )

    reasons = [

        f"Đặc trưng hỗ trợ dự đoán: {name}"

        for name, contribution in ranked

        if contribution > 0.0
    ][:3]

    return reasons or [

        "Dự đoán dựa trên tổng hợp đặc trưng"
    ]


# ============================================================
# 7. PREDICT OWNER SCORE
# ============================================================

def predict_owner_model(
    artifact,
    features=None,
    texts=None,
    description=None
):

    if artifact.get(
        "feature_version"
    ) != FEATURE_VERSION:

        raise ValueError(
            "Incompatible feature version"
        )

    names = artifact["feature_names"]

    expected = CONFIGURATIONS.get(
        artifact["configuration"]
    )

    if (
        expected is None
        or tuple(names) != expected
    ):

        raise ValueError(
            "Incompatible feature schema"
        )

    values = build_features(
        features,
        texts,
        description
    )

    vector = vector_from_values(
        values,
        names
    )

    pipeline = artifact["pipeline"]

    probabilities = (
        pipeline.predict_proba([vector])[0]
    )

    classes = pipeline.named_steps[
        "classifier"
    ].classes_

    index = int(
        np.argmax(probabilities)
    )

    predicted = str(
        classes[index]
    )

    probability_map = {

        str(label): float(probability)

        for label, probability in zip(
            classes,
            probabilities
        )
    }

    owner_score = round(

        100 * probability_map["chinh_chu"],

        2
    )

    return {

        "predicted_group": predicted,

        "owner_score": owner_score,

        "reasons": prediction_reasons(
            artifact,
            vector,
            index
        ),

        "model_name":
            artifact["model_name"],

        "model_version":
            artifact["model_version"],

        "probabilities":
            probability_map
    }


# ============================================================
# 8. PUBLIC MODEL METADATA
# ============================================================

def model_metadata(artifact):

    return {

        key: value

        for key, value in artifact.items()

        if key != "pipeline"
    }
