import pytest

from crawler.storage import BlockedError, check_blocked, payload_hash


def test_payload_hash_khong_phu_thuoc_thu_tu_khoa():
    assert payload_hash({"a": 1, "b": "Hà Nội"}) == payload_hash({"b": "Hà Nội", "a": 1})


def test_payload_hash_doi_khi_noi_dung_doi():
    assert payload_hash({"price": 5_000_000}) != payload_hash({"price": 5_500_000})


@pytest.mark.parametrize("code", [403, 429])
def test_check_blocked_theo_ma_http(code):
    with pytest.raises(BlockedError) as e:
        check_blocked(code)
    assert e.value.http_code == code


def test_check_blocked_phat_hien_captcha():
    with pytest.raises(BlockedError):
        check_blocked(200, "<html><title>Just a moment...</title></html>")


def test_check_blocked_trang_binh_thuong():
    check_blocked(200, "<html><title>Cho thuê phòng trọ Hà Nội</title></html>")
