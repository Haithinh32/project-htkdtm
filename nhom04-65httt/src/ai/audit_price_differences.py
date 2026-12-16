"""Aggregate price differences without exporting listing text or identifiers."""
from collections import Counter
import re

from data_loader import load_data
from extractor import extract_information
from preprocessing import normalize_text


def diagnose(text, price, reference):
    """Heuristic triage, never a ground-truth label."""
    if reference < 1000:
        return "tiny_dw_value"
    if re.search(r"\b\d+[.,]\d{3}\s*k\b", text) and price * 1000 == reference:
        return "thousands_k"
    if price < 1000:
        return "address_unit"
    if price == 1000 and re.search(r"\b1k\b", text):
        return "room_layout"
    if re.search(r"/\s*(?:số|kwh)\b", text):
        return "utility"
    if re.search(r"/\s*(?:ngày|đêm|giờ|năm|tuần)\b", text):
        return "non_monthly"
    if re.search(r"\b(?:tặng|hỗ trợ|giảm|lì xì|khuyến m[ạã]i|ra lộc|ưu đãi|tháng đầu|cọc)\b", text):
        return "promotion_or_deposit"
    if re.search(r"/\s*(?:phòng|người|ng|giường)\b", text):
        return "per_room_or_person"
    if abs(price - reference) <= reference * 0.1:
        return "within_10_percent"
    return "unresolved"


def audit(rows):
    counts = Counter()
    for row in rows:
        title = row.get("title") or ""
        price = extract_information(title)["price_vnd"]
        reference = row.get("price_vnd")
        if price is None or reference is None:
            continue
        reason = "matched" if price == reference else diagnose(normalize_text(title), price, reference)
        counts[reason] += 1
    return {"total": len(rows), "compared": counts.total(),
            "mismatches": counts.total() - counts["matched"], "counts": dict(counts)}


if __name__ == "__main__":
    print(audit(load_data()[0]))
