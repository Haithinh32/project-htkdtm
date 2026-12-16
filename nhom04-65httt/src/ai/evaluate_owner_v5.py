"""Compare a frozen V5 pipeline with the V4 registry on the same held-out groups."""
import joblib
import sklearn

from evaluate_owner_models import complete_metrics
from model_registry import file_fingerprint, load_registry
from owner_dataset import read_json, write_json
from owner_v5_features import VERSION
from train_owner_v5 import dataset, paths


def load_v5(folder):
    report = read_json(folder / "cv.json")
    if report["sklearn"] != sklearn.__version__ or report["version"] != VERSION:
        raise ValueError("Incompatible V5 environment")
    artifact = joblib.load(folder / "LR5.joblib")
    if artifact["report"] != report:
        raise ValueError("Mismatched V5 report")
    return artifact["pipeline"], report


def checks(cv, old, new):
    def precision(m):
        return m["metrics_by_group"]["chinh_chu"]["precision_percent"] or 0

    return {
        "cv_macro_f1": cv["best"]["mean"] > cv["lr2_mean"],
        "test_macro_f1": new["macro_f1_percent"] > old["macro_f1_percent"],
        "accuracy": new["overall_accuracy_percent"] >= old["overall_accuracy_percent"],
        "owner_precision": precision(new) >= precision(old),
    }


def compare(gold, v4, out):
    _, test, _, digest = dataset(gold, v4)
    model, cv = load_v5(out)
    if cv["split_digest"] != digest:
        raise ValueError("V5 split does not match V4")
    reference = load_registry(v4, "LR2")
    labels = [row["label"] for row in test]
    pred = [reference.predict(row["source"], row["features"], row["texts"],
                              row.get("description"))["predicted_group"] for row in test]
    old = complete_metrics(labels, pred)
    new = complete_metrics(labels, model.predict(test).tolist())
    decisions = checks(cv, old, new)
    return {"LR2": old, "LR5": new, "checks": decisions, "eligible": all(decisions.values()),
            "split_digest": digest, "v4_version": reference.model_version,
            "sha256": file_fingerprint(out / "LR5.joblib")}


if __name__ == "__main__":
    args = paths()
    result = compare(args.gold, args.v4, args.out)
    write_json(args.out / "comparison.json", result)
    print(result["checks"], result["LR5"]["metrics_by_group"])
    print(result["LR5"]["overall_accuracy_percent"], result["LR5"]["macro_f1_percent"])
