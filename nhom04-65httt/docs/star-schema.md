# Sơ đồ Star Schema – kho `dw`

Galaxy schema: 3 bảng Fact dùng chung 8 bảng Dim. Định nghĩa đầy đủ trong
[`src/database/03_dw_dims.sql`](../src/database/03_dw_dims.sql) và
[`04_dw_facts.sql`](../src/database/04_dw_facts.sql).

GitHub và VS Code (extension Markdown Preview Mermaid) vẽ trực tiếp sơ đồ dưới đây.
Muốn xuất ảnh cho báo cáo: dán khối `mermaid` vào <https://mermaid.live> → Export PNG/SVG.

```mermaid
erDiagram
    dim_time          ||--o{ fact_listing       : "posted / first_seen / last_seen"
    dim_location      ||--o{ fact_listing       : location_key
    dim_property_type ||--o{ fact_listing       : property_type_key
    dim_source        ||--o{ fact_listing       : source_key
    dim_poster        ||--o{ fact_listing       : poster_key
    dim_source        ||--o{ dim_poster         : source_key

    dim_poster        ||--o{ fact_owner_score   : poster_key
    dim_model         ||--o{ fact_owner_score   : model_key
    dim_time          ||--o{ fact_owner_score   : scored_date_key

    dim_poster        ||--o{ fact_lead_activity : poster_key
    dim_broker        ||--o{ fact_lead_activity : broker_key
    dim_lead_status   ||--o{ fact_lead_activity : "from / to status"
    dim_time          ||--o{ fact_lead_activity : changed_date_key

    fact_listing {
        bigint  listing_key PK
        smallint source_key FK
        text    source_listing_id
        int     poster_key FK
        int     location_key FK
        smallint property_type_key FK
        int     posted_date_key FK
        bigint  price_vnd
        numeric area_m2
        numeric price_per_m2
        smallint bedrooms
        smallint n_images
        int     days_visible
        boolean is_active
        boolean is_price_anomaly
        boolean is_area_anomaly
    }
    fact_owner_score {
        bigint  score_id PK
        int     poster_key FK
        int     model_key FK
        int     scored_date_key FK
        numeric owner_score
        text    predicted_group
        text    true_group
        jsonb   reasons
    }
    fact_lead_activity {
        bigint  activity_id PK
        text    espo_lead_id
        int     poster_key FK
        int     broker_key FK
        smallint from_status_key FK
        smallint to_status_key FK
        int     changed_date_key FK
        numeric hours_in_prev_status
        boolean is_conversion
    }
    dim_time {
        int      date_key PK
        date     full_date
        smallint iso_week
        smallint month
        smallint quarter
        smallint year
        boolean  is_weekend
    }
    dim_location {
        int       location_key PK
        text      province
        text      ward_new
        text      district_old
        geography centroid
    }
    dim_property_type {
        smallint property_type_key PK
        text     code
        text     name
    }
    dim_source {
        smallint source_key PK
        text     code
        text     name
        text     method
    }
    dim_poster {
        int     poster_key PK
        smallint source_key FK
        text    source_poster_id
        char    phone_hash
        int     owner_cluster_id
        text    poster_group
        int     n_listings
        int     n_locations
        int     n_property_types
        boolean is_company_ad
    }
    dim_broker {
        int  broker_key PK
        text espo_user_id
        text name
        text team
    }
    dim_lead_status {
        smallint lead_status_key PK
        text     code
        text     name
        smallint sort_order
    }
    dim_model {
        int  model_key PK
        text name
        text version
        date trained_at
    }
```

## Ghi chú thiết kế
- **Grain:** `fact_listing` = 1 tin đăng; `fact_owner_score` = 1 người đăng × 1 lần chấm × 1 mô hình;
  `fact_lead_activity` = 1 lead × 1 lần đổi trạng thái.
- **Dim dùng chung (conformed):** `dim_time`, `dim_poster` nối cả 3 bảng Fact, cho phép so sánh
  nguồn cung, Owner Score và hiệu quả lead trên cùng một người đăng.
- **Role-playing dimension:** `dim_time` đóng 3 vai trong `fact_listing` (ngày đăng, lần đầu thấy,
  lần cuối thấy); `dim_lead_status` đóng 2 vai (trạng thái trước, trạng thái sau).
- **Bảo vệ SĐT:** `dim_poster` chỉ có `phone_hash` (SHA-256 + salt). Bản mã hóa nằm ở
  `ops.contact`, ngoài kho.
- **Drill-down địa lý:** `dim_location` giữ cả phường mới và quận cũ.
