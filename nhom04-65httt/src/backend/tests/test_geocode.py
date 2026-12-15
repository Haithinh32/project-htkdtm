"""Tọa độ cho bản đồ nhiệt: tọa độ nguồn, tên đường, tra theo đường."""
import httpx
import pytest

from etl.geocode import Nominatim, km_between, queries
from etl.transform import from_chotot, hanoi_point, street_name


def test_hanoi_point_keeps_only_hanoi():
    assert hanoi_point("21.0352", "105.8231") == (21.0352, 105.8231)
    assert hanoi_point(10.6, 106.7) is None          # TP.HCM
    assert hanoi_point(None, 105.8) is None
    assert hanoi_point("abc", "105.8") is None


@pytest.mark.parametrize("address, expected", [
    ("12A Ngõ 34 Đường Khương Trung, Phường Khương Đình, Hà Nội", "Đường Khương Trung"),
    ("Số 5 Phố Đội Cấn, Phường Ba Đình, Hà Nội", "Phố Đội Cấn"),
    ("Phường Xuân Đỉnh, Hà Nội", None),
    ("", None),
    (None, None),
])
def test_street_name_drops_house_number(address, expected):
    assert street_name(address) == expected


def test_chotot_coordinates():
    base = {"subject": "Cho thuê phòng", "price": 3000000, "region_name": "Hà Nội",
            "area_name": "Quận Ba Đình", "size": 20}
    rec = from_chotot("1", [{**base, "latitude": 21.035, "longitude": 105.823}])
    assert (rec.lat, rec.lon) == (21.035, 105.823)
    rec = from_chotot("2", [{**base, "latitude": 10.6, "longitude": 106.7}])
    assert rec.lat is None and rec.lon is None


def test_queries_skip_unknown_ward():
    assert queries("Đường Láng", "Phường Láng", "Quận Đống Đa") == [
        "Đường Láng, Phường Láng, Hà Nội", "Đường Láng, Quận Đống Đa, Hà Nội", "Đường Láng, Hà Nội"]
    assert queries("Đường Láng", "Chưa xác định", None) == ["Đường Láng, Hà Nội"]


def test_km_between():
    assert km_between(21.0, 105.8, 21.0, 105.8) == 0
    assert 1.0 < km_between(21.0, 105.80, 21.0, 105.81) < 1.1


def test_nominatim_stops_when_blocked():
    geo = Nominatim(transport=httpx.MockTransport(lambda r: httpx.Response(429)), min_interval=0)
    with pytest.raises(PermissionError):
        geo.search("Đường Láng, Hà Nội")


def test_nominatim_parses_hit_and_sends_no_house_number():
    seen = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen["q"] = req.url.params["q"]
        seen["ua"] = req.headers["user-agent"]
        return httpx.Response(200, json=[{"lat": "21.02", "lon": "105.80"}])

    geo = Nominatim(transport=httpx.MockTransport(handler), min_interval=0)
    assert geo.search(queries("Đường Láng", "Phường Láng", None)[0]) == (21.02, 105.80)
    assert seen["q"] == "Đường Láng, Phường Láng, Hà Nội" and seen["ua"]
