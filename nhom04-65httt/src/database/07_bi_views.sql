-- Phần BI (Lộc, phase 6): view KPI làm dataset cho Superset và cho job khuyến nghị.
-- Chỉ đọc schema dw, không chứa số điện thoại. Chạy lại được (CREATE OR REPLACE).
--
-- Dataset Superset:
--   dw.v_listing_enriched   Dashboard 1, 2, 3 (1 dòng = 1 tin đăng)
--   dw.v_price_anomaly      bảng tin giá thấp bất thường (< 40% trung vị)
--   dw.v_lead_current       Dashboard 4 (1 dòng = 1 lead)
--   dw.v_lead_funnel        phễu (1 dòng = 1 lead x 1 bậc đã đạt)
--   dw.v_owner_score_eval   độ chính xác Owner Score
--   dw.v_status_duration    thời gian ở mỗi trạng thái (tìm chỗ nghẽn)
--   dw.v_reco_stale_leads   lead bị bỏ quên
-- Các dataset dùng chung tên cột (ward_name, old_district, property_type, source_name,
-- poster_group, broker_name) để bộ lọc dùng chung của dashboard áp được cho mọi biểu đồ.

-- Ngưỡng dùng chung
-- ref_date = ngày có dữ liệu mới nhất (lần cuối crawler thấy tin). Các cửa sổ "N ngày gần nhất"
-- tính theo mốc này, không theo current_date, để kho chia sẻ (06_dw_snapshot) vẫn ra số
-- dù nạp sau ngày crawl nhiều tuần. Khi crawler chạy hằng ngày, ref_date = hôm nay.
CREATE OR REPLACE VIEW dw.v_kpi_config AS
SELECT 0.40::NUMERIC AS anomaly_ratio,       -- giá < 40% trung vị cùng phường x loại hình
                                             -- (cùng ngưỡng PRICE_LOW_RATIO của ETL)
       5             AS anomaly_min_peers,   -- cần >= 5 tin cùng nhóm mới so sánh
       90            AS median_window_days,  -- trung vị tính trên 90 ngày gần nhất
       3             AS stale_lead_days,     -- lead "Mới" quá 3 ngày là bị bỏ quên
       'owner_score'::TEXT AS main_model,    -- tên mô hình chính trong dim_model
       coalesce((SELECT max(t.full_date)
                 FROM dw.fact_listing f
                 JOIN dw.dim_time t ON t.date_key = f.last_seen_date_key),
                current_date)  AS ref_date,
       'keyword_baseline'::TEXT AS baseline_model,  -- mô hình dự phòng khi chưa có điểm mô hình chính
       'gemini_owner'::TEXT     AS llm_model;       -- Gemini: người đăng baseline chưa xếp được nhóm

-- Tên hiển thị cho nhóm người đăng
CREATE OR REPLACE FUNCTION dw.poster_group_label(code TEXT) RETURNS TEXT
LANGUAGE sql IMMUTABLE AS $$
    SELECT CASE code
        WHEN 'chinh_chu'     THEN 'Chính chủ'
        WHEN 'moi_gioi'      THEN 'Môi giới'
        WHEN 'pass_phong'    THEN 'Pass phòng/ở ghép'
        WHEN 'van_hanh_mini' THEN 'Vận hành CC mini'
        ELSE 'Chưa xác định' END
$$;

-- Bậc phễu của từng trạng thái lead. "Loại (môi giới)" dừng ở bậc Đang liên hệ.
CREATE OR REPLACE FUNCTION dw.lead_stage(code TEXT) RETURNS SMALLINT
LANGUAGE sql IMMUTABLE AS $$
    SELECT CASE code
        WHEN 'moi'                THEN 1
        WHEN 'dang_lien_he'       THEN 2
        WHEN 'loai_moi_gioi'      THEN 2
        WHEN 'xac_minh_chinh_chu' THEN 3
        WHEN 'da_ky_gui'          THEN 4
        WHEN 'da_cho_thue'        THEN 5 END::SMALLINT
$$;

-- ------------------------------------------------------------------------
-- 1 dòng = 1 tin đăng, đã gắn đủ thuộc tính chiều.
-- posted_date: ngày đăng; nguồn không công bố ngày đăng (phần lớn tin Phongtro123) thì lấy
-- ngày crawler thấy tin lần đầu. has_posted_date cho biết ngày nào là ngày đăng thật.
-- is_recent: tin trong 90 ngày gần nhất (dùng cho biểu đồ theo thời gian).
CREATE OR REPLACE VIEW dw.v_listing_enriched AS
SELECT f.listing_key,
       f.source_listing_id,
       coalesce(tp.full_date, tf.full_date)            AS posted_date,
       (tp.full_date IS NOT NULL)                      AS has_posted_date,
       s.name                                          AS source_name,
       coalesce(l.ward_new, '(không rõ)')              AS ward_name,
       coalesce(l.district_old, '(không rõ)')          AS old_district,
       -- tọa độ của tin (nguồn ghi hoặc tra theo đường); không có thì tâm phường
       coalesce(f.lat, ST_Y(l.centroid::geometry))     AS lat,
       coalesce(f.lon, ST_X(l.centroid::geometry))     AS lon,
       coalesce(pt.name, '(không rõ)')                 AS property_type,
       dw.poster_group_label(p.poster_group)           AS poster_group,
       (p.poster_group = 'chinh_chu')::INT             AS is_owner,
       f.price_vnd,
       f.area_m2,
       f.price_per_m2,
       f.bedrooms,
       f.n_images,
       f.days_visible,
       f.is_active,
       f.is_price_anomaly,
       -- nhãn khoảng giá để vẽ phân bố (sắp xếp được theo chữ)
       CASE WHEN f.price_vnd IS NULL THEN NULL
            WHEN f.price_vnd >= 30000000 THEN '30+ tr'
            ELSE lpad((floor(f.price_vnd / 2e6) * 2)::INT::TEXT, 2, '0') || '-'
              || lpad((floor(f.price_vnd / 2e6) * 2 + 2)::INT::TEXT, 2, '0') || ' tr' END AS price_band,
       f.title,
       f.url,
       -- trong 90 ngày tính đến ngày có dữ liệu mới nhất; Superset không cho subquery trong
       -- bộ lọc SQL của chart nên tính sẵn ở đây (cột mới luôn để cuối để CREATE OR REPLACE chạy được)
       (coalesce(tp.full_date, tf.full_date) > c.ref_date - 90) AS is_recent,
       -- Bảng tỉ lệ bóc tách (dashboard 1): tin lấy dữ liệu bằng cách nào, và có đủ trường cần không
       -- (giá, diện tích, loại hình; thêm số phòng ngủ với nhà nguyên căn, chung cư)
       CASE f.extract_method WHEN 'cho_san' THEN 'Trang nguồn cho sẵn'
                             WHEN 'tu_khoa' THEN 'Từ khóa, regex'
                             WHEN 'ai'      THEN 'AI (/extract, Gemini)'
                             ELSE '(chưa tính)' END AS extract_method,
       (f.price_vnd IS NOT NULL AND f.area_m2 IS NOT NULL AND f.property_type_key IS NOT NULL
        AND (f.bedrooms IS NOT NULL OR pt.code NOT IN ('nha_nguyen_can', 'chung_cu')))::INT AS is_complete,
       -- ngày hệ thống thu thập được tin lần đầu (khác ngày đăng: Phongtro123 còn hiện tin đăng từ nhiều năm trước)
       tf.full_date                                    AS collected_date
FROM dw.fact_listing f
CROSS JOIN dw.v_kpi_config c
JOIN dw.dim_source s               ON s.source_key = f.source_key
LEFT JOIN dw.dim_location l        ON l.location_key = f.location_key
LEFT JOIN dw.dim_property_type pt  ON pt.property_type_key = f.property_type_key
LEFT JOIN dw.dim_poster p          ON p.poster_key = f.poster_key
LEFT JOIN dw.dim_time tp           ON tp.date_key = f.posted_date_key
LEFT JOIN dw.dim_time tf           ON tf.date_key = f.first_seen_date_key;

-- Trung vị giá theo phường x loại hình trong cửa sổ gần nhất (bỏ tin ETL đã gắn cờ bất thường,
-- bỏ tin không rõ phường / loại hình)
CREATE OR REPLACE VIEW dw.v_price_median_ward AS
SELECT e.ward_name, e.old_district, e.property_type,
       count(*)                                                    AS n_listings,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY e.price_vnd)    AS median_price,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY e.price_per_m2) AS median_price_per_m2
FROM dw.v_listing_enriched e, dw.v_kpi_config c
WHERE e.price_vnd IS NOT NULL
  AND e.is_active                  -- chỉ tin còn hạn (Phongtro123 còn liệt kê tin hết hạn nhiều năm)
  AND NOT e.is_price_anomaly
  AND e.ward_name <> '(không rõ)' AND e.property_type <> '(không rõ)'
  AND e.posted_date > c.ref_date - c.median_window_days
GROUP BY e.ward_name, e.old_district, e.property_type;

-- Tin giá thấp bất thường so với khu vực (có thể là tin mồi)
CREATE OR REPLACE VIEW dw.v_price_anomaly AS
SELECT e.listing_key, e.posted_date, e.source_name, e.ward_name, e.old_district,
       e.property_type, e.poster_group, e.price_vnd, e.area_m2,
       round(m.median_price::NUMERIC)                          AS median_price,
       round((e.price_vnd / m.median_price * 100)::NUMERIC, 1) AS pct_of_median,
       m.n_listings                                            AS peer_count,
       e.is_active, e.title, e.url
FROM dw.v_listing_enriched e
JOIN dw.v_price_median_ward m USING (ward_name, property_type)
CROSS JOIN dw.v_kpi_config c
WHERE m.n_listings >= c.anomaly_min_peers
  AND e.price_vnd < m.median_price * c.anomaly_ratio;

-- Số ngày hiển thị (chỉ tin đã biến mất khỏi nguồn). days_visible > 1: bỏ tin hết hạn ngay từ lần đầu thấy
-- (lần thu thập toàn bộ gặp tin hết hạn nhiều năm trên Phongtro123), vì chúng không phải tin "biến mất".
CREATE OR REPLACE VIEW dw.v_days_on_market AS
SELECT ward_name, old_district, property_type, source_name,
       count(*)                                                   AS n_gone,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY days_visible)  AS median_days_visible
FROM dw.v_listing_enriched
WHERE NOT is_active AND days_visible > 1
GROUP BY ward_name, old_district, property_type, source_name;

-- ------------------------------------------------------------------------
-- 1 dòng = 1 lead, trạng thái hiện tại suy ra từ lần đổi trạng thái mới nhất
CREATE OR REPLACE VIEW dw.v_lead_current AS
WITH acts AS (
    SELECT a.*, s.code
    FROM dw.fact_lead_activity a
    JOIN dw.dim_lead_status s ON s.lead_status_key = a.to_status_key
), last_act AS (
    SELECT DISTINCT ON (espo_lead_id) espo_lead_id, poster_key, code AS status_code, changed_at
    FROM acts
    ORDER BY espo_lead_id, changed_at DESC, activity_id DESC
), agg AS (
    SELECT espo_lead_id,
           min(changed_at)                                           AS created_at,
           bool_or(code <> 'moi')                                    AS contacted,
           bool_or(code IN ('da_ky_gui', 'da_cho_thue'))             AS converted,
           max(dw.lead_stage(code))                                  AS max_stage,
           bool_or(code = 'loai_moi_gioi')                           AS rejected,
           (array_agg(broker_key ORDER BY changed_at DESC)
                FILTER (WHERE broker_key IS NOT NULL))[1]            AS broker_key
    FROM acts
    GROUP BY espo_lead_id
), listing AS (
    SELECT DISTINCT ON (f.poster_key) f.poster_key, l.ward_new, l.district_old, pt.name AS property_type,
           f.price_vnd
    FROM dw.fact_listing f
    LEFT JOIN dw.dim_location l       ON l.location_key = f.location_key
    LEFT JOIN dw.dim_property_type pt ON pt.property_type_key = f.property_type_key
    ORDER BY f.poster_key, coalesce(f.posted_date_key, f.first_seen_date_key) DESC NULLS LAST,
             f.listing_key DESC
), score AS (               -- ưu tiên mô hình chính; chưa có thì baseline từ khóa hoặc Gemini
    SELECT DISTINCT ON (s.poster_key) s.poster_key, s.owner_score
    FROM dw.fact_owner_score s
    JOIN dw.dim_model m ON m.model_key = s.model_key
    JOIN dw.v_kpi_config c ON m.name IN (c.main_model, c.baseline_model, c.llm_model)
    ORDER BY s.poster_key, (m.name = c.main_model) DESC, s.scored_at DESC
)
SELECT la.espo_lead_id,
       la.poster_key,
       ag.created_at,
       ag.created_at::DATE                         AS created_date,
       coalesce(b.name, '(chưa giao)')             AS broker_name,
       coalesce(b.team, '(chưa giao)')             AS team_name,
       ag.broker_key,
       la.status_code,
       st.name                                     AS status_name,
       la.changed_at                               AS status_changed_at,
       round((extract(EPOCH FROM now() - la.changed_at) / 86400)::NUMERIC, 1) AS days_in_status,
       ag.contacted::INT                           AS is_contacted,
       ag.converted::INT                           AS is_converted,
       ag.max_stage,
       ag.rejected,
       coalesce(li.ward_new, '(không rõ)')         AS ward_name,
       coalesce(li.district_old, '(không rõ)')     AS old_district,
       coalesce(li.property_type, '(không rõ)')    AS property_type,
       li.price_vnd,
       sc.owner_score
FROM last_act la
JOIN agg ag                ON ag.espo_lead_id = la.espo_lead_id
JOIN dw.dim_lead_status st ON st.code = la.status_code
LEFT JOIN dw.dim_broker b  ON b.broker_key = ag.broker_key
LEFT JOIN listing li       ON li.poster_key = la.poster_key
LEFT JOIN score sc         ON sc.poster_key = la.poster_key;

-- Phễu: 1 dòng = 1 lead x 1 bậc lead đã từng đạt tới
CREATE OR REPLACE VIEW dw.v_lead_funnel AS
SELECT lc.espo_lead_id, lc.broker_name, lc.team_name, lc.ward_name, lc.old_district,
       lc.property_type, lc.created_at, lc.created_date,
       st.stage, st.stage_name
FROM dw.v_lead_current lc
JOIN (VALUES (1, '1. Mới'), (2, '2. Đang liên hệ'), (3, '3. Xác minh chính chủ'),
             (4, '4. Đã ký gửi'), (5, '5. Đã cho thuê')) AS st(stage, stage_name)
  ON st.stage <= lc.max_stage;

-- Chuyển đổi theo môi giới: lead Đã ký gửi / lead đã liên hệ
CREATE OR REPLACE VIEW dw.v_broker_conversion AS
SELECT broker_name, team_name,
       count(*)           AS leads,
       sum(is_contacted)  AS contacted,
       sum(is_converted)  AS converted,
       round(sum(is_converted)::NUMERIC / NULLIF(sum(is_contacted), 0), 4) AS conversion_rate
FROM dw.v_lead_current
GROUP BY broker_name, team_name;

-- Thời gian ở mỗi trạng thái trước khi chuyển (tìm chỗ nghẽn)
CREATE OR REPLACE VIEW dw.v_status_duration AS
SELECT st.name                                   AS from_status,
       st.sort_order,
       coalesce(b.name, '(chưa giao)')           AS broker_name,
       coalesce(b.team, '(chưa giao)')           AS team_name,
       count(*)                                  AS transitions,
       round(avg(a.hours_in_prev_status), 1)     AS avg_hours,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY a.hours_in_prev_status) AS median_hours
FROM dw.fact_lead_activity a
JOIN dw.dim_lead_status st ON st.lead_status_key = a.from_status_key
LEFT JOIN dw.dim_broker b  ON b.broker_key = a.broker_key
WHERE a.hours_in_prev_status IS NOT NULL
GROUP BY st.name, st.sort_order, coalesce(b.name, '(chưa giao)'), coalesce(b.team, '(chưa giao)');

-- Độ chính xác Owner Score: 1 dòng = 1 người đăng đã xác minh x 1 mô hình (lần chấm mới nhất)
CREATE OR REPLACE VIEW dw.v_owner_score_eval AS
SELECT DISTINCT ON (s.poster_key, s.model_key)
       s.poster_key,
       m.name                                     AS model_name,
       m.name || ' ' || m.version                 AS model_label,
       s.predicted_group,
       s.true_group,
       s.owner_score,
       (s.predicted_group = s.true_group)::INT    AS is_correct,
       coalesce(v.verified_at, s.scored_at)       AS verified_at
FROM dw.fact_owner_score s
JOIN dw.dim_model m ON m.model_key = s.model_key
LEFT JOIN LATERAL (
    SELECT min(a.changed_at) AS verified_at
    FROM dw.fact_lead_activity a
    JOIN dw.dim_lead_status st ON st.lead_status_key = a.to_status_key
    WHERE a.poster_key = s.poster_key AND st.code IN ('xac_minh_chinh_chu', 'loai_moi_gioi')
) v ON TRUE
WHERE s.true_group IS NOT NULL
ORDER BY s.poster_key, s.model_key, s.scored_at DESC;

-- ------------------------------------------------------------------------
-- Khuyến nghị: lead nên gọi trước (điểm cao + tin mới đăng + giá hợp lý).
-- "Mới đăng" tính theo ngày đăng, thiếu thì theo ngày thấy tin lần đầu; so với ref_date.
CREATE OR REPLACE VIEW dw.v_reco_call_first AS
SELECT lc.espo_lead_id, lc.broker_key, lc.broker_name, lc.status_name, lc.ward_name, lc.property_type,
       lc.owner_score, lc.price_vnd,
       round(m.median_price::NUMERIC)                                    AS median_price,
       round((lc.price_vnd / NULLIF(m.median_price, 0) * 100)::NUMERIC, 1) AS pct_of_median,
       nl.last_posted,
       round(coalesce(lc.owner_score, 0)
             + CASE WHEN nl.last_posted >= c.ref_date - 2 THEN 20 ELSE 0 END
             + CASE WHEN lc.price_vnd BETWEEN m.median_price * 0.8 AND m.median_price * 1.2
                    THEN 10 ELSE 0 END, 1)                                AS priority_score
FROM dw.v_lead_current lc
CROSS JOIN dw.v_kpi_config c
JOIN LATERAL (
    SELECT max(t.full_date) AS last_posted
    FROM dw.fact_listing f
    JOIN dw.dim_time t ON t.date_key = coalesce(f.posted_date_key, f.first_seen_date_key)
    WHERE f.poster_key = lc.poster_key AND f.is_active
) nl ON TRUE
LEFT JOIN dw.v_price_median_ward m ON m.ward_name = lc.ward_name AND m.property_type = lc.property_type
WHERE lc.status_code IN ('moi', 'dang_lien_he')
  AND nl.last_posted IS NOT NULL;

-- Khuyến nghị: lead ở trạng thái Mới quá lâu chưa liên hệ
CREATE OR REPLACE VIEW dw.v_reco_stale_leads AS
SELECT lc.espo_lead_id, lc.broker_key, lc.broker_name, lc.team_name, lc.ward_name, lc.old_district,
       lc.property_type, lc.owner_score, lc.created_at, lc.created_date, lc.days_in_status
FROM dw.v_lead_current lc, dw.v_kpi_config c
WHERE lc.status_code = 'moi' AND lc.days_in_status > c.stale_lead_days;

-- ------------------------------------------------------------------------
-- Owner Score so với tìm kiếm từ khóa. 1 dòng = 1 người đăng đã được AI chấm.
-- AI = mô hình có quyền quyết định cao nhất đã chấm (owner_score > gemini_owner,
-- xem src/backend/etl/owner_decision.py); kw = baseline từ khóa (NULL nếu từ khóa không xếp).
--   Owner Score             = AVG(is_ai_owner): tỉ lệ người đăng AI dự đoán là chính chủ
--   Độ chính xác (AI/từ khóa) = trong số người từ khóa gán chính chủ, bao nhiêu % AI cũng cho là chính chủ
CREATE OR REPLACE VIEW dw.v_owner_ai_vs_keyword AS
WITH ai AS (
    SELECT DISTINCT ON (s.poster_key) s.poster_key, m.name AS ai_model, s.predicted_group, s.scored_at
    FROM dw.fact_owner_score s
    JOIN dw.dim_model m ON m.model_key = s.model_key
    WHERE m.name IN ('owner_score', 'gemini_owner')
    ORDER BY s.poster_key, (m.name = 'owner_score') DESC, s.scored_at DESC
), kw AS (
    SELECT DISTINCT ON (s.poster_key) s.poster_key, s.predicted_group
    FROM dw.fact_owner_score s
    JOIN dw.dim_model m ON m.model_key = s.model_key
    WHERE m.name = 'keyword_baseline'
    ORDER BY s.poster_key, s.scored_at DESC
)
SELECT ai.poster_key,
       ai.ai_model,
       dw.poster_group_label(ai.predicted_group)            AS ai_group,
       (ai.predicted_group = 'chinh_chu')::INT               AS is_ai_owner,
       CASE WHEN kw.poster_key IS NULL THEN 'Từ khóa không xếp'
            ELSE dw.poster_group_label(kw.predicted_group) END AS keyword_group,
       (kw.predicted_group = 'chinh_chu')::INT               AS is_keyword_owner,
       ai.scored_at,
       ai.scored_at::DATE                                     AS scored_date
FROM ai
LEFT JOIN kw ON kw.poster_key = ai.poster_key
WHERE EXISTS (SELECT 1 FROM dw.fact_listing f WHERE f.poster_key = ai.poster_key);
