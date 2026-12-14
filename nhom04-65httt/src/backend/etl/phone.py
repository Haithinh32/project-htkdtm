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


def mask_phone_url(url: str | None) -> str | None:
    """Che SĐT nằm trong đường dẫn (slug Phongtro123 "...-lh-09xxxxxxxx-pr700879.html").

    Phongtro123 nhận diện tin theo mã pr..., nên link đã che vẫn mở đúng tin.
    """
    return CANDIDATE_RE.sub("sdt", url) if url else url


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
    # Số đã yêu cầu xóa (jobs/retention.py) giữ phone_enc rỗng: ON CONFLICT không ghi lại bản mã hóa
    conn.execute(
        """
        INSERT INTO ops.contact (phone_hash, phone_enc)
        VALUES (%s, pgp_sym_encrypt(%s, %s))
        ON CONFLICT (phone_hash) DO UPDATE SET last_seen_at = now()
        """,
        (h, phone_e164, settings.phone_enc_key),
    )
    return h


def delete_requested(conn, phone_hash_value: str | None) -> bool:
    """Chủ nhà của số này đã yêu cầu xóa dữ liệu chưa."""
    if not phone_hash_value:
        return False
    row = conn.execute(
        "SELECT delete_requested_at IS NOT NULL AS flagged FROM ops.contact WHERE phone_hash = %s",
        (phone_hash_value,),
    ).fetchone()
    return bool(row and (row["flagged"] if isinstance(row, dict) else row[0]))
