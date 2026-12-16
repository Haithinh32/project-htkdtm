"""Ai quyết định nhóm người đăng (chính chủ / môi giới / ...).

    python -m etl.owner_decision     # đồng bộ lại dim_poster.poster_group cho toàn kho

Thứ tự quyền quyết định, cao xuống thấp:
1. owner_score   - Logistic Regression (API AI, khi đã triển khai mô hình huấn luyện).
2. gemini_owner  - Gemini đọc tiêu đề + hành vi đăng (etl/owner_gemini.py).
3. keyword_baseline - chỉ dò từ khóa, KHÔNG xét hành vi. Chỉ dùng để hiển thị tạm và làm mốc
   so sánh; không bao giờ quyết định lead (xem ops.v_lead_candidates).

Kết quả mô hình thấp hơn chấm SAU không được ghi đè kết quả của mô hình cao hơn (trước đây mỗi
lượt ETL baseline chấm lại người đăng có tin mới và đè lên kết quả Gemini).

Chặn theo hành vi (đề tài: "SĐT xuất hiện trong hàng chục bài đăng" là dấu hiệu môi giới): người
đăng có từ BROKER_MIN_LISTINGS tin hoặc ở từ BROKER_MIN_LOCATIONS phường không bao giờ thành lead
chính chủ, dù mô hình nào xếp. Trên kho thật Gemini chưa từng xếp chính chủ cho ai vượt ngưỡng này;
chỉ baseline (vì dính chữ "chính chủ") mới xếp, ví dụ một người đăng 309 tin.
"""

DECIDERS = ("owner_score", "gemini_owner", "keyword_baseline")   # theo thứ tự ưu tiên
LEAD_DECIDERS = ("owner_score", "gemini_owner")                   # được quyết định lead
BROKER_MIN_LISTINGS = 10
BROKER_MIN_LOCATIONS = 4

_RANK = " ".join(f"WHEN '{name}' THEN {i}" for i, name in enumerate(DECIDERS))

REFRESH_GROUP_SQL = f"""
UPDATE dw.dim_poster p
SET poster_group = d.predicted_group
FROM (
    SELECT DISTINCT ON (s.poster_key) s.poster_key, s.predicted_group
    FROM dw.fact_owner_score s
    JOIN dw.dim_model m ON m.model_key = s.model_key
    WHERE s.poster_key = ANY(%(keys)s) AND m.name IN ({", ".join(f"'{n}'" for n in DECIDERS)})
    ORDER BY s.poster_key, CASE m.name {_RANK} END, s.scored_at DESC
) d
WHERE p.poster_key = d.poster_key
  AND p.poster_group IS DISTINCT FROM d.predicted_group
"""


def refresh_poster_group(conn, poster_keys: list[int]) -> int:
    """dim_poster.poster_group = kết quả của mô hình có quyền cao nhất đã chấm người đăng."""
    if not poster_keys:
        return 0
    return conn.execute(REFRESH_GROUP_SQL, {"keys": list(poster_keys)}).rowcount


def refresh_all(conn) -> int:
    """Đồng bộ lại nhóm cho mọi người đăng đã được chấm (sửa dữ liệu cũ bị baseline đè)."""
    keys = [r["poster_key"] for r in conn.execute(
        "SELECT DISTINCT poster_key FROM dw.fact_owner_score").fetchall()]
    return refresh_poster_group(conn, keys)


if __name__ == "__main__":
    import db

    with db.connect() as conn:
        n = refresh_all(conn)
        conn.commit()
    print({"poster_group_updated": n})
