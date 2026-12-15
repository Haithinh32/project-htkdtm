-- Cổng quản trị (src/backend/admin, src/frontend) và scheduler: lịch sử chạy job, cấu hình vận hành.
-- Chạy lại được (IF NOT EXISTS). Cổng quản trị tự chạy file này khi khởi động.

-- Mỗi lần chạy một job (từ giao diện quản trị hoặc từ lịch tự động)
CREATE TABLE IF NOT EXISTS ops.job_run (
    id            BIGSERIAL PRIMARY KEY,
    job           TEXT NOT NULL,
    status        TEXT NOT NULL DEFAULT 'running'
        CHECK (status IN ('running', 'success', 'failed', 'cancelled')),
    triggered_by  TEXT NOT NULL,                -- tên đăng nhập hoặc 'scheduler'
    params        JSONB NOT NULL DEFAULT '{}',  -- tham số đã che (không chứa SĐT, mật khẩu)
    current_step  TEXT,
    started_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at   TIMESTAMPTZ,
    exit_code     INT,
    output        TEXT NOT NULL DEFAULT ''      -- phần cuối output, đã che khóa / mật khẩu
);
CREATE INDEX IF NOT EXISTS job_run_job_idx ON ops.job_run (job, started_at DESC);

-- Cấu hình vận hành đổi được trên giao diện (vd bật/tắt lịch chạy tự động).
-- Giá trị bí mật (API key EspoCRM) lưu mã hóa pgp_sym_encrypt bằng PHONE_ENC_KEY.
CREATE TABLE IF NOT EXISTS ops.app_setting (
    key         TEXT PRIMARY KEY,
    value       TEXT,
    value_enc   BYTEA,
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by  TEXT
);
