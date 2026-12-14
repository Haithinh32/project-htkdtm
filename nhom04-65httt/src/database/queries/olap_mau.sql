-- Câu SQL mẫu cho các thao tác OLAP trên kho dw (mục 8.3 đề cương) và 3 câu hỏi nghiệp vụ.
-- Đặt trong thư mục con queries/ nên KHÔNG tự chạy khi khởi tạo CSDL.
-- Chạy: docker exec -i htkdtm-postgres psql -U htkdtm -d htkdtm < src/database/queries/olap_mau.sql
--
-- Quy ước: chỉ tính tin không bất thường về giá khi tính giá (is_price_anomaly = FALSE).

-- =====================================================================
-- 1. ROLL-UP: số tin và giá trung vị từ phường -> quận cũ -> toàn thành phố
-- =====================================================================
SELECT l.district_old,
       l.ward_new,
       count(*)                                                   AS so_tin,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY f.price_vnd)   AS gia_trung_vi
FROM dw.fact_listing f
JOIN dw.dim_location l USING (location_key)
WHERE NOT f.is_price_anomaly
GROUP BY ROLLUP (l.district_old, l.ward_new)
ORDER BY l.district_old NULLS LAST, l.ward_new NULLS FIRST;

-- =====================================================================
-- 2. DRILL-DOWN: theo thời gian năm -> quý -> tháng -> tuần
-- =====================================================================
SELECT t.year, t.quarter, t.month, t.iso_week, count(*) AS so_tin
FROM dw.fact_listing f
JOIN dw.dim_time t ON t.date_key = f.first_seen_date_key
GROUP BY t.year, t.quarter, t.month, t.iso_week
ORDER BY 1, 2, 3, 4;

-- =====================================================================
-- 3. SLICE: cắt một lát theo một chiều – chỉ phòng trọ
-- =====================================================================
SELECT l.ward_new,
       count(*)                                                     AS so_tin,
       round(avg(f.area_m2), 1)                                     AS dien_tich_tb,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY f.price_per_m2)  AS gia_m2_trung_vi
FROM dw.fact_listing f
JOIN dw.dim_location l       USING (location_key)
JOIN dw.dim_property_type pt USING (property_type_key)
WHERE pt.code = 'phong_tro' AND NOT f.is_price_anomaly
GROUP BY l.ward_new
ORDER BY so_tin DESC
LIMIT 20;

-- =====================================================================
-- 4. DICE: cắt khối theo nhiều chiều – chung cư mini, nguồn Chợ Tốt,
--    giá 3–8 triệu, đăng cuối tuần, còn hiển thị
-- =====================================================================
SELECT s.name AS nguon, pt.name AS loai_hinh, l.ward_new, f.title, f.price_vnd, f.area_m2
FROM dw.fact_listing f
JOIN dw.dim_source s         USING (source_key)
JOIN dw.dim_property_type pt USING (property_type_key)
JOIN dw.dim_location l       USING (location_key)
JOIN dw.dim_time t           ON t.date_key = f.posted_date_key
WHERE s.code = 'chotot'
  AND pt.code = 'can_ho_mini'
  AND f.price_vnd BETWEEN 3000000 AND 8000000
  AND t.is_weekend
  AND f.is_active
ORDER BY f.price_vnd;

-- =====================================================================
-- 5. PIVOT: giá trung vị, hàng = quận cũ, cột = loại hình
-- =====================================================================
SELECT l.district_old,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY f.price_vnd) FILTER (WHERE pt.code = 'phong_tro')      AS phong_tro,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY f.price_vnd) FILTER (WHERE pt.code = 'can_ho_mini')    AS can_ho_mini,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY f.price_vnd) FILTER (WHERE pt.code = 'chung_cu')       AS chung_cu,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY f.price_vnd) FILTER (WHERE pt.code = 'nha_nguyen_can') AS nha_nguyen_can
FROM dw.fact_listing f
JOIN dw.dim_location l       USING (location_key)
JOIN dw.dim_property_type pt USING (property_type_key)
WHERE NOT f.is_price_anomaly
GROUP BY l.district_old
ORDER BY l.district_old NULLS LAST;

-- =====================================================================
-- CÂU HỎI NGHIỆP VỤ 1: Số tin chính chủ mới theo phường, theo tuần
-- (nhóm người đăng lấy từ lần chấm Owner Score mới nhất, gộp theo chủ nhà)
-- =====================================================================
WITH latest AS (
    SELECT DISTINCT ON (s.poster_key) s.poster_key, s.predicted_group
    FROM dw.fact_owner_score s
    JOIN dw.dim_model m ON m.model_key = s.model_key
    WHERE m.name IN ('owner_score', 'keyword_baseline')  -- ưu tiên mô hình chính, chưa có thì baseline
    ORDER BY s.poster_key, (m.name = 'owner_score') DESC, s.scored_at DESC
)
SELECT t.year, t.iso_week, l.ward_new, count(*) AS so_tin_chinh_chu
FROM dw.fact_listing f
JOIN latest ls          USING (poster_key)
JOIN dw.dim_location l  USING (location_key)
JOIN dw.dim_time t      ON t.date_key = f.first_seen_date_key
WHERE ls.predicted_group = 'chinh_chu'
GROUP BY t.year, t.iso_week, l.ward_new
ORDER BY t.year DESC, t.iso_week DESC, so_tin_chinh_chu DESC;

-- =====================================================================
-- CÂU HỎI NGHIỆP VỤ 2: Giá trung vị theo phường × loại hình
-- (chỉ nhóm có từ 5 tin trở lên để con số đáng tin)
-- =====================================================================
SELECT l.ward_new, pt.name AS loai_hinh, count(*) AS so_tin,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY f.price_vnd)    AS gia_trung_vi,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY f.price_per_m2) AS gia_m2_trung_vi
FROM dw.fact_listing f
JOIN dw.dim_location l       USING (location_key)
JOIN dw.dim_property_type pt USING (property_type_key)
WHERE NOT f.is_price_anomaly
GROUP BY l.ward_new, pt.name
HAVING count(*) >= 5
ORDER BY l.ward_new, pt.name;

-- =====================================================================
-- CÂU HỎI NGHIỆP VỤ 3: Tỉ lệ chính chủ theo nguồn
-- (đếm theo chủ nhà owner_cluster_id, không đếm trùng nhiều tài khoản của một người)
-- =====================================================================
WITH latest AS (
    SELECT DISTINCT ON (s.poster_key) s.poster_key, s.predicted_group
    FROM dw.fact_owner_score s
    JOIN dw.dim_model m ON m.model_key = s.model_key
    WHERE m.name IN ('owner_score', 'keyword_baseline')  -- ưu tiên mô hình chính, chưa có thì baseline
    ORDER BY s.poster_key, (m.name = 'owner_score') DESC, s.scored_at DESC
)
SELECT s.name AS nguon,
       count(DISTINCT p.owner_cluster_id)                                                  AS so_chu_nha_da_cham,
       count(DISTINCT p.owner_cluster_id) FILTER (WHERE ls.predicted_group = 'chinh_chu')  AS so_chinh_chu,
       round(100.0 * count(DISTINCT p.owner_cluster_id) FILTER (WHERE ls.predicted_group = 'chinh_chu')
             / NULLIF(count(DISTINCT p.owner_cluster_id), 0), 1)                           AS ty_le_chinh_chu_pct
FROM dw.dim_poster p
JOIN latest ls        USING (poster_key)
JOIN dw.dim_source s  USING (source_key)
GROUP BY s.name
ORDER BY ty_le_chinh_chu_pct DESC;
