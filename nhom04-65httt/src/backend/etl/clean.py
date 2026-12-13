"""Làm sạch văn bản: bỏ HTML, ký tự điều khiển, chuẩn hóa Unicode tiếng Việt."""
import html
import re
import unicodedata

TAG_RE = re.compile(r"<[^>]+>")
CTRL_RE = re.compile(r"[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f​-‏﻿]")
EMOJI_RE = re.compile("[\U0001F000-\U0001FAFF☀-➿️]")
SPACE_RE = re.compile(r"[ \t ]+")
HANOI_RE = re.compile(r"h[aà]\s*n[oộ]i|hanoi", re.IGNORECASE)


def clean_text(text: str | None) -> str | None:
    """Bỏ thẻ HTML, giải mã &amp;..., bỏ emoji và ký tự điều khiển, chuẩn hóa NFC."""
    if not text:
        return None
    text = html.unescape(TAG_RE.sub(" ", str(text)))
    # Dựng sẵn (NFC): tránh "ộ" bị lưu thành "o" + dấu rời làm hỏng so khớp
    text = unicodedata.normalize("NFC", text)
    text = CTRL_RE.sub("", EMOJI_RE.sub(" ", text))
    lines = [SPACE_RE.sub(" ", ln).strip() for ln in text.splitlines()]
    text = "\n".join(ln for ln in lines if ln)
    return text or None


def fold(text: str | None) -> str:
    """Chữ thường, bỏ dấu, đ -> d: dùng cho so khớp từ khóa."""
    if not text:
        return ""
    text = unicodedata.normalize("NFD", text.lower()).replace("đ", "d")
    return "".join(ch for ch in text if unicodedata.category(ch) != "Mn")


def is_hanoi(*texts: str | None) -> bool:
    return any(t and HANOI_RE.search(unicodedata.normalize("NFC", t)) for t in texts)
