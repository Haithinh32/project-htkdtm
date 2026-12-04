-- Phần CRM (Lộc, phase 5): ánh xạ lead EspoCRM <-> chủ nhà và mốc đồng bộ của các job.
-- Đặt ở schema ops vì là dữ liệu vận hành, không phải dữ liệu phân tích.

-- Mỗi chủ nhà (đã gộp theo owner_cluster_id) ứng với đúng 1 lead trong EspoCRM.
-- owner_key = 'c<owner_cluster_id>' nếu đã gộp cụm, ngược lại 'p<poster_key>'.
CREATE TABLE IF NOT EXISTS ops.crm_lead_map (
    espo_lead_id    TEXT PRIMARY KEY,
    owner_key       TEXT NOT NULL UNIQUE,
    poster_key      INT REFERENCES dw.dim_poster (poster_key) ON DELETE SET NULL,
    phone_hash      CHAR(64) NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_pushed_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_crm_lead_map_phone ON ops.crm_lead_map (phone_hash);

-- Mốc chạy tăng dần của các job CRM / email (giá trị dạng chữ: thời điểm hoặc id)
CREATE TABLE IF NOT EXISTS ops.job_state (
    job         TEXT PRIMARY KEY,
    last_value  TEXT NOT NULL,
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Mỗi lần bấm "Liên hệ" được EspoCRM ghi lại, job đồng bộ chép sang ops.phone_view_log.
-- espo_log_id giúp chép lại nhiều lần không bị trùng.
ALTER TABLE ops.phone_view_log ADD COLUMN IF NOT EXISTS espo_log_id TEXT;
CREATE UNIQUE INDEX IF NOT EXISTS uq_phone_view_log_espo ON ops.phone_view_log (espo_log_id);
