"""Tune V5 on the locked V4 training groups. No weak text is available."""
import argparse
from itertools import product
from pathlib import Path

import joblib
import numpy as np
import sklearn
from scipy.sparse import hstack
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline

from evaluate_owner_models import complete_metrics, restore_test_rows
from owner_dataset import read_json, write_json
from owner_model import fit_model, predict_owner_model
from owner_v5_features import NAMES, VERSION, feature_pipeline
from train_owner_model import dataset_digest


def dataset(gold, v4):
    split = read_json(v4 / "split.json")
    train, test, weak = restore_test_rows(
        read_json(gold / "manifest.json"), read_json(gold / "owner_gold.json"),
        split, read_json(gold / "weak_v4.json"))
    return train, test, weak, dataset_digest(split)


def classifier(c, balance):
    return LogisticRegression(C=c, class_weight=balance, max_iter=1500, random_state=42)


def weighted(matrix, weight):
    return hstack([matrix[:, :len(NAMES)], matrix[:, len(NAMES):] * weight], format="csr")


def tune(rows, weak, seeds=(42, 43, 44)):
    y = np.array([r["label"] for r in rows])
    groups = [r["split_group"] for r in rows]
    if set(groups).intersection(r["split_group"] for r in weak):
        raise ValueError("Weak group overlap")
    grid = list(product((1, 4, 12), (0.1, 1, 10), (None, "balanced")))
    scores = {params: [] for params in grid}
    reference = []
    for seed in seeds:
        folds = StratifiedGroupKFold(5, shuffle=True, random_state=seed)
        outputs = {p: np.empty(len(y), dtype=object) for p in grid}
        base = np.empty(len(y), dtype=object)
        for tr, va in folds.split(rows, y, groups):
            train = [rows[i] for i in tr]
            valid = [rows[i] for i in va]
            v4 = fit_model(train, configuration="LR2", weak_rows=weak, seed=42)
            base[va] = [predict_owner_model(v4, r["features"], r["texts"],
                                            r.get("description"))["predicted_group"] for r in valid]
            features = feature_pipeline()
            x = features.fit_transform(train).tocsr()
            z = features.transform(valid).tocsr()
            for w, c, b in grid:
                model = classifier(c, b).fit(weighted(x, w), y[tr])
                outputs[w, c, b][va] = model.predict(weighted(z, w))
        for params, pred in outputs.items():
            scores[params].append(complete_metrics(y.tolist(), pred.tolist())["macro_f1_percent"])
        reference.append(complete_metrics(y.tolist(), base.tolist())["macro_f1_percent"])
    ranked = sorted([dict(text_weight=w, C=c, balance=b, folds=values,
                          mean=round(float(np.mean(values)), 3))
                     for (w, c, b), values in scores.items()], key=lambda p: -p["mean"])
    return {"seeds": list(seeds), "lr2": reference, "lr2_mean": round(float(np.mean(reference)), 3),
            "best": ranked[0], "grid": ranked}


def fit(rows, params):
    features = feature_pipeline()
    features.set_params(transformer_weights={"text": params["text_weight"]})
    model = Pipeline([("features", features),
                      ("classifier", classifier(params["C"], params["balance"]))])
    return model.fit(rows, [r["label"] for r in rows])


def paths():
    parser = argparse.ArgumentParser()
    for arg in ("gold", "v4", "out"):
        parser.add_argument("--" + arg, required=True, type=Path)
    return parser.parse_args()


if __name__ == "__main__":
    args = paths()
    args.out.mkdir(parents=True, exist_ok=True)
    if any((args.out / name).exists() for name in ("cv.json", "LR5.joblib")):
        raise FileExistsError("Use a new output directory")
    rows, _, weak, digest = dataset(args.gold, args.v4)
    report = tune(rows, weak)
    report.update(split_digest=digest, train_size=len(rows), sklearn=sklearn.__version__, version=VERSION)
    print({k: v for k, v in report.items() if k != "grid"})
    joblib.dump({"pipeline": fit(rows, report["best"]), "report": report}, args.out / "LR5.joblib")
    write_json(args.out / "cv.json", report)
