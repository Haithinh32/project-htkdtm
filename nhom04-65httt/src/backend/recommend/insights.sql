-- Phase 6: truy vấn lấy số liệu cho 3-5 insight trong báo cáo cuối kỳ (mục 11 đề cương).
-- Chạy trên kho thật (06_dw_snapshot hoặc kho đang crawl), chép số vào báo cáo kèm đề xuất hành động.
-- "Gần đây" tính theo dw.v_kpi_config.ref_date (ngày có dữ liệu mới nhất), không theo hôm nay.
-- I1, I2 cần Owner Score (phase 4); I4 cần tin đã biến mất (crawler chạy nhiều ngày);
-- I5, I6 cần lead đã chăm sóc trong EspoCRM.

-- I1. Phường có nhiều nguồn hàng chính chủ nhất 4 tuần gần đây (nên ưu tiên khai thác)
SELECT ward_name, old_district,
       count(*)                                  AS tin,
       sum(is_owner)                             AS tin_chinh_chu,
       round(avg(is_owner) * 100, 1)             AS pct_chinh_chu
FROM dw.v_listing_enriched, dw.v_kpi_config c
WHERE posted_date > c.ref_date - 28 AND ward_name <> '(không rõ)'
GROUP BY ward_name, old_district
HAVING count(*) >= 20
ORDER BY tin_chinh_chu DESC
LIMIT 5;

-- I2. Tỉ lệ tin chính chủ theo nguồn (nguồn nào đáng đầu tư thu thập)
SELECT source_name, count(*) AS tin, round(avg(is_owner) * 100, 1) AS pct_chinh_chu
FROM dw.v_listing_enriched
GROUP BY source_name
ORDER BY pct_chinh_chu DESC;

-- I3. Giá thuê trung vị theo loại hình: tháng này so với tháng trước (xu hướng giá)
WITH m AS (
    SELECT property_type, date_trunc('month', posted_date)::DATE AS thang,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY price_vnd) AS gia_trung_vi
    FROM dw.v_listing_enriched
    WHERE price_vnd IS NOT NULL AND NOT is_price_anomaly
      AND has_posted_date              -- chỉ tin có ngày đăng thật mới tính được xu hướng theo tháng
    GROUP BY 1, 2
)
SELECT property_type, thang, round(gia_trung_vi::NUMERIC) AS gia_trung_vi,
       round(((gia_trung_vi / lag(gia_trung_vi) OVER w - 1) * 100)::NUMERIC, 1) AS pct_doi_thang_truoc
FROM m
WINDOW w AS (PARTITION BY property_type ORDER BY thang)
ORDER BY property_type, thang;

-- I4. Tốc độ cho thuê: số ngày hiển thị trung vị theo loại hình (tin đã biến mất)
SELECT property_type, sum(n_gone) AS so_tin,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY median_days_visible)::NUMERIC, 1) AS ngay_trung_vi
FROM dw.v_days_on_market
GROUP BY property_type
ORDER BY ngay_trung_vi;

-- I5. Hiệu quả Owner Score so với lọc từ khóa trên lead đã xác minh
SELECT model_label, count(*) AS lead_xac_minh, round(avg(is_correct) * 100, 1) AS pct_dung
FROM dw.v_owner_score_eval
GROUP BY model_label
ORDER BY pct_dung DESC;

-- I6. Chỗ nghẽn trong quy trình chăm sóc: trạng thái lead bị giữ lâu nhất
SELECT from_status, sum(transitions) AS lan_chuyen,
       round(sum(avg_hours * transitions) / sum(transitions), 1) AS gio_trung_binh
FROM dw.v_status_duration
GROUP BY from_status, sort_order
ORDER BY sort_order;

-- I7. Tin giá thấp bất thường theo nguồn (cảnh báo tin mồi)
SELECT source_name, count(*) AS tin_bat_thuong, round(avg(pct_of_median), 1) AS pct_trung_vi_tb
FROM dw.v_price_anomaly
GROUP BY source_name
ORDER BY tin_bat_thuong DESC;
