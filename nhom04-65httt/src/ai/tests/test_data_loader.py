
from data_loader import summarize


# Commit 08 - Kiem thu du lieu thuc te
def test_summary_counts_titles_and_coverage():

    listings = [
        {
            "source": "chotot",
            "title": "Phong 25m2",
            "area_m2": 25
        },
        {
            "source": "phongtro123",
            "title": " ",
            "price_vnd": 3000000
        },
        {
            "source": "chotot",
            "title": "Cho thue phong"
        }
    ]

    posters = [
        {"poster_group": "chua_xac_dinh"},
        {"poster_group": "chua_xac_dinh"}
    ]

    calls = []

    def extract(title):

        calls.append(title)

        return {
            "area_m2": 25 if "25m2" in title else None
        }

    report = summarize(
        listings,
        posters,
        0,
        extract
    )

    assert report["listings_total"] == 3

    assert report["listings_with_title"] == 2

    assert report["listings_by_source"] == {
        "chotot": 2,
        "phongtro123": 1
    }

    assert report["posters_total"] == 2

    assert report["poster_groups"] == {
        "chua_xac_dinh": 2
    }

    assert report["dw_reference_available"]["price_vnd"] == 1

    assert report["regex_extracted_from_titles"]["area_m2"] == 1

    assert report["regex_coverage_percent"]["area_m2"] == 50.0

    assert calls == [
        "Phong 25m2",
        "Cho thue phong"
    ]

    assert "Phong 25m2" not in str(report)


# Kiem thu truong hop du lieu rong
def test_empty_data():

    report = summarize(
        [],
        [],
        0,
        lambda _: {}
    )

    assert report["listings_total"] == 0

    assert report["posters_total"] == 0

    assert report["regex_coverage_percent"]["area_m2"] is None

    assert report["poster_groups"] == {}
