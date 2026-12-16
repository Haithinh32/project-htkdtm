"""Prepare private manual review and run label-free checks on RAW excerpts."""
import argparse
from collections import Counter
import json
import random

from evaluate_extraction import predict_stages
from extractor import extract_information
from gemini_extractor import prepare_request
from evidence_validator import find_evidence, get_verified_evidence
from extraction_metrics import API_FIELDS, EVALUATION_FIELDS, UNREVIEWED
from owner_dataset import SOURCES, mask_text, read_json, write_json


def export_excerpts(manifest, output, per_source=50, seed=42):
    """Do not join an arbitrary title to the latest description of a poster."""
    if per_source <= 0:
        raise ValueError("per_source must be positive")
    rng = random.Random(seed)
    rows = []
    seen = set()
    for source in SOURCES:
        pool = []
        for record in manifest["rows"]:
            if record["source"] != source:
                continue
            text = mask_text(record.get("description"))
            if not text or text.casefold() in seen:
                continue
            seen.add(text.casefold())
            pool.append(text)
        if len(pool) < per_source:
            raise ValueError(f"Not enough distinct descriptions for {source}")
        for text in rng.sample(pool, per_source):
            rows.append({"source": source, "title": text,
                         "labels": dict.fromkeys(EVALUATION_FIELDS, UNREVIEWED)})
    rng.shuffle(rows)
    for i, row in enumerate(rows, 1):
        row["sample_id"] = i
    write_json(output, {"schema_version": 1, "dataset_type": "manual_raw_excerpt_v4",
                        "text_field": "title", "seed": seed, "rows": rows})
    return dict(Counter(row["source"] for row in rows))


def audit(rows):
    if not rows:
        raise ValueError("No excerpts")
    rejected = Counter()
    candidates = Counter()
    coverage = {}
    missing = eligible = 0
    for row in rows:
        text = row["title"]
        stages = predict_stages(text)
        for name, values in stages.items():
            counts = coverage.setdefault(name, Counter())
            counts.update({field: int(values[field] is not None) for field in EVALUATION_FIELDS})
        missing += any(stages["M2_regex_nlp"][f] is None for f in API_FIELDS)
        known = {**extract_information(text), **{
            k: v for k, v in stages["M3_verified_local"].items() if v is not None
        }}
        eligible += bool(prepare_request(text, known)["missing_fields"])
        for field in API_FIELDS:
            found = set(find_evidence(text, field))
            valid = get_verified_evidence(text, field)
            candidates[field] += len(found)
            rejected[field] += len(found.difference(valid))
    return {"samples": len(rows), "coverage_counts": coverage, "missing_after_m2": missing,
            "candidate_spans": candidates, "rejected_spans": rejected, "eligible_for_gemini": eligible, "gemini_calls": 0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", help="Generate a new local file from V4 before auditing")
    parser.add_argument("--input", required=True, help="Private manual review JSON")
    args = parser.parse_args()
    if args.manifest:
        print(export_excerpts(read_json(args.manifest), args.input))
    print(json.dumps(audit(read_json(args.input)["rows"]), indent=2))
