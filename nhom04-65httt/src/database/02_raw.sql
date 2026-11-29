-- Staging: lưu nguyên trạng dữ liệu lấy về để có thể chạy lại ETL.
-- Chỉ ghi phiên bản mới khi nội dung thay đổi (theo payload_hash) để tránh phình dữ liệu.

CREATE TABLE IF NOT EXISTS raw.listing_raw (
    raw_id        BIGSERIAL PRIMARY KEY,
    source        TEXT        NOT NULL,              -- phongtro123, chotot, ...
    source_id     TEXT        NOT NULL,              -- mã tin trên nguồn
    url           TEXT,
    payload       JSONB       NOT NULL,              -- JSON-LD / JSON API
    html          TEXT,                              -- HTML trang chi tiết (nếu có)
    payload_hash  CHAR(64)    NOT NULL,              -- sha256 của payload
    run_id        BIGINT,                            -- ops.crawl_run
    crawled_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_listing_raw_version UNIQUE (source, source_id, payload_hash)
);

CREATE INDEX IF NOT EXISTS ix_listing_raw_source_id ON raw.listing_raw (source, source_id);
CREATE INDEX IF NOT EXISTS ix_listing_raw_crawled_at ON raw.listing_raw (crawled_at);

-- Theo dõi lần đầu/lần cuối thấy tin trên nguồn, dùng để đánh dấu "có thể đã cho thuê"
-- và tính số ngày hiển thị.
CREATE TABLE IF NOT EXISTS raw.listing_seen (
    source        TEXT        NOT NULL,
    source_id     TEXT        NOT NULL,
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_seen_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (source, source_id)
);

-- Thông tin người đăng lấy riêng (trang chi tiết Phongtro123, thông tin shop Chợ Tốt)
CREATE TABLE IF NOT EXISTS raw.poster_raw (
    raw_id           BIGSERIAL PRIMARY KEY,
    source           TEXT        NOT NULL,
    source_poster_id TEXT        NOT NULL,
    payload          JSONB       NOT NULL,
    payload_hash     CHAR(64)    NOT NULL,
    run_id           BIGINT,
    crawled_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_poster_raw_version UNIQUE (source, source_poster_id, payload_hash)
);
