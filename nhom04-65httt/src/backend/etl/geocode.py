"""Tra tọa độ theo tên đường cho tin không có tọa độ (Phongtro123) để bản đồ nhiệt không dồn về tâm phường.

- Dùng OpenStreetMap Nominatim, theo chính sách sử dụng: tối đa 1 yêu cầu/giây, User-Agent riêng,
  kết quả lưu ops.geocode_cache nên mỗi (đường, phường) chỉ hỏi một lần.
- Chỉ gửi "tên đường, phường/quận, Hà Nội": không số nhà, không tên / SĐT người đăng.
- Kết quả cách tâm phường quá MAX_KM thì bỏ (trùng tên đường ở nơi khác), tin giữ tâm phường.

    python -m etl.geocode [--limit N]
"""
import argparse
import logging
import math
import time

import httpx

import db
from config import settings

log = logging.getLogger(__name__)

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
GEO_SOURCE = "duong"
MIN_INTERVAL_S = 1.1
MAX_KM = 4.0
# Khung Hà Nội (lon trái, lat trên, lon phải, lat dưới) cho tham số viewbox
VIEWBOX = "105.28,21.39,106.03,20.53"

PENDING_SQL = """
SELECT f.street, l.ward_new, l.district_old,
       ST_Y(l.centroid::geometry) AS c_lat, ST_X(l.centroid::geometry) AS c_lon
FROM dw.fact_listing f
JOIN dw.dim_location l ON l.location_key = f.location_key
WHERE f.lat IS NULL AND f.street IS NOT NULL AND l.centroid IS NOT NULL
GROUP BY 1, 2, 3, 4, 5
ORDER BY count(*) DESC
LIMIT %(limit)s
"""


def km_between(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def queries(street: str, ward: str | None, district: str | None) -> list[str]:
    """Câu hỏi theo thứ tự: theo phường mới, theo quận cũ (OSM có thể chưa có tên phường mới)."""
    out = []
    for area in (ward, district):
        if area and area != "Chưa xác định":
            out.append(f"{street}, {area}, Hà Nội")
    out.append(f"{street}, Hà Nội")
    return list(dict.fromkeys(out))


class Nominatim:
    def __init__(self, transport: httpx.BaseTransport | None = None, min_interval: float = MIN_INTERVAL_S):
        self._client = httpx.Client(timeout=30, transport=transport,
                                    headers={"User-Agent": settings.user_agent, "Accept-Language": "vi"})
        self.min_interval = min_interval
        self._last = 0.0
        self.calls = 0

    def search(self, q: str) -> tuple[float, float] | None:
        gap = self.min_interval - (time.monotonic() - self._last)
        if gap > 0:
            time.sleep(gap)
        self._last = time.monotonic()
        self.calls += 1
        resp = self._client.get(NOMINATIM_URL, params={
            "q": q, "format": "jsonv2", "limit": 1, "countrycodes": "vn",
            "viewbox": VIEWBOX, "bounded": 1,
        })
        if resp.status_code in (403, 429):
            # Bị giới hạn / chặn: dừng, không cố vượt (giống quy tắc của crawler)
            raise PermissionError(f"Nominatim trả {resp.status_code}")
        resp.raise_for_status()
        hits = resp.json()
        return (float(hits[0]["lat"]), float(hits[0]["lon"])) if hits else None


def _cached(conn, q: str) -> tuple[bool, tuple[float, float] | None]:
    row = conn.execute("SELECT lat, lon, found FROM ops.geocode_cache WHERE query = %s", (q,)).fetchone()
    if row is None:
        return False, None
    return True, (row["lat"], row["lon"]) if row["found"] else None


def _remember(conn, q: str, point: tuple[float, float] | None) -> None:
    conn.execute(
        """
        INSERT INTO ops.geocode_cache (query, lat, lon, found) VALUES (%s, %s, %s, %s)
        ON CONFLICT (query) DO UPDATE SET lat = EXCLUDED.lat, lon = EXCLUDED.lon,
                                          found = EXCLUDED.found, fetched_at = now()
        """,
        (q, point[0] if point else None, point[1] if point else None, point is not None),
    )


def locate(conn, geo: Nominatim, street: str, ward: str | None, district: str | None,
           c_lat: float, c_lon: float) -> tuple[float, float] | None:
    """Điểm đầu tiên (theo thứ tự câu hỏi) nằm trong MAX_KM quanh tâm phường."""
    for q in queries(street, ward, district):
        hit, point = _cached(conn, q)
        if not hit:
            point = geo.search(q)
            _remember(conn, q, point)
        if point and km_between(point[0], point[1], c_lat, c_lon) <= MAX_KM:
            return point
    return None


def run(limit: int | None = None, geo: Nominatim | None = None) -> dict:
    geo = geo or Nominatim()
    stats = {"streets": 0, "located": 0, "listings": 0, "calls": 0, "stopped": None}
    with db.connect() as conn:
        pending = conn.execute(PENDING_SQL, {"limit": limit}).fetchall()
        for n, row in enumerate(pending, 1):
            stats["streets"] += 1
            try:
                point = locate(conn, geo, row["street"], row["ward_new"], row["district_old"],
                               row["c_lat"], row["c_lon"])
            except PermissionError as e:
                stats["stopped"] = str(e)
                break
            except (httpx.HTTPError, ValueError, KeyError) as e:
                log.warning("Tra tọa độ lỗi: %s", type(e).__name__)
                continue
            if point:
                stats["located"] += 1
                cur = conn.execute(
                    """
                    UPDATE dw.fact_listing f SET lat = %s, lon = %s, geo_source = %s
                    FROM dw.dim_location l
                    WHERE l.location_key = f.location_key AND f.lat IS NULL
                      AND f.street = %s AND l.ward_new = %s
                      AND l.district_old IS NOT DISTINCT FROM %s
                    """,
                    (point[0], point[1], GEO_SOURCE, row["street"], row["ward_new"], row["district_old"]),
                )
                stats["listings"] += cur.rowcount
            conn.commit()
            if n % 100 == 0:
                log.info("Tra tọa độ: %d/%d đường", n, len(pending))
    stats["calls"] = geo.calls
    return stats


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    ap = argparse.ArgumentParser(description="Tra tọa độ theo tên đường (Nominatim)")
    ap.add_argument("--limit", type=int, default=None)
    print(run(limit=ap.parse_args().limit))
