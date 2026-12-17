"""Các bước chạy trên toàn kho sau khi nạp tin:
gộp chủ nhà, đặc trưng hành vi, cờ bất thường, tin biến mất.

Đều là UPDATE thuần SQL, chạy lại bao nhiêu lần cũng cho cùng kết quả.
"""

# Tin không xuất hiện lại quá số ngày này thì coi là đã gỡ (có thể đã cho thuê).
# Crawler nạp tăng dần và tin được "đẩy"/gia hạn sẽ lên lại đầu danh sách,
# nên tin còn sống thường được thấy lại trong vòng vài ngày.
DISAPPEAR_DAYS = 14
# Phongtro123 vẫn liệt kê tin hết hạn trong danh mục (kể cả tin nhiều năm trước), nên "còn thấy trên nguồn"
# không có nghĩa là còn hiệu lực. Tin Phongtro123 chỉ còn hiển thị khi chưa qua "Ngày hết hạn", và nếu chưa
# biết ngày hết hạn thì phải có ngày đăng / cập nhật trong số ngày này (tin thường hết hạn sau 2–4 tuần).
P123_MAX_AGE_DAYS = 30

# Cờ giá: so với trung vị cùng phường × loại hình (cần ít nhất MIN_GROUP tin để so)
MIN_GROUP = 5
PRICE_LOW_RATIO = 0.4
PRICE_HIGH_RATIO = 4.0

MERGE_OWNERS_SQL = """
-- Gộp danh tính cùng bản băm SĐT thành một chủ nhà (owner_cluster_id = poster_key nhỏ nhất)
WITH c AS (
    SELECT poster_key,
           CASE WHEN phone_hash IS NULL THEN poster_key
                ELSE min(poster_key) OVER (PARTITION BY phone_hash) END AS cid
    FROM dw.dim_poster
)
UPDATE dw.dim_poster p SET owner_cluster_id = c.cid
FROM c
WHERE c.poster_key = p.poster_key AND p.owner_cluster_id IS DISTINCT FROM c.cid
"""

BEHAVIOR_SQL = """
-- Đặc trưng hành vi tính theo cả cụm chủ nhà, ghi cho từng danh tính trong cụm
WITH per_cluster AS (
    SELECT p.owner_cluster_id AS cid,
           count(f.listing_key)                  AS n_listings,
           count(DISTINCT f.location_key)        AS n_locations,
           count(DISTINCT f.property_type_key)   AS n_property_types
    FROM dw.dim_poster p
    LEFT JOIN dw.fact_listing f ON f.poster_key = p.poster_key
    GROUP BY p.owner_cluster_id
)
UPDATE dw.dim_poster p
SET n_listings = pc.n_listings, n_locations = pc.n_locations, n_property_types = pc.n_property_types
FROM per_cluster pc
WHERE pc.cid = p.owner_cluster_id
  AND (p.n_listings, p.n_locations, p.n_property_types)
      IS DISTINCT FROM (pc.n_listings, pc.n_locations, pc.n_property_types)
"""

ANOMALY_SQL = f"""
WITH grp AS (
    SELECT location_key, property_type_key,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY price_vnd) AS med, count(*) AS n
    FROM dw.fact_listing
    WHERE price_vnd IS NOT NULL AND is_active      -- trung vị tham chiếu chỉ từ tin còn hạn
    GROUP BY location_key, property_type_key
), city AS (
    SELECT property_type_key,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY price_vnd) AS med, count(*) AS n
    FROM dw.fact_listing
    WHERE price_vnd IS NOT NULL AND is_active
    GROUP BY property_type_key
), ref AS (
    -- Trung vị tham chiếu: cùng phường × loại hình; nhóm quá nhỏ thì dùng toàn thành phố
    SELECT f.listing_key,
           CASE WHEN g.n >= {MIN_GROUP} THEN g.med WHEN c.n >= {MIN_GROUP} THEN c.med END AS med
    FROM dw.fact_listing f
    LEFT JOIN grp  g ON g.location_key = f.location_key AND g.property_type_key = f.property_type_key
    LEFT JOIN city c ON c.property_type_key = f.property_type_key
), flags AS (
    SELECT f.listing_key,
           COALESCE(f.price_vnd < {PRICE_LOW_RATIO} * r.med
                 OR f.price_vnd > {PRICE_HIGH_RATIO} * r.med, FALSE) AS price_flag,
           COALESCE(
               (f.property_type_key = 4 AND f.area_m2 > 100)          -- phòng trọ > 100 m²
            OR (f.property_type_key IN (1, 2) AND f.area_m2 < 15)     -- nhà/chung cư < 15 m²
            OR (f.price_per_m2 IS NOT NULL AND (f.price_per_m2 < 10000 OR f.price_per_m2 > 2000000)),
               FALSE) AS area_flag
    FROM dw.fact_listing f
    JOIN ref r ON r.listing_key = f.listing_key
)
UPDATE dw.fact_listing f
SET is_price_anomaly = fl.price_flag, is_area_anomaly = fl.area_flag
FROM flags fl
WHERE fl.listing_key = f.listing_key
  AND (f.is_price_anomaly, f.is_area_anomaly) IS DISTINCT FROM (fl.price_flag, fl.area_flag)
"""

ACTIVITY_SQL = f"""
-- Bảo đảm dim_time có ngày thấy tin, rồi cập nhật lần cuối thấy, số ngày hiển thị, còn hiển thị
WITH seen AS (
    SELECT ds.source_key, ds.code, s.source_id,
           (s.first_seen_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS first_d,
           (s.last_seen_at  AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS last_d,
           s.last_seen_at
    FROM raw.listing_seen s
    JOIN dw.dim_source ds ON ds.code = s.source
), vals AS (
    SELECT f.listing_key,
           to_char(se.first_d, 'YYYYMMDD')::int AS first_key,
           to_char(se.last_d,  'YYYYMMDD')::int AS last_key,
           (se.last_d - se.first_d + 1)          AS days_visible,
           se.last_seen_at >= now() - interval '{DISAPPEAR_DAYS} days'
           AND (f.expires_at IS NULL OR f.expires_at > now())
           AND NOT (se.code = 'phongtro123' AND f.expires_at IS NULL
                    AND (f.posted_date_key IS NULL
                         OR f.posted_date_key < to_char(current_date - {P123_MAX_AGE_DAYS}, 'YYYYMMDD')::int))
               AS is_active
    FROM dw.fact_listing f
    JOIN seen se ON se.source_key = f.source_key AND se.source_id = f.source_listing_id
)
UPDATE dw.fact_listing f
SET first_seen_date_key = v.first_key, last_seen_date_key = v.last_key,
    days_visible = v.days_visible, is_active = v.is_active, updated_at = now()
FROM vals v
WHERE v.listing_key = f.listing_key
  AND (f.first_seen_date_key, f.last_seen_date_key, f.days_visible, f.is_active)
      IS DISTINCT FROM (v.first_key, v.last_key, v.days_visible, v.is_active)
"""

ENSURE_SEEN_DATES_SQL = """
INSERT INTO dw.dim_time (date_key, full_date, day_of_week, iso_week, month, quarter, year, is_weekend)
SELECT DISTINCT to_char(d, 'YYYYMMDD')::int, d, EXTRACT(ISODOW FROM d), EXTRACT(WEEK FROM d),
       EXTRACT(MONTH FROM d), EXTRACT(QUARTER FROM d), EXTRACT(YEAR FROM d), EXTRACT(ISODOW FROM d) IN (6, 7)
FROM (
    SELECT (first_seen_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS d FROM raw.listing_seen
    UNION
    SELECT (last_seen_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date FROM raw.listing_seen
) x
ON CONFLICT DO NOTHING
"""


CONSOLIDATE_LOCATIONS_SQL = """
-- Phường đã nạp khi chưa biết quận cũ: nếu phường đó chỉ thuộc đúng MỘT quận cũ đã biết
-- thì chuyển tin sang dòng có quận (để drill-down theo quận không bị hụt)
WITH m AS (
    SELECT n.location_key AS from_key, min(d.location_key) AS to_key
    FROM dw.dim_location n
    JOIN dw.dim_location d ON d.province = n.province AND d.ward_new = n.ward_new
                          AND d.district_old IS NOT NULL
    WHERE n.district_old IS NULL
    GROUP BY n.location_key
    HAVING count(DISTINCT d.district_old) = 1
)
UPDATE dw.fact_listing f SET location_key = m.to_key
FROM m WHERE f.location_key = m.from_key
"""

DROP_ORPHAN_LOCATIONS_SQL = """
DELETE FROM dw.dim_location n
WHERE n.district_old IS NULL
  AND NOT EXISTS (SELECT 1 FROM dw.fact_listing f WHERE f.location_key = n.location_key)
  AND EXISTS (SELECT 1 FROM dw.dim_location d
              WHERE d.province = n.province AND d.ward_new = n.ward_new AND d.district_old IS NOT NULL)
"""


def run_post_load(conn) -> dict:
    """Chạy theo thứ tự: tin biến mất -> gộp phường -> gộp chủ nhà -> hành vi -> bất thường."""
    stats = {}
    conn.execute(ENSURE_SEEN_DATES_SQL)
    for name, sql in [("activity", ACTIVITY_SQL), ("locations", CONSOLIDATE_LOCATIONS_SQL),
                      ("drop_locations", DROP_ORPHAN_LOCATIONS_SQL),
                      ("merge_owners", MERGE_OWNERS_SQL),
                      ("behavior", BEHAVIOR_SQL), ("anomaly", ANOMALY_SQL)]:
        stats[name] = conn.execute(sql).rowcount
    return stats
