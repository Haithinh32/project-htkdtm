# Hợp đồng API AI (phase 4) ↔ ETL (phase 3)

ETL gọi API qua [`src/backend/etl/ai_client.py`](../src/backend/etl/ai_client.py), địa chỉ lấy từ
`AI_API_URL` trong `.env` (ví dụ `http://api:8000` khi chạy trong Docker Compose).
`AI_API_URL` trống thì ETL bỏ qua cả hai bước; API lỗi hoặc quá 30 giây thì ETL ghi cảnh báo và chạy tiếp.

**Quyền riêng tư:** ETL đã che mọi SĐT thành `[SĐT]` trước khi gửi. API không được gửi tên hay SĐT
dạng rõ sang Gemini.

## `POST /extract`

Chỉ được gọi cho tin còn thiếu giá, diện tích hoặc loại hình. ETL chỉ dùng kết quả để điền **trường còn trống**.

Yêu cầu:
```json
{ "source": "phongtro123", "title": "Cho thuê phòng ...", "text": "Phòng 25m2 ... LH [SĐT]" }
```

Phản hồi (mọi trường đều không bắt buộc, không trích được thì để `null`):
```json
{
  "price_vnd": 3500000,
  "area_m2": 25,
  "property_type": "phong_tro",
  "bedrooms": 1
}
```
`property_type` ∈ `nha_nguyen_can`, `chung_cu`, `can_ho_mini`, `phong_tro`.
`price_vnd`, `area_m2` có thể là số hoặc chuỗi ("3tr5", "25 m2"): ETL chuẩn hóa lại.

## `POST /score`

Gọi cho mỗi người đăng có tin mới trong lượt ETL, **sau khi** đã tính đặc trưng hành vi.

Yêu cầu:
```json
{
  "poster_key": 12,
  "source": "chotot",
  "features": {
    "n_listings": 3,
    "n_locations": 2,
    "n_property_types": 1,
    "source_active_ads": 28,
    "is_company_ad": true
  },
  "texts": ["Tiêu đề tin 1", "Tiêu đề tin 2"]
}
```
`n_*` tính trên cả cụm chủ nhà (`owner_cluster_id`). `texts`: tối đa 5 tiêu đề mới nhất.

Phản hồi:
```json
{
  "predicted_group": "chinh_chu",
  "owner_score": 85.5,
  "reasons": ["1 tin, 1 khu vực", "có từ 'chính chủ'"],
  "model_name": "owner_score_baseline",
  "model_version": "0.1"
}
```
`predicted_group` ∈ `chinh_chu`, `moi_gioi`, `pass_phong`, `van_hanh_mini` (giá trị khác bị bỏ qua).
`owner_score` 0–100. ETL ghi một dòng `dw.fact_owner_score`, cập nhật `dim_poster.poster_group`,
và thêm mô hình vào `dw.dim_model` nếu chưa có. Tên trong kho theo đề cương (mục 8.2, 9.2):

| API trả `model_name` | `dim_model.name` | `dim_model.version` |
|---|---|---|
| `owner_score_logistic` | `owner_score` (mô hình chính) | `owner_score_logistic@<model_version>` |
| `owner_score_baseline` | `keyword_baseline` (baseline từ khóa) | `owner_score_baseline@<model_version>` |
| tên khác | giữ nguyên | `<model_version>` |

Lead (`ops.v_lead_candidates`) lấy theo `owner_score`. Người đăng chưa được mô hình chính chấm
thì tạm dùng `keyword_baseline`.
