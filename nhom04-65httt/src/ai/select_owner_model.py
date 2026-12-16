"""Choose a pilot configuration by out-of-fold macro F1 on manual training rows."""
import argparse
from collections import Counter
from pathlib import Path

from sklearn.model_selection import StratifiedGroupKFold

from evaluate_owner_models import complete_metrics, restore_test_rows
from owner_dataset import read_json
from owner_model import predict_owner_model
from train_owner_model import fit_configurations


def select_configuration(rows, weak, seed=42):
    labels = [row["label"] for row in rows]
    groups = [row["split_group"] for row in rows]
    if len(set(groups)) != len(groups):
        raise ValueError("Expected one manual sample per group")
    if set(groups) & {row["split_group"] for row in weak}:
        raise ValueError("Overlapping manual and weak groups")
    folds = min(5, min(Counter(labels).values()))
    if folds < 2:
        raise ValueError("Not enough examples per class")
    splitter = StratifiedGroupKFold(folds, shuffle=True, random_state=seed)
    predictions = {}
    for train, valid in splitter.split(rows, labels, groups):
        artifacts = fit_configurations([rows[i] for i in train], weak, seed)
        for name, artifact in artifacts.items():
            output = predictions.setdefault(name, [None] * len(rows))
            for i in valid:
                row = rows[i]
                output[i] = predict_owner_model(
                    artifact, row["features"], row["texts"], row.get("description")
                )["predicted_group"]
    scores = {name: complete_metrics(labels, pred)["macro_f1_percent"]
              for name, pred in predictions.items()}
    return {"folds": folds, "manual_rows": len(rows), "macro_f1_percent": scores,
            "selected": max(scores, key=scores.get)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--gold", required=True)
    parser.add_argument("--models", type=Path, required=True)
    parser.add_argument("--weak")
    args = parser.parse_args()
    train, _, weak = restore_test_rows(
        read_json(args.manifest), read_json(args.gold), read_json(args.models / "split.json"),
        read_json(args.weak) if args.weak else None,
    )
    print(select_configuration(train, weak))
