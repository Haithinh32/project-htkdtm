"""Gemini phân loại người đăng (chính chủ / môi giới / pass phòng / vận hành mini).

Gemini là bộ quyết định khi chưa triển khai Logistic Regression (xem etl/owner_decision.py).
Hỏi MỌI người đăng còn tin mà chưa có kết quả Gemini hay Logistic Regression, kể cả người baseline
từ khóa đã xếp: baseline chỉ dò chữ "chính chủ", không xét hành vi, nên môi giới ghi "chính chủ"
vẫn bị xếp là chính chủ. Người baseline xếp chính chủ được hỏi trước (họ sắp thành lead).
Gửi Gemini theo lô:
- chỉ đặc trưng hành vi (số tin, số khu vực, số loại hình, số tin đang hiển thị, tin công ty)
  và tối đa 5 tiêu đề đã che SĐT; KHÔNG gửi tên, SĐT, mã băm, đường dẫn.
- id trong lô là số thứ tự 0..n-1, không phải poster_key.
Kết quả ghi dw.fact_owner_score với mô hình "gemini_owner" (version = tên model Gemini)
và cập nhật dim_poster.poster_group. Gemini trả "chua_ro" thì vẫn ghi nhận đã hỏi
(predicted_group = chua_xac_dinh) để lượt sau không hỏi lại.

GEMINI_API_KEY trống -> bỏ qua. Hết hạn mức miễn phí -> dừng, lượt sau chạy tiếp.

    python -m etl.owner_gemini [--limit N] [--batch 40]
"""
import argparse
import json
import logging
import os
import re
import time
from datetime import datetime

import httpx

import db
from config import settings
from etl.load import Loader
from etl.normalize import VN_TZ
from etl.owner_decision import LEAD_DECIDERS, refresh_all, refresh_poster_group
from etl.phone import mask_phone

log = logging.getLogger(__name__)

GEMINI_MODEL_NAME = "gemini_owner"          # tên trong dw.dim_model
UNKNOWN = "chua_xac_dinh"
GROUPS = ("chinh_chu", "moi_gioi", "pass_phong", "van_hanh_mini")
ANSWERS = (*GROUPS, "chua_ro")
API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
MAX_TITLES = 5
MAX_TITLE_LEN = 200
DEFAULT_BATCH = 40
MIN_INTERVAL_S = 6.0                         # hạn mức miễn phí tính theo yêu cầu và token mỗi phút
MAX_RETRIES = 8
OVERLOAD_SWITCH = 2                          # số lần 503 trước khi đổi sang model dự phòng

PROMPT = """Bạn phân loại NGƯỜI ĐĂNG tin cho thuê nhà ở Hà Nội (Chợ Tốt, Phongtro123) để tìm chủ nhà
chính chủ. Mỗi người đăng có đặc trưng hành vi và vài tiêu đề tin (SĐT đã che).

Nhóm:
- chinh_chu: chủ nhà tự đăng 1 vài căn của mình (ít tin, ít khu vực, lời lẽ "nhà tôi", "chính chủ", "không qua môi giới").
- moi_gioi: môi giới / sàn: nhiều tin ở nhiều quận, nhiều loại hình, văn phong quảng cáo, "hoa hồng", tin công ty.
- pass_phong: người thuê nhượng lại phòng, tìm người ở ghép, "pass phòng", "ở ghép", "tìm bạn".
- van_hanh_mini: đơn vị vận hành chuỗi chung cư mini / căn hộ dịch vụ: nhiều phòng cùng tòa hoặc cùng thương hiệu.
- chua_ro: không đủ căn cứ.

Đặc trưng: n_listings = số tin trong kho, n_locations = số phường khác nhau, n_property_types = số loại hình,
source_active_ads = số tin đang hiển thị trên trang nguồn (Chợ Tốt), is_company_ad = tin đăng dạng công ty.
Gợi ý: 1-2 tin, 1 khu vực, không có dấu hiệu quảng cáo thường là chinh_chu; >= 5 tin ở nhiều phường
thường là moi_gioi. Chỉ trả chua_ro khi thật sự mâu thuẫn hoặc không có tiêu đề.

owner_score: 0-100, khả năng người này là chủ nhà chính chủ.
reason: lý do ngắn bằng tiếng Việt (tối đa 15 từ), không chép tên người, SĐT.
Trả đúng một phần tử cho mỗi id.

Dữ liệu:
"""

RESPONSE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "items": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "id": {"type": "INTEGER"},
                    "group": {"type": "STRING", "enum": list(ANSWERS)},
                    "owner_score": {"type": "NUMBER"},
                    "reason": {"type": "STRING"},
                },
                "required": ["id", "group", "owner_score", "reason"],
            },
        },
    },
    "required": ["items"],
}

CANDIDATE_SQL = """
SELECT p.poster_key, s.code AS source, p.n_listings, p.n_locations, p.n_property_types,
       p.source_active_ads, p.is_company_ad,
       (SELECT array_agg(t) FROM (
            SELECT f.title AS t FROM dw.fact_listing f
            WHERE f.poster_key = p.poster_key AND f.title IS NOT NULL
            ORDER BY f.updated_at DESC LIMIT %(k)s) x) AS titles
FROM dw.dim_poster p
JOIN dw.dim_source s ON s.source_key = p.source_key
WHERE EXISTS (SELECT 1 FROM dw.fact_listing f WHERE f.poster_key = p.poster_key)
  -- đã có Gemini hoặc Logistic Regression (quyền cao hơn) thì không hỏi lại
  AND NOT EXISTS (SELECT 1 FROM dw.fact_owner_score fs
                  JOIN dw.dim_model m ON m.model_key = fs.model_key
                  WHERE fs.poster_key = p.poster_key AND m.name = ANY(%(deciders)s))
-- Mỗi lượt chỉ hỏi được %(limit)s người: ưu tiên người có thể thành lead (có SĐT + tin còn hiển thị đăng trong
-- NEW_LEAD_MAX_AGE_DAYS ngày), rồi người còn tin hiển thị; người chỉ còn tin hết hạn để sau. Không ưu tiên thì
-- lượt đầu sau khi thu thập toàn bộ dùng hết lượt cho người đăng tin cũ, chủ nhà mới chưa được chấm nên chưa có lead.
ORDER BY (EXISTS (SELECT 1 FROM ops.contact c WHERE c.phone_hash = p.phone_hash)
          AND EXISTS (SELECT 1 FROM dw.fact_listing f JOIN dw.dim_time t ON t.date_key = f.posted_date_key
                      WHERE f.poster_key = p.poster_key AND f.is_active
                        AND t.full_date >= current_date - %(lead_days)s)) DESC,
         EXISTS (SELECT 1 FROM dw.fact_listing f WHERE f.poster_key = p.poster_key AND f.is_active) DESC,
         (p.poster_group = 'chinh_chu') DESC, p.n_listings DESC, p.poster_key
LIMIT %(limit)s
"""
LEAD_DAYS = int(os.getenv("NEW_LEAD_MAX_AGE_DAYS", "14"))


class QuotaExhausted(Exception):
    """Hết hạn mức (theo ngày) của Gemini: dừng lượt, lượt sau chạy tiếp."""


def poster_payload(idx: int, row: dict) -> dict:
    """Dữ liệu gửi Gemini cho 1 người đăng: không tên, không SĐT, không khóa trong kho."""
    titles = [mask_phone(t)[:MAX_TITLE_LEN] for t in (row.get("titles") or []) if t]
    return {
        "id": idx,
        "source": row["source"],
        "n_listings": row["n_listings"],
        "n_locations": row["n_locations"],
        "n_property_types": row["n_property_types"],
        "source_active_ads": row["source_active_ads"],
        "is_company_ad": row["is_company_ad"],
        "titles": titles[:MAX_TITLES],
    }


def parse_items(data: dict, n: int) -> dict[int, dict]:
    """Lấy kết quả hợp lệ theo id (0..n-1); bỏ phần tử sai định dạng."""
    out: dict[int, dict] = {}
    for it in data.get("items") or []:
        try:
            idx = int(it["id"])
            group = str(it["group"])
            score = float(it["owner_score"])
        except (KeyError, TypeError, ValueError):
            continue
        if not 0 <= idx < n or group not in ANSWERS or idx in out:
            continue
        reason = re.sub(r"\s+", " ", str(it.get("reason") or "")).strip()[:150]
        out[idx] = {"group": group, "owner_score": max(0.0, min(100.0, score)), "reason": reason}
    return out


class GeminiClient:
    def __init__(self, api_key: str | None = None, model: str | None = None, fallback_model: str | None = None,
                 transport: httpx.BaseTransport | None = None, min_interval: float = MIN_INTERVAL_S):
        self.api_key = settings.gemini_api_key if api_key is None else api_key
        self.model = model or settings.gemini_model
        # Model dự phòng khi model chính quá tải (503); trùng model chính thì không dùng
        fallback = settings.gemini_fallback_model if fallback_model is None else fallback_model
        self.models = [self.model] + ([fallback] if fallback and fallback != self.model else [])
        self.enabled = bool(self.api_key)
        self.min_interval = min_interval
        self._last = 0.0
        self._client = httpx.Client(timeout=120, transport=transport) if self.enabled else None
        self.calls = 0

    def _wait(self) -> None:
        gap = self.min_interval - (time.monotonic() - self._last)
        if gap > 0:
            time.sleep(gap)
        self._last = time.monotonic()

    def classify(self, posters: list[dict]) -> tuple[dict, str]:
        """Trả (kết quả JSON, tên model đã trả lời)."""
        body = {
            "contents": [{"role": "user", "parts": [
                {"text": PROMPT + json.dumps(posters, ensure_ascii=False)}]}],
            "generationConfig": {
                "temperature": 0,
                "responseMimeType": "application/json",
                "responseSchema": RESPONSE_SCHEMA,
            },
        }
        overloaded = 0
        for attempt in range(MAX_RETRIES):
            # Model chính quá tải 2 lần liên tiếp -> chuyển sang model dự phòng
            model = self.models[min(overloaded // OVERLOAD_SWITCH, len(self.models) - 1)]
            url = API_URL.format(model=model)
            self._wait()
            self.calls += 1
            # Khóa gửi qua header, không nằm trong URL (tránh lộ trong log)
            resp = self._client.post(url, json=body, headers={"x-goog-api-key": self.api_key})
            if resp.status_code in (429, 500, 502, 503, 504):
                ids = re.findall(r'"quotaId":\s*"([^"]+)"', resp.text)
                log.warning("Gemini %s (lần %d)%s", resp.status_code, attempt + 1, f" {ids}" if ids else "")
            if resp.status_code == 429:
                detail = resp.text
                if "PerDay" in detail or "per day" in detail.lower():
                    raise QuotaExhausted("Gemini hết hạn mức trong ngày")
                # Giới hạn theo phút: chờ theo retryDelay (ít nhất 30 giây, tăng dần, tối đa 2 phút)
                m = re.search(r'"retryDelay":\s*"(\d+)', detail)
                time.sleep(min(120, max(int(m.group(1)) + 1 if m else 0, 30 * (attempt + 1))))
                continue
            if resp.status_code >= 500:
                overloaded += 1
                time.sleep(10 * min(overloaded, 6))
                continue
            resp.raise_for_status()
            parts = resp.json()["candidates"][0]["content"]["parts"]
            return json.loads("".join(p.get("text", "") for p in parts)), model
        raise QuotaExhausted("Gemini quá tải, thử lại sau")


def _model_key(conn, model: str) -> int:
    return conn.execute(
        """
        INSERT INTO dw.dim_model (name, version) VALUES (%s, %s)
        ON CONFLICT (name, version) DO UPDATE SET name = EXCLUDED.name
        RETURNING model_key
        """,
        (GEMINI_MODEL_NAME, model),
    ).fetchone()["model_key"]


def _save(conn, model_key: int, row: dict, res: dict) -> str:
    group = res["group"] if res["group"] in GROUPS else UNKNOWN
    reasons = [f"Gemini: {res['reason']}"] if res["reason"] else ["Gemini"]
    conn.execute(
        """
        INSERT INTO dw.fact_owner_score
            (poster_key, model_key, scored_date_key, owner_score, predicted_group, reasons)
        VALUES (%s, %s, to_char(now() AT TIME ZONE 'Asia/Ho_Chi_Minh', 'YYYYMMDD')::int,
                %s, %s, %s::jsonb)
        """,
        (row["poster_key"], model_key, res["owner_score"], group, json.dumps(reasons, ensure_ascii=False)),
    )
    # Gemini "chua_ro" cũng là kết quả của bộ quyết định: người đăng về chua_xac_dinh, không giữ
    # nhãn baseline (không đủ căn cứ thì không coi là chính chủ)
    refresh_poster_group(conn, [row["poster_key"]])
    return group


def run(limit: int | None = None, batch: int = DEFAULT_BATCH, client: GeminiClient | None = None) -> dict:
    client = client or GeminiClient()
    stats = {"asked": 0, "classified": 0, "unclear": 0, "skipped": 0, "calls": 0, "regrouped": 0,
             "stopped": None}
    if not client.enabled:
        stats["stopped"] = "GEMINI_API_KEY trống, bỏ qua"
        return stats
    with db.connect() as conn:
        # Bảo đảm có ngày hôm nay trong dim_time (FK của scored_date_key)
        Loader(conn).date_key(datetime.now(VN_TZ).date())
        # Nhóm người đăng theo mô hình quyền cao nhất (sửa dữ liệu cũ: baseline từng đè kết quả Gemini)
        stats["regrouped"] = refresh_all(conn)
        rows = conn.execute(CANDIDATE_SQL, {"k": MAX_TITLES, "deciders": list(LEAD_DECIDERS),
                                            "limit": limit, "lead_days": LEAD_DAYS}).fetchall()
        model_keys: dict[str, int] = {}
        conn.commit()
        for i in range(0, len(rows), batch):
            chunk = rows[i:i + batch]
            try:
                data, model = client.classify([poster_payload(j, r) for j, r in enumerate(chunk)])
            except QuotaExhausted as e:
                stats["stopped"] = str(e)
                break
            except (httpx.HTTPError, ValueError, KeyError, IndexError) as e:
                log.warning("Gemini lỗi ở lô %d: %s", i // batch, type(e).__name__)
                stats["skipped"] += len(chunk)
                continue
            results = parse_items(data, len(chunk))
            if model not in model_keys:              # version trong dim_model = model đã trả lời
                model_keys[model] = _model_key(conn, model)
            model_key = model_keys[model]
            for j, row in enumerate(chunk):
                stats["asked"] += 1
                if j not in results:
                    stats["skipped"] += 1
                    continue
                if _save(conn, model_key, row, results[j]) == UNKNOWN:
                    stats["unclear"] += 1
                else:
                    stats["classified"] += 1
            conn.commit()                       # lưu từng lô: dừng giữa chừng không mất kết quả
            log.info("Gemini: %d/%d người đăng", min(i + batch, len(rows)), len(rows))
    stats["calls"] = client.calls
    return stats


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    ap = argparse.ArgumentParser(description="Gemini phân loại người đăng chưa có kết quả AI")
    ap.add_argument("--limit", type=int, default=None, help="tối đa N người đăng (mặc định: tất cả)")
    ap.add_argument("--batch", type=int, default=DEFAULT_BATCH)
    args = ap.parse_args()
    print(run(limit=args.limit, batch=args.batch))
