-- Kho dữ liệu: các bảng sự kiện (Fact) – galaxy schema dùng chung Dim

-- Grain: 1 dòng = 1 tin đăng
CREATE TABLE IF NOT EXISTS dw.fact_listing (
    listing_key          BIGSERIAL PRIMARY KEY,
    source_key           SMALLINT NOT NULL REFERENCES dw.dim_source (source_key),
    source_listing_id    TEXT     NOT NULL,
    poster_key           INT      REFERENCES dw.dim_poster (poster_key),
    location_key         INT      REFERENCES dw.dim_location (location_key),
    property_type_key    SMALLINT REFERENCES dw.dim_property_type (property_type_key),
    posted_date_key      INT      REFERENCES dw.dim_time (date_key),
    first_seen_date_key  INT      REFERENCES dw.dim_time (date_key),
    last_seen_date_key   INT      REFERENCES dw.dim_time (date_key),
    title                TEXT,
    url                  TEXT,
    price_vnd            BIGINT,             -- VNĐ/tháng
    area_m2              NUMERIC(8, 2),
    price_per_m2         NUMERIC(14, 2),
    bedrooms             SMALLINT,
    n_images             SMALLINT,
    days_visible         INT,
    is_active            BOOLEAN NOT NULL DEFAULT TRUE,   -- FALSE = có thể đã cho thuê
    is_price_anomaly     BOOLEAN NOT NULL DEFAULT FALSE,
    is_area_anomaly      BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (source_key, source_listing_id)
);
CREATE INDEX IF NOT EXISTS ix_fact_listing_poster   ON dw.fact_listing (poster_key);
CREATE INDEX IF NOT EXISTS ix_fact_listing_location ON dw.fact_listing (location_key);
CREATE INDEX IF NOT EXISTS ix_fact_listing_posted   ON dw.fact_listing (posted_date_key);
-- Tọa độ từng tin cho bản đồ nhiệt (trống thì dùng tâm phường của dim_location).
-- geo_source: 'nguon' = trang nguồn ghi (Chợ Tốt), 'duong' = tra theo tên đường (etl/geocode.py).
-- street: tên đường không kèm số nhà. Thêm bằng ALTER để kho đã tạo trước vẫn chạy lại được.
ALTER TABLE dw.fact_listing ADD COLUMN IF NOT EXISTS lat        DOUBLE PRECISION;
ALTER TABLE dw.fact_listing ADD COLUMN IF NOT EXISTS lon        DOUBLE PRECISION;
ALTER TABLE dw.fact_listing ADD COLUMN IF NOT EXISTS geo_source TEXT;
ALTER TABLE dw.fact_listing ADD COLUMN IF NOT EXISTS street     TEXT;
-- Cách lấy dữ liệu của tin: cho_san (trang nguồn cho sẵn), tu_khoa (bóc từ tiêu đề / mô tả bằng từ khóa, regex),
-- ai (API AI /extract hoặc tầng 3 điền thêm). Trống = tin nạp trước khi có cột, chạy python -m etl.extract_method.
ALTER TABLE dw.fact_listing ADD COLUMN IF NOT EXISTS extract_method TEXT;
-- Hạn tin trên trang nguồn (Phongtro123 "Ngày hết hạn"). Đã qua thì tin không còn hiển thị (is_active = FALSE)
-- dù danh mục nguồn vẫn liệt kê; trống = chưa biết (chưa mở trang chi tiết).
ALTER TABLE dw.fact_listing ADD COLUMN IF NOT EXISTS expires_at TIMESTAMPTZ;

-- Grain: 1 dòng = 1 người đăng × 1 lần chấm × 1 mô hình
CREATE TABLE IF NOT EXISTS dw.fact_owner_score (
    score_id         BIGSERIAL PRIMARY KEY,
    poster_key       INT NOT NULL REFERENCES dw.dim_poster (poster_key),
    model_key        INT NOT NULL REFERENCES dw.dim_model (model_key),
    scored_date_key  INT NOT NULL REFERENCES dw.dim_time (date_key),
    scored_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    owner_score      NUMERIC(5, 2) NOT NULL CHECK (owner_score BETWEEN 0 AND 100),
    predicted_group  TEXT NOT NULL,
    true_group       TEXT,                  -- nhóm thật sau khi môi giới xác minh
    reasons          JSONB,                 -- lý do giải thích điểm
    UNIQUE (poster_key, model_key, scored_at)
);
CREATE INDEX IF NOT EXISTS ix_fact_owner_score_poster ON dw.fact_owner_score (poster_key, scored_at DESC);

-- Grain: 1 dòng = 1 lead × 1 lần đổi trạng thái (đồng bộ từ EspoCRM)
CREATE TABLE IF NOT EXISTS dw.fact_lead_activity (
    activity_id           BIGSERIAL PRIMARY KEY,
    espo_lead_id          TEXT NOT NULL,
    poster_key            INT REFERENCES dw.dim_poster (poster_key),
    broker_key            INT REFERENCES dw.dim_broker (broker_key),
    from_status_key       SMALLINT REFERENCES dw.dim_lead_status (lead_status_key),
    to_status_key         SMALLINT NOT NULL REFERENCES dw.dim_lead_status (lead_status_key),
    changed_date_key      INT NOT NULL REFERENCES dw.dim_time (date_key),
    changed_at            TIMESTAMPTZ NOT NULL,
    hours_in_prev_status  NUMERIC(10, 2),
    is_conversion         BOOLEAN NOT NULL DEFAULT FALSE,   -- chuyển sang Đã ký gửi
    UNIQUE (espo_lead_id, changed_at, to_status_key)
);
CREATE INDEX IF NOT EXISTS ix_fact_lead_activity_broker ON dw.fact_lead_activity (broker_key);
