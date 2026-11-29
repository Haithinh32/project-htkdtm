-- Schema và extension cho hệ thống
-- raw : staging, dữ liệu thô nguyên trạng
-- dw  : kho dữ liệu Star Schema (chỉ lưu bản băm số điện thoại)
-- ops : vận hành (nhật ký chạy, nhật ký chất lượng, số điện thoại mã hóa)

CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS postgis;

CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS dw;
CREATE SCHEMA IF NOT EXISTS ops;
