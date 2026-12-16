
import argparse
import json
import random
import time

from pathlib import Path
from collections import Counter

from extractor import extract_information

from nlp_extractor import analyze_text

from gemini_extractor import client_from_env, extract_llm_batch, prepare_request
from owner_dataset import mask_text

from evidence_validator import (
    get_verified_evidence
)

from extraction_metrics import (
    API_FIELDS,
    EVALUATION_FIELDS,
    UNREVIEWED,
    normalize_prediction,
    validate_gold,
    evaluate_predictions,
    percentage
)


MODELS = (
    "M1_regex",
    "M2_regex_nlp",
    "M3_verified_local"
)


# ============================================================
# 1. XAY DUNG BA CAU HINH DANH GIA
# ============================================================

def predict_stages(text, backend=None):

    text = text or ""

    # M1 - Regex
    raw_regex = extract_information(
        text
    )

    m1 = normalize_prediction(
        raw_regex
    )

    # M2 - Regex + Underthesea
    raw_nlp = {

        **raw_regex,

        **analyze_text(
            text,
            backend=backend
        )
    }

    m2 = normalize_prediction(
        raw_nlp
    )

    # M3 - Bo sung cuc bo tu bang chung
    # Khong goi Gemini va khong tao
    # phan hoi Gemini gia tren du lieu that
    m3 = dict(m2)

    payload = prepare_request(
        text,
        raw_nlp
    )

    for field in payload["missing_fields"]:

        if m3[field] is not None:

            continue

        verified = get_verified_evidence(
            text,
            field
        )

        allowed = payload["evidence"].get(
            field,
            []
        )

        candidates = {

            verified[evidence]

            for evidence in allowed

            if evidence in verified
        }

        if len(candidates) == 1:

            m3[field] = next(
                iter(candidates)
            )

    return {

        "M1_regex": m1,

        "M2_regex_nlp": m2,

        "M3_verified_local": m3
    }


# ============================================================
# 2. DOC DU LIEU DW
# ============================================================

def read_listings():

    from data_loader import load_data

    listings, _, raw_count = load_data()

    listings = [

        row

        for row in listings

        if (row.get("title") or "").strip()
    ]

    return listings, raw_count


# ============================================================
# 3. XUAT MAU GAN NHAN THU CONG
# ============================================================

def export_gold_sample(
    output_path,
    per_source=50,
    seed=42
):

    if per_source <= 0:

        raise ValueError(
            "per_source must be positive"
        )

    listings, raw_count = read_listings()

    sources = (
        "chotot",
        "phongtro123"
    )

    rng = random.Random(seed)

    samples = []

    source_counts = {}

    for source in sources:

        candidates = [

            row

            for row in listings

            if row["source"] == source
        ]

        # Lay mau tai lap duoc
        candidates.sort(
            key=lambda row: row["listing_key"]
        )

        selected = rng.sample(

            candidates,

            min(per_source, len(candidates))
        )

        source_counts[source] = len(selected)

        for row in selected:

            samples.append({

                "sample_id":
                    int(row["listing_key"]),

                "source":
                    row["source"],

                "title":
                    row["title"],

                "labels": {

                    field: UNREVIEWED

                    for field in EVALUATION_FIELDS
                }
            })

    rng.shuffle(samples)

    document = {

        "schema_version": 1,

        "dataset_type": "manual_title_sample",

        "seed": seed,

        "population_size": len(listings),

        "raw_listings": raw_count,

        "sample_counts": source_counts,

        "rows": samples
    }

    output = Path(output_path)

    output.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    # Khong ghi de file da gan nhan
    with output.open(
        "x",
        encoding="utf-8"
    ) as file:

        json.dump(

            document,

            file,

            ensure_ascii=False,

            indent=2
        )

    return {

        "status": "exported",

        "sample_size": len(samples),

        "sample_counts": source_counts,

        "seed": seed,

        "output_path": str(output),

        "note": (
            "Manual labels are not filled from DW. "
            "Keep this file local."
        )
    }


# ============================================================
# 4. DANH GIA TREN TAP GAN NHAN
# ============================================================

def evaluate_labeled_rows(rows, gemini_client=None):

    if not rows:

        raise ValueError(
            "Empty evaluation dataset"
        )

    gold_rows = []

    seen_ids = set()

    # Kiem tra tat ca nhan truoc khi chay
    for row in rows:

        sample_id = row["sample_id"]

        if str(sample_id) in seen_ids:

            raise ValueError(
                "Duplicate sample ID"
            )

        seen_ids.add(str(sample_id))

        if (
            not isinstance(row["title"], str)
            or not row["title"].strip()
        ):

            raise ValueError(
                "Invalid sample text"
            )

        labels = row["labels"]

        clean_labels = {}

        for field in EVALUATION_FIELDS:

            try:

                clean_labels[field] = validate_gold(

                    field,

                    labels[field]
                )

            except (ValueError, KeyError):

                raise ValueError(

                    f"Invalid or unreviewed label: "
                    f"sample {sample_id}, "
                    f"field {field}"

                ) from None

        gold_rows.append(
            clean_labels
        )

    predictions = {

        model: []

        for model in MODELS
    }

    start = time.perf_counter()

    for row in rows:

        stages = predict_stages(
            row["title"]
        )

        for model in MODELS:

            predictions[model].append(
                stages[model]
            )

    calls = sent = 0
    if gemini_client is not None:
        combined = []
        for start_index in range(0, len(rows), 25):
            batch = rows[start_index:start_index + 25]
            items = [{"id": str(r["sample_id"]), "text": mask_text(r["title"])} for r in batch]
            results, meta = extract_llm_batch(items, gemini_client)
            calls += meta["gemini_calls"]
            sent += meta["sent_to_gemini"]
            for index, item in enumerate(items, start_index):
                local = predictions["M3_verified_local"][index]
                added = results[item["id"]]["added"]
                combined.append({**local, **{k: v for k, v in added.items() if local[k] is None}})
        predictions["M4_verified_gemini"] = combined

    return {

        "evaluated_listings": len(rows),

        "listings_by_source": dict(

            Counter(

                row["source"]

                for row in rows
            )
        ),

        "metrics_by_model": {

            model: evaluate_predictions(

                gold_rows,

                predictions[model]
            )

            for model in predictions
        },

        "elapsed_seconds": round(

            time.perf_counter() - start,

            2
        ),

        "gemini_calls": calls,
        "sent_to_gemini": sent,
        "external_requests": calls,
        "note": "M3 is local. M4 adds verified Gemini values only when available."
    }


def evaluate_gold_file(input_path, use_gemini=False):

    with Path(input_path).open(
        encoding="utf-8"
    ) as file:

        document = json.load(file)

    if document.get("schema_version") != 1:

        raise ValueError(
            "Unsupported schema version"
        )

    client = client_from_env() if use_gemini else None
    if use_gemini and client is None:
        raise ValueError("Set GEMINI_API_KEY before using --gemini")
    report = evaluate_labeled_rows(document["rows"], client)

    report["mode"] = (
        "manual_gold_evaluation"
    )

    return report


# ============================================================
# 5. DANH GIA TREN TOAN BO DU LIEU DW
# ============================================================

def evaluate_dw():

    print(
        "Dang doc du lieu PostgreSQL...",
        flush=True
    )

    listings, raw_count = read_listings()

    total = len(listings)

    stats = {

        model: {

            field: {

                "predicted": 0,

                "reference_available": 0,

                "compared": 0,

                "matched": 0,

                "unmatched": 0
            }

            for field in EVALUATION_FIELDS
        }

        for model in MODELS
    }

    fallback_eligible = 0

    verified_listing_count = 0

    added_fields = Counter()

    start = time.perf_counter()

    print(
        f"Tong so tin: {total}",
        flush=True
    )

    for index, row in enumerate(
        listings,
        start=1
    ):

        text = row["title"]

        stages = predict_stages(text)

        m2 = stages["M2_regex_nlp"]

        m3 = stages["M3_verified_local"]

        # Kiem tra dieu kien xem xet tang 3
        raw = extract_information(
            text
        )

        payload = prepare_request(
            text,
            raw
        )

        if payload["missing_fields"]:

            fallback_eligible += 1

        # Dem cac truong duoc bo sung
        added = [

            field

            for field in API_FIELDS

            if (

                m2[field] is None

                and m3[field] is not None
            )
        ]

        if added:

            verified_listing_count += 1

            added_fields.update(added)

        for model in MODELS:

            result = stages[model]

            for field in EVALUATION_FIELDS:

                predicted = result[field]

                current = stats[model][field]

                if predicted is not None:

                    current["predicted"] += 1

                # DW chi co 4 truong tham chieu
                if field not in API_FIELDS:

                    continue

                reference = row.get(field)

                if reference is None:

                    continue

                if field == "area_m2":

                    reference = float(
                        reference
                    )

                current[
                    "reference_available"
                ] += 1

                if predicted is None:

                    continue

                current["compared"] += 1

                if predicted == reference:

                    current["matched"] += 1

                else:

                    current["unmatched"] += 1

        if index % 500 == 0 or index == total:

            elapsed = (
                time.perf_counter() - start
            )

            print(

                f"Dang xu ly: {index}/{total}"

                f" | {elapsed:.2f}s",

                flush=True
            )

    for model in MODELS:

        for field in EVALUATION_FIELDS:

            current = stats[model][field]

            current["coverage_percent"] = (

                percentage(

                    current["predicted"],

                    total
                )
            )

            current["dw_match_percent"] = (

                percentage(

                    current["matched"],

                    current["compared"]
                )
            )

    return {

        "mode": "dw_reference_evaluation",

        "total_listings": total,

        "raw_listings": raw_count,

        "metrics_by_model": stats,

        "fallback_eligible_listings":
            fallback_eligible,

        "fallback_eligible_percent":
            percentage(
                fallback_eligible,
                total
            ),

        "verified_local_listings":
            verified_listing_count,

        "added_fields":
            dict(added_fields),

        "gemini_calls": 0,

        "external_requests": 0,

        "elapsed_seconds": round(

            time.perf_counter() - start,

            2
        ),

        "note": (
            "DW match rate is not gold accuracy, "
            "Precision, Recall or F1."
        )
    }


# ============================================================
# 6. TAP DU LIEU GIA LAP
# ============================================================

def make_demo_row(
    sample_id,
    title,
    price=None,
    area=None,
    property_type=None,
    bedrooms=None,
    owner_name=None,
    address=None
):

    return {

        "sample_id": sample_id,

        "source": "synthetic",

        "title": title,

        "labels": {

            "price_vnd": price,

            "area_m2": area,

            "property_type": property_type,

            "bedrooms": bedrooms,

            "owner_name": owner_name,

            "address": address
        }
    }


def evaluate_demo():

    rows = [

        make_demo_row(

            1,

            "Phòng trọ 25m2, giá 3tr5, 1PN",

            price=3500000,

            area=25.0,

            property_type="phong_tro",

            bedrooms=1
        ),

        make_demo_row(

            2,

            "Chung cư 45m2, "
            "giá ba triệu rưỡi, "
            "hai phòng ngủ.",

            price=3500000,

            area=45.0,

            property_type="chung_cu",

            bedrooms=2
        ),

        make_demo_row(

            3,

            "Cho thuê phòng trọ, "
            "giá 3-5 triệu, "
            "diện tích 25-30m2",

            property_type="phong_tro"
        ),

        make_demo_row(

            4,

            "Chủ nhà: Nguyễn Văn A\n"
            "Địa chỉ: Cầu Giấy, Hà Nội\n"
            "Cho thuê căn hộ",

            property_type="chung_cu",

            owner_name="Nguyễn Văn A",

            address="Cầu Giấy, Hà Nội"
        ),

        make_demo_row(

            5,

            "Cho thuê nhà riêng, "
            "giá 8tr, 0PN",

            price=8000000,

            property_type="nha_nguyen_can",

            bedrooms=0
        ),

        make_demo_row(

            6,

            "Cho thuê gấp"
        )
    ]

    report = evaluate_labeled_rows(
        rows
    )

    report["mode"] = (
        "synthetic_demo"
    )

    report["warning"] = (
        "Synthetic examples only. "
        "Not representative of real-world quality."
    )

    return report


# ============================================================
# 7. CHUONG TRINH CHINH
# ============================================================

def main():

    parser = argparse.ArgumentParser(

        description="Evaluate extraction models"
    )

    commands = parser.add_subparsers(

        dest="command",

        required=True
    )

    commands.add_parser("demo")

    commands.add_parser("dw")

    export = commands.add_parser(
        "export"
    )

    export.add_argument(

        "--output",

        required=True
    )

    export.add_argument(

        "--per-source",

        type=int,

        default=50
    )

    export.add_argument(

        "--seed",

        type=int,

        default=42
    )

    evaluate = commands.add_parser(
        "evaluate"
    )

    evaluate.add_argument(

        "--input",

        required=True
    )

    evaluate.add_argument("--gemini", action="store_true",
                          help="Call Gemini only for missing fields with permitted evidence")
    args = parser.parse_args()

    print("=" * 60)

    print(
        "COMMIT 15 - EXTRACTION EVALUATION"
    )

    print("=" * 60)

    if args.command == "demo":

        report = evaluate_demo()

    elif args.command == "dw":

        report = evaluate_dw()

    elif args.command == "export":

        report = export_gold_sample(

            output_path=args.output,

            per_source=args.per_source,

            seed=args.seed
        )

    else:

        report = evaluate_gold_file(
            args.input, use_gemini=args.gemini
        )

    print("=" * 60)

    print("KET QUA DANH GIA")

    print("=" * 60)

    print(

        json.dumps(

            report,

            ensure_ascii=False,

            indent=4
        )
    )


if __name__ == "__main__":

    main()

