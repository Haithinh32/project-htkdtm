"""Số điện thoại: chuẩn hóa, băm có salt (cho kho dw), mã hóa (cho ops.contact).

Kho dw KHÔNG BAO GIỜ chứa SĐT dạng rõ: chỉ có phone_hash.
"""
import hashlib
import re

import phonenumbers

from config import settings

CANDIDATE_RE = re.compile(r"(?:\+?84|0)(?:[\s.\-]?\d){8,10}")


def mask_phone(text: str | None) -> str:
    """Che mọi chuỗi giống SĐT thành [SĐT] (trước khi xuất gán nhãn hoặc gửi sang API/LLM)."""
    return CANDIDATE_RE.sub("[SĐT]", text or "")


def normalize_phone(raw: str | None) -> str | None:
    """Trả về dạng E.164 (+849xxxxxxxx) nếu là số Việt Nam hợp lệ, ngược lại None."""
    if not raw:
        return None
    digits = re.sub(r"[^\d+]", "", str(raw))
    if digits.startswith("84") and not digits.startswith("+"):
        digits = "+" + digits
    try:
        num = phonenumbers.parse(digits, "VN")
    except phonenumbers.NumberParseException:
        return None
    if num.country_code != 84 or not phonenumbers.is_valid_number(num):
        return None
    return phonenumbers.format_number(num, phonenumbers.PhoneNumberFormat.E164)


def extract_phones(text: str | None) -> list[str]:
    """Tìm mọi SĐT hợp lệ trong văn bản (mô tả tin), đã chuẩn hóa, không trùng."""
    found = []
    for m in CANDIDATE_RE.finditer(text or ""):
        phone = normalize_phone(m.group(0))
        if phone and phone not in found:
            found.append(phone)
    return found


def phone_hash(phone_e164: str, salt: str | None = None) -> str:
    salt = settings.phone_hash_salt if salt is None else salt
    if not salt:
        raise RuntimeError("Chưa đặt PHONE_HASH_SALT trong .env")
    return hashlib.sha256(f"{salt}:{phone_e164}".encode()).hexdigest()


def upsert_contact(conn, phone_e164: str) -> str:
    """Lưu bản mã hóa vào ops.contact (pgp_sym_encrypt), trả về phone_hash."""
    if not settings.phone_enc_key:
        raise RuntimeError("Chưa đặt PHONE_ENC_KEY trong .env")
    h = phone_hash(phone_e164)
    conn.execute(
        """
        INSERT INTO ops.contact (phone_hash, phone_enc)
        VALUES (%s, pgp_sym_encrypt(%s, %s))
        ON CONFLICT (phone_hash) DO UPDATE SET last_seen_at = now()
        """,
        (h, phone_e164, settings.phone_enc_key),
    )
    return h
