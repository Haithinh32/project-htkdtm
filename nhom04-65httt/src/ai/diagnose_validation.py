
import json

from collections import Counter

from data_loader import load_data

from extraction_pipeline import extract_with_nlp

from gemini_extractor import prepare_request

from evidence_validator import (
    PARSERS,
    CLAUSE_SEPARATOR,
    find_evidence,
    valid_clause,
    parse_evidence,
    get_verified_evidence
)

from housing_extractor import fold_text


# 1. Xac dinh nguyen nhan tu choi
def diagnose_field(text, field):

    if field not in PARSERS:

        return "unsupported_field"

    source_evidence = set(
        find_evidence(text, field)
    )

    if not source_evidence:

        return "no_source_evidence"

    clauses = CLAUSE_SEPARATOR.split(
        text
    )

    verified = {}

    for raw_clause in clauses:

        clause = fold_text(
            raw_clause
        )

        candidates = find_evidence(
            clause,
            field
        )

        if not candidates:

            continue

        if len(candidates) != 1:

            return "multiple_candidates"

        evidence = candidates[0]

        if not valid_clause(
            field,
            clause,
            evidence
        ):

            return "context_rule_rejected"

        value = parse_evidence(
            field,
            evidence
        )

        if value is None:

            return "unsupported_value_format"

        verified[evidence] = value

    if set(verified) != source_evidence:

        return "clause_split_mismatch"

    if len(set(verified.values())) != 1:

        return "conflicting_values"

    if get_verified_evidence(text, field):

        return "accepted"

    return "other_rejection"


# 2. Chay chan doan tren du lieu DW
def diagnose_validation():

    print(
        "Dang doc du lieu PostgreSQL...",
        flush=True
    )

    listings, _, _ = load_data()

    total = len(listings)

    reasons = Counter()

    reasons_by_field = {}

    candidate_listings = 0

    candidate_fields = 0

    errors = 0

    for index, row in enumerate(
        listings,
        start=1
    ):

        title = (
            row.get("title") or ""
        ).strip()

        try:

            result = extract_with_nlp(
                title
            )

            payload = prepare_request(
                title,
                result
            )

            fields = payload[
                "missing_fields"
            ]

            if fields:

                candidate_listings += 1

            for field in fields:

                candidate_fields += 1

                reason = diagnose_field(
                    title,
                    field
                )

                reasons[reason] += 1

                if field not in reasons_by_field:

                    reasons_by_field[field] = (
                        Counter()
                    )

                reasons_by_field[field][reason] += 1

        except Exception as error:

            errors += 1

            print(
                f"Loi ban ghi {index}: "
                f"{type(error).__name__}",
                flush=True
            )

        if index % 500 == 0 or index == total:

            print(
                f"Dang xu ly: {index}/{total}",
                flush=True
            )

    return {

        "total_listings": total,

        "candidate_listings":
            candidate_listings,

        "candidate_fields":
            candidate_fields,

        "diagnostic_reasons":
            dict(reasons),

        "reasons_by_field": {

            field: dict(counts)

            for field, counts
            in reasons_by_field.items()
        },

        "processing_errors":
            errors,

        "external_requests": 0
    }


if __name__ == "__main__":

    print("=" * 60)

    print(
        "COMMIT 14 - DIAGNOSE VALIDATION"
    )

    print("=" * 60)

    report = diagnose_validation()

    print("=" * 60)

    print(
        "KET QUA CHAN DOAN"
    )

    print("=" * 60)

    print(
        json.dumps(
            report,
            ensure_ascii=False,
            indent=4
        )
    )
