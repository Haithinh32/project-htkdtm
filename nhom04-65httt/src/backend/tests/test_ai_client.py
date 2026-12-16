import json

import httpx

from etl.ai_client import AIClient, dw_model
from etl.normalize import CAN_HO_MINI
from etl.transform import ListingRecord


def make_client(handler):
    return AIClient(base_url="http://ai.test", transport=httpx.MockTransport(handler))


def test_tat_khi_chua_cau_hinh():
    ai = AIClient(base_url="")
    rec = ListingRecord(source="chotot", source_id="1", title="x")
    assert not ai.enabled and not ai.fill_missing(rec)


def test_fill_missing_chi_dien_truong_trong_va_che_sdt():
    sent = {}

    def handler(request):
        sent.update(json.loads(request.content))
        return httpx.Response(200, json={"price_vnd": 9_999_999, "area_m2": 30,
                                         "property_type": "can_ho_mini", "bedrooms": 1})

    rec = ListingRecord(source="phongtro123", source_id="1", title="Phòng đẹp LH 0912345678",
                        description="Gọi 0987.654.321", price_vnd=3_000_000)
    assert make_client(handler).fill_missing(rec)
    assert rec.price_vnd == 3_000_000                 # đã có -> giữ nguyên
    assert rec.area_m2 == 30 and rec.property_type_key == CAN_HO_MINI and rec.bedrooms == 1
    assert rec.price_per_m2 == 100_000
    assert "0912345678" not in json.dumps(sent) and "[SĐT]" in sent["title"]
    assert sent["text"] == "Gọi [SĐT]"
    assert rec.ai_filled and rec.extract_method == "ai"


def test_khong_goi_khi_du_truong():
    def handler(request):
        raise AssertionError("không được gọi API")

    rec = ListingRecord(source="chotot", source_id="1", price_vnd=1, area_m2=20, property_type_key=4)
    assert not make_client(handler).fill_missing(rec)


def test_goi_khi_chi_thieu_phong_ngu_nha_nguyen_can_chung_cu():
    def handler(request):
        return httpx.Response(200, json={"price_vnd": None, "area_m2": None, "property_type": None, "bedrooms": 2})

    rec = ListingRecord(source="phongtro123", source_id="1", title="Chung cư 2PN", price_vnd=9_000_000,
                        area_m2=60, property_type_key=2)
    assert make_client(handler).fill_missing(rec) and rec.bedrooms == 2

    # Phòng trọ không có số phòng ngủ là bình thường -> không gọi
    def boom(request):
        raise AssertionError("không được gọi API")

    tro = ListingRecord(source="phongtro123", source_id="2", price_vnd=1, area_m2=20, property_type_key=4)
    assert not make_client(boom).fill_missing(tro)


def test_api_loi_khong_lam_hong_etl():
    ai = make_client(lambda request: httpx.Response(500))
    rec = ListingRecord(source="chotot", source_id="1", title="x")
    assert not ai.fill_missing(rec)
    assert ai.failures == 1 and rec.area_m2 is None


def test_ten_mo_hinh_theo_de_cuong():
    # Logistic Regression là mô hình chính, baseline từ khóa tách riêng; tên API giữ trong version
    assert dw_model({"model_name": "owner_score_logistic", "model_version": "1.0"}) == (
        "owner_score", "owner_score_logistic@1.0")
    assert dw_model({"model_name": "owner_score_baseline", "model_version": "0.1"}) == (
        "keyword_baseline", "owner_score_baseline@0.1")
    assert dw_model({"model_name": "owner_score", "model_version": 2}) == ("owner_score", "2")
    assert dw_model({}) == ("owner_score", "unknown")


def test_score_masks_description_and_skips_abstention():
    from unittest.mock import Mock

    def handler(request):
        body = json.loads(request.content)
        assert body["description"] == "Liên hệ [SĐT]"
        return httpx.Response(200, json={"predicted_group": None, "owner_score": None})

    conn = Mock()
    conn.execute.return_value.fetchall.return_value = [dict(
        poster_key=1, source="chotot", n_listings=1, n_locations=1,
        n_property_types=1, source_active_ads=None, is_company_ad=False,
        titles=["Cho thuê"], description="Liên hệ 0912345678",
    )]
    assert make_client(handler).score_posters(conn, [1]) == 0
    assert conn.execute.call_count == 1


def test_api_khong_dien_duoc_thi_khong_tinh_la_ai():
    rec = ListingRecord(source="chotot", source_id="1", price_vnd=1, property_type_key=4)
    assert make_client(lambda request: httpx.Response(200, json={"area_m2": None})).fill_missing(rec)
    assert not rec.ai_filled and rec.extract_method == "cho_san"
