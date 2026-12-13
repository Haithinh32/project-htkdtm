-- Kho dữ liệu: các bảng chiều (Dim)

CREATE TABLE IF NOT EXISTS dw.dim_time (
    date_key     INT PRIMARY KEY,          -- yyyymmdd
    full_date    DATE     NOT NULL UNIQUE,
    day_of_week  SMALLINT NOT NULL,        -- 1 = Thứ Hai ... 7 = Chủ nhật (ISO)
    iso_week     SMALLINT NOT NULL,
    month        SMALLINT NOT NULL,
    quarter      SMALLINT NOT NULL,
    year         SMALLINT NOT NULL,
    is_weekend   BOOLEAN  NOT NULL
);

INSERT INTO dw.dim_time (date_key, full_date, day_of_week, iso_week, month, quarter, year, is_weekend)
SELECT to_char(d, 'YYYYMMDD')::INT,
       d::DATE,
       EXTRACT(ISODOW FROM d)::SMALLINT,
       EXTRACT(WEEK FROM d)::SMALLINT,
       EXTRACT(MONTH FROM d)::SMALLINT,
       EXTRACT(QUARTER FROM d)::SMALLINT,
       EXTRACT(YEAR FROM d)::SMALLINT,
       EXTRACT(ISODOW FROM d) IN (6, 7)
FROM generate_series('2026-01-01'::DATE, '2027-12-31'::DATE, INTERVAL '1 day') AS d
ON CONFLICT DO NOTHING;

CREATE TABLE IF NOT EXISTS dw.dim_location (
    location_key  SERIAL PRIMARY KEY,
    province      TEXT NOT NULL DEFAULT 'Hà Nội',
    ward_new      TEXT NOT NULL,           -- phường/xã theo đơn vị hành chính mới
    district_old  TEXT,                    -- quận/huyện cũ (để drill-down)
    centroid      GEOGRAPHY(POINT, 4326)   -- tọa độ trung tâm phường
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_dim_location
    ON dw.dim_location (province, ward_new, COALESCE(district_old, ''));

CREATE TABLE IF NOT EXISTS dw.dim_property_type (
    property_type_key SMALLINT PRIMARY KEY,
    code              TEXT NOT NULL UNIQUE,
    name              TEXT NOT NULL
);
INSERT INTO dw.dim_property_type VALUES
    (1, 'nha_nguyen_can', 'Nhà nguyên căn'),
    (2, 'chung_cu',       'Chung cư'),
    (3, 'can_ho_mini',    'Căn hộ mini/dịch vụ'),
    (4, 'phong_tro',      'Phòng trọ')
ON CONFLICT DO NOTHING;

CREATE TABLE IF NOT EXISTS dw.dim_source (
    source_key SMALLINT PRIMARY KEY,
    code       TEXT NOT NULL UNIQUE,
    name       TEXT NOT NULL,
    method     TEXT NOT NULL
);
INSERT INTO dw.dim_source VALUES
    (1, 'phongtro123', 'Phongtro123.com',        'JSON-LD (Scrapy)'),
    (2, 'chotot',      'Chợ Tốt',                'API JSON (httpx)'),
    (3, 'phongtrovn',  'Phongtro.vn',            'Sitemap + Next.js data'),
    (4, 'alonhadat',   'Alonhadat',              'HTML (Crawl4AI/Scrapy)'),
    (5, 'facebook',    'Nhóm Facebook công khai', 'Extension send-to-webhook')
ON CONFLICT DO NOTHING;

-- Một dòng = một danh tính người đăng (bản băm SĐT hoặc ID người đăng trên nguồn).
-- owner_cluster_id gộp các danh tính cùng một chủ nhà.
CREATE TABLE IF NOT EXISTS dw.dim_poster (
    poster_key         SERIAL PRIMARY KEY,
    source_key         SMALLINT REFERENCES dw.dim_source (source_key),
    source_poster_id   TEXT,
    phone_hash         CHAR(64),           -- chỉ lưu bản băm, không lưu SĐT
    display_name       TEXT,
    owner_cluster_id   INT,
    poster_group       TEXT NOT NULL DEFAULT 'chua_xac_dinh'
        CHECK (poster_group IN ('chinh_chu', 'moi_gioi', 'pass_phong', 'van_hanh_mini', 'chua_xac_dinh')),
    n_listings         INT NOT NULL DEFAULT 0,
    n_locations        INT NOT NULL DEFAULT 0,
    n_property_types   INT NOT NULL DEFAULT 0,
    source_active_ads  INT,                -- số tin đang đăng (Chợ Tốt)
    is_company_ad      BOOLEAN,            -- cờ company_ad của Chợ Tốt
    first_seen_at      TIMESTAMPTZ,
    last_seen_at       TIMESTAMPTZ,
    CHECK (phone_hash IS NOT NULL OR source_poster_id IS NOT NULL)
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_dim_poster_source_id
    ON dw.dim_poster (source_key, source_poster_id) WHERE source_poster_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_dim_poster_phone_hash ON dw.dim_poster (phone_hash);
CREATE INDEX IF NOT EXISTS ix_dim_poster_cluster ON dw.dim_poster (owner_cluster_id);

CREATE TABLE IF NOT EXISTS dw.dim_broker (
    broker_key    SERIAL PRIMARY KEY,
    espo_user_id  TEXT NOT NULL UNIQUE,
    name          TEXT NOT NULL,
    team          TEXT
);

CREATE TABLE IF NOT EXISTS dw.dim_lead_status (
    lead_status_key SMALLINT PRIMARY KEY,
    code            TEXT NOT NULL UNIQUE,
    name            TEXT NOT NULL,
    sort_order      SMALLINT NOT NULL
);
INSERT INTO dw.dim_lead_status VALUES
    (1, 'moi',              'Mới',                 1),
    (2, 'dang_lien_he',     'Đang liên hệ',        2),
    (3, 'xac_minh_chinh_chu','Xác minh chính chủ', 3),
    (4, 'loai_moi_gioi',    'Loại (môi giới)',     4),
    (5, 'da_ky_gui',        'Đã ký gửi',           5),
    (6, 'da_cho_thue',      'Đã cho thuê',         6)
ON CONFLICT DO NOTHING;

CREATE TABLE IF NOT EXISTS dw.dim_model (
    model_key   SERIAL PRIMARY KEY,
    name        TEXT NOT NULL,             -- owner_score, extractor, keyword_baseline
    version     TEXT NOT NULL,
    trained_at  DATE,
    UNIQUE (name, version)
);
