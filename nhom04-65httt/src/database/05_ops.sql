-- Vận hành: nhật ký chạy, chất lượng dữ liệu, số điện thoại mã hóa

-- Mỗi lượt thu thập của một nguồn
CREATE TABLE IF NOT EXISTS ops.crawl_run (
    run_id         BIGSERIAL PRIMARY KEY,
    source         TEXT NOT NULL,
    started_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at    TIMESTAMPTZ,
    status         TEXT NOT NULL DEFAULT 'running'
        CHECK (status IN ('running', 'success', 'blocked', 'failed')),
    items_fetched  INT NOT NULL DEFAULT 0,
    items_new      INT NOT NULL DEFAULT 0,
    http_errors    INT NOT NULL DEFAULT 0,
    last_http_code INT,                     -- 403 / 429 khi bị chặn
    error_message  TEXT
);

-- Nhật ký chất lượng: mỗi trường × mỗi lượt ETL × mỗi nguồn
CREATE TABLE IF NOT EXISTS ops.quality_log (
    id            BIGSERIAL PRIMARY KEY,
    etl_run_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    source        TEXT NOT NULL,
    field_name    TEXT NOT NULL,            -- '*' = toàn bản ghi
    n_total       INT  NOT NULL,
    n_missing     INT  NOT NULL DEFAULT 0,
    n_invalid     INT  NOT NULL DEFAULT 0,
    missing_rate  NUMERIC(5, 4) GENERATED ALWAYS AS
        (CASE WHEN n_total = 0 THEN 0 ELSE n_missing::NUMERIC / n_total END) STORED
);
CREATE INDEX IF NOT EXISTS ix_quality_log_run ON ops.quality_log (etl_run_at, source);

-- Mốc nạp tăng dần: ETL chỉ xử lý raw_id lớn hơn mốc
CREATE TABLE IF NOT EXISTS ops.etl_watermark (
    source       TEXT PRIMARY KEY,
    last_raw_id  BIGINT NOT NULL DEFAULT 0,
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Số điện thoại: bản mã hóa (pgp_sym_encrypt) + bản băm; kho dw chỉ tham chiếu bản băm
CREATE TABLE IF NOT EXISTS ops.contact (
    phone_hash           CHAR(64) PRIMARY KEY,
    phone_enc            BYTEA NOT NULL,
    first_seen_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_seen_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    delete_requested_at  TIMESTAMPTZ          -- chủ nhà yêu cầu xóa
);

-- Mỗi lần môi giới bấm "Liên hệ" xem số đầy đủ
CREATE TABLE IF NOT EXISTS ops.phone_view_log (
    id          BIGSERIAL PRIMARY KEY,
    phone_hash  CHAR(64) NOT NULL,
    viewed_by   TEXT NOT NULL,              -- espo user id
    viewed_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Ứng viên lead cho CRM: người đăng có điểm mới nhất là chính chủ và có SĐT.
-- Đặt ở schema ops (không phải dw) vì có tham chiếu bản mã hóa SĐT.
-- Bên CRM giải mã bằng: pgp_sym_decrypt(phone_enc, '<PHONE_ENC_KEY>')
-- Cache tra tọa độ theo tên đường (OpenStreetMap Nominatim): mỗi câu hỏi chỉ gửi một lần.
-- Chỉ chứa tên đường + phường/quận, không có số nhà hay thông tin người đăng.
CREATE TABLE IF NOT EXISTS ops.geocode_cache (
    query       TEXT PRIMARY KEY,
    lat         DOUBLE PRECISION,
    lon         DOUBLE PRECISION,
    found       BOOLEAN NOT NULL,
    fetched_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Tầng 3 bóc tách (etl/extract_gemini.py): mỗi tin còn thiếu trường chỉ xét một lần.
-- status: no_evidence (văn bản không có cụm bằng chứng, không gọi Gemini), completed (đã bổ sung),
-- rejected_or_null / no_answer (Gemini không chắc hoặc giá trị không khớp văn bản gốc).
-- Không chứa văn bản tin, chỉ mã tin và giá trị đã bổ sung.
CREATE TABLE IF NOT EXISTS ops.llm_extract_log (
    source_key         SMALLINT NOT NULL,
    source_listing_id  TEXT     NOT NULL,
    requested          TEXT[]   NOT NULL,
    status             TEXT     NOT NULL,
    area_m2            NUMERIC(8, 2),
    bedrooms           SMALLINT,
    property_type_key  SMALLINT,
    model              TEXT,
    tried_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (source_key, source_listing_id)
);

-- Người đăng nạp từ kho ẩn danh dự phòng (etl/dw_snapshot.py). Khi nguồn thu thập được dữ liệu thật,
-- tin dự phòng của nguồn bị xóa và người đăng dự phòng không còn tin nào được dọn (dw_snapshot cleanup),
-- để dữ liệu cũ không trộn lâu dài với dữ liệu thật.
CREATE TABLE IF NOT EXISTS ops.fallback_poster (
    poster_key  INT PRIMARY KEY,
    loaded_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE OR REPLACE VIEW ops.v_lead_candidates AS
WITH latest_score AS (
    SELECT DISTINCT ON (s.poster_key)
           s.poster_key, s.owner_score, s.predicted_group, s.reasons, s.scored_at
    FROM dw.fact_owner_score s
    JOIN dw.dim_model m ON m.model_key = s.model_key
    -- Chỉ AI quyết định lead (src/backend/etl/owner_decision.py): Logistic Regression
    -- (owner_score) trước, chưa có thì Gemini (gemini_owner, đọc tiêu đề + hành vi đăng).
    -- Baseline từ khóa KHÔNG quyết định lead: nó chỉ dò chữ "chính chủ", không xét hành vi,
    -- nên môi giới ghi "chính chủ" bị xếp nhầm. Người đăng chỉ có điểm baseline phải chờ Gemini.
    WHERE m.name IN ('owner_score', 'gemini_owner')
    ORDER BY s.poster_key, (m.name = 'owner_score') DESC, s.scored_at DESC
)
SELECT p.poster_key,
       p.owner_cluster_id,
       p.display_name,
       p.phone_hash,
       c.phone_enc,
       ls.owner_score,
       ls.reasons,
       ls.scored_at,
       p.n_listings,
       p.n_locations,
       p.last_seen_at
FROM dw.dim_poster p
JOIN latest_score ls ON ls.poster_key = p.poster_key
JOIN ops.contact c   ON c.phone_hash = p.phone_hash
WHERE ls.predicted_group = 'chinh_chu'
  AND c.delete_requested_at IS NULL
  -- Khi bổ sung trang chi tiết, tin có thể chuyển từ danh tính tạm sang tài khoản thật.
  -- Không dùng điểm của danh tính cũ để đại diện cụm nếu nó không còn tin nào.
  AND EXISTS (SELECT 1 FROM dw.fact_listing f WHERE f.poster_key = p.poster_key)
  -- Chặn theo hành vi: SĐT/tài khoản đăng từ 10 tin hoặc ở từ 4 phường là dấu hiệu môi giới,
  -- không thành lead chính chủ dù mô hình nào xếp (ngưỡng ở etl/owner_decision.py).
  AND p.n_listings < 10
  AND p.n_locations < 4;
