"""Compare V5 against deployed LR2 on current DW listings, without writing scores."""
from collections import Counter

from evaluate_owner_v5 import load_v5
from model_registry import file_fingerprint, load_registry
from owner_dataset import eligible_rows, read_json, read_posters


def compare_live(v4, out):
    comparison = read_json(out / "comparison.json")
    if file_fingerprint(out / "LR5.joblib") != comparison["sha256"]:
        raise ValueError("Candidate changed since evaluation")
    model, _ = load_v5(out)
    current = load_registry(v4, "LR2")
    if current.model_version != comparison["v4_version"]:
        raise ValueError("Reference model changed")
    rows = eligible_rows(read_posters())
    if not rows:
        raise ValueError("No eligible posters")
    old = [current.predict(r["source"], r["features"], r["texts"],
                           r.get("description"))["predicted_group"] for r in rows]
    new = model.predict(rows).tolist()
    return {"rows": len(rows), "LR2": dict(Counter(old)), "LR5": dict(Counter(new)),
            "agreements": sum(a == b for a, b in zip(old, new, strict=True)),
            "both_owner": sum(a == b == "chinh_chu" for a, b in zip(old, new, strict=True))}


if __name__ == "__main__":
    import argparse
    from pathlib import Path

    parser = argparse.ArgumentParser()
    parser.add_argument("--v4", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    print(compare_live(args.v4, args.out))
