from crawler.chotot import listing_payload, poster_payload
from crawler.export_label_studio import to_task
from etl.phone import mask_phone

AD = {
    "ad_id": 1, "list_id": 999, "subject": "Cho thuê phòng", "body": "Gọi 0912 345 678",
    "price": 3_000_000, "size": 20, "category": 1050, "company_ad": True,
    "account_id": 42, "account_oid": "abc", "full_name": "A",
    "seller_info": {"full_name": " B ", "live_ads": 28, "sold_ads": 14},
    "images": ["x.jpg"], "avatar": "y.jpg",          # trường không cần, phải bị bỏ
}


def test_listing_payload_chi_giu_truong_can_thiet():
    p = listing_payload(AD)
    assert p["url"] == "https://www.chotot.com/999.htm"
    assert p["price"] == 3_000_000
    assert "images" not in p and "avatar" not in p and "seller_info" not in p


def test_poster_payload():
    assert poster_payload(AD) == {
        "account_id": 42, "account_oid": "abc", "full_name": "B",
        "live_ads": 28, "sold_ads": 14, "company_ad": True, "has_shop": False,
    }


def test_mask_phone_cac_dinh_dang():
    for s in ["0912345678", "0912 345 678", "0912.345.678", "+84912345678", "84 912 345 678"]:
        assert mask_phone(f"LH {s} gặp chủ") == "LH [SĐT] gặp chủ", s
    assert mask_phone("Giá 3500000 đ, 25m2") == "Giá 3500000 đ, 25m2"


def test_to_task_chotot_che_sdt():
    task = to_task({"source": "chotot", "source_id": "999", "payload": listing_payload(AD)})
    assert task["data"]["text"] == "Gọi [SĐT]"
    assert task["data"]["source_id"] == "999"
