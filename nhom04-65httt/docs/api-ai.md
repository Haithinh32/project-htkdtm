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

## `POST /extract/llm` (tầng 3 Gemini, theo lô)

Chỉ bật khi service có `GEMINI_API_KEY` (`/health` trả `gemini_enabled: true`), nếu không trả 503.
ETL gọi qua `src/backend/etl/extract_gemini.py` cho tin trong kho còn thiếu trường.

```json
{"items": [{"id": "0", "title": "...", "text": "...", "fields": ["area_m2", "bedrooms"]}]}
```

- Tối đa 25 tin mỗi lô. `fields` là các trường kho đang thiếu (để trống = mọi trường).
- Service tự che SĐT, chạy lại tầng 1-2, chỉ gửi Gemini **các cụm bằng chứng** của trường còn thiếu
  (không gửi văn bản tin). Giá trị Gemini trả về phải khớp một cụm có thật trong văn bản gốc.
- Hết hạn mức ngày: 429. Lỗi khác: 503.

```json
{"results": [{"id": "0", "status": "completed", "added": {"bedrooms": 2, "price_vnd": null, "area_m2": null, "property_type": null},
              "local": {"area_m2": 30.0, "...": null}}],
 "sent_to_gemini": 1, "gemini_calls": 1, "added_fields": 1, "model": "gemini-3.5-flash-lite"}
```

`status`: `local` (tầng 1-2 tự tìm được, không gọi Gemini), `no_evidence` (văn bản không có thông tin),
`completed` (Gemini bổ sung, đã kiểm chứng), `rejected_or_null` / `no_answer` (Gemini không chắc hoặc giá trị bị loại).

## `POST /score`

Gọi cho mỗi người đăng có tin mới trong lượt ETL, **sau khi** đã tính đặc trưng hành vi.

Yêu cầu:
```json
{
  "poster_key": 12,
  "source": "chotot",
  "features": {
    "n_listings": 1,
    "n_locations": 1,
    "n_property_types": 1,
    "source_active_ads": null,
    "is_company_ad": false
  },
  "texts": ["Chính chủ cho thuê phòng"]
}
```
`n_*` tính trên cả cụm chủ nhà (`owner_cluster_id`). `texts`: tối đa 5 tiêu đề mới nhất. Trường tùy chọn `description` chứa tối đa 700 ký tự từ mô tả RAW gần nhất đã che SĐT. Cả baseline và LR dùng mô tả để tìm từ khóa. Độ dài và độ tương đồng tiêu đề chỉ tính trên `texts`.

Phản hồi:
```json
{
  "predicted_group": "chinh_chu",
  "owner_score": 90.0,
  "reasons": ["Có từ khóa chính chủ"],
  "model_name": "owner_score_baseline",
  "model_version": "0.1"
}
```
`predicted_group` ∈ `chinh_chu`, `moi_gioi`, `pass_phong`, `van_hanh_mini` (giá trị khác bị bỏ qua).
`owner_score` 0–100. ETL ghi một dòng `dw.fact_owner_score`, cập nhật `dim_poster.poster_group`,
và thêm mô hình vào `dw.dim_model` nếu chưa có. Tên trong kho theo đề cương (mục 8.2, 9.2):

| API trả `model_name` | `dim_model.name` | `dim_model.version` |
|---|---|---|
| `owner_score` | `owner_score` (LR V4) | Phiên bản LR kèm 12 ký tự đầu của SHA-256 artifact |
| `owner_score_logistic` | `owner_score` (mô hình chính) | `owner_score_logistic@<model_version>` |
| `owner_score_baseline` | `keyword_baseline` (baseline từ khóa) | `owner_score_baseline@<model_version>` |
| tên khác | giữ nguyên | `<model_version>` |

Chỉ AI quyết định lead (`ops.v_lead_candidates`, xem `src/backend/etl/owner_decision.py`):
`owner_score` (Logistic Regression) trước, chưa có thì `gemini_owner`. `keyword_baseline` không bao giờ
quyết định lead vì chỉ dò từ khóa, không xét hành vi; nó chỉ dùng làm mốc so sánh. Người đăng có từ 10 tin
hoặc ở từ 4 phường không thành lead chính chủ dù mô hình nào xếp. Mô hình quyền thấp hơn chấm sau không
đè `dim_poster.poster_group` của mô hình quyền cao hơn.

## Triển khai Owner Score V4

Đặt `AI_OWNER_MODEL_HOST` trong `.env` trỏ tới thư mục mô hình tin cậy ngoài Git, chứa `split.json` và ba tệp Joblib từ cùng lần huấn luyện. Đặt `AI_OWNER_MODEL_CONFIG=LR2`. Compose gắn thư mục chỉ đọc và tự đặt `AI_OWNER_MODEL_DIR=/models/owner` bên trong API.

Chạy `docker compose up -d --build api`. Kiểm tra `GET /health` có `trained_model_loaded=true`, `score_mode=logistic_regression` và `model_name=owner_score`. Khi gọi `POST /score`, điểm là 100 lần xác suất lớp chính chủ, làm tròn hai chữ số. Nhóm dự đoán là lớp có xác suất lớn nhất. Để quay về baseline, xóa giá trị cả hai biến trong `.env` rồi tạo lại service API.
