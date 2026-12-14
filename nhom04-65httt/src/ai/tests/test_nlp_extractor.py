
from types import SimpleNamespace

from nlp_extractor import (
    collect_entities,
    analyze_text
)

from extraction_pipeline import (
    extract_with_nlp,
    extract_listing_for_etl
)


# Tao backend gia lap de kiem thu logic
def make_backend(rows):

    return SimpleNamespace(

        sent_tokenize=lambda text: [text],

        word_tokenize=lambda text: text.split(),

        ner=lambda text: rows
    )


# 1. Kiem thu gom nhan BIO
def test_collect_person_entity():

    entities = collect_entities(
        "Chủ nhà Nguyễn Văn A",
        [
            ("Chủ nhà", "N", "B-NP", "O"),
            ("Nguyễn", "Np", "B-NP", "B-PER"),
            ("Văn", "Np", "I-NP", "I-PER"),
            ("A", "Np", "I-NP", "I-PER")
        ]
    )

    assert len(entities) == 1

    assert entities[0]["type"] == "PER"

    assert entities[0]["text"] == "Nguyễn Văn A"


# 2. Kiem thu nhan dien dia danh
def test_collect_location_entity():

    entities = collect_entities(
        "Tại Hà Nội",
        [
            ("Tại", "E", "B-PP", "O"),
            ("Hà Nội", "Np", "B-NP", "B-LOC")
        ]
    )

    assert len(entities) == 1

    assert entities[0]["type"] == "LOC"

    assert entities[0]["text"] == "Hà Nội"


# 3. Kiem thu ten co trong van ban goc
def test_reject_missing_entity():

    entities = collect_entities(
        "Cho thuê phòng",
        [
            ("Nguyễn Văn A", "Np", "B-NP", "B-PER")
        ]
    )

    assert entities == []


# 4. Kiem thu ten chu nha
def test_owner_context():

    backend = make_backend([
        ("Chủ nhà", "N", "B-NP", "O"),
        ("Nguyễn Văn A", "Np", "B-NP", "B-PER")
    ])

    result = analyze_text(
        "Chủ nhà: Nguyễn Văn A",
        backend=backend
    )

    assert result["owner_name"] == "Nguyễn Văn A"

    assert result["person_candidates"] == [
        "Nguyễn Văn A"
    ]


# 5. Khong coi nguoi lien he la chu nha
def test_contact_is_not_owner():

    backend = make_backend([
        ("Liên hệ", "V", "B-VP", "O"),
        ("Nguyễn Văn A", "Np", "B-NP", "B-PER")
    ])

    result = analyze_text(
        "Liên hệ Nguyễn Văn A",
        backend=backend
    )

    assert result["owner_name"] is None

    assert result["person_candidates"] == [
        "Nguyễn Văn A"
    ]


# 6. Kiem thu dia chi ro rang
def test_address_context():

    backend = make_backend([
        ("Cầu Giấy", "Np", "B-NP", "B-LOC"),
        ("Hà Nội", "Np", "B-NP", "B-LOC")
    ])

    result = analyze_text(
        "Địa chỉ: Cầu Giấy, Hà Nội",
        backend=backend
    )

    assert result["address"] == (
        "Cầu Giấy, Hà Nội"
    )


# 7. Khong coi dia diem lan can la dia chi
def test_nearby_location_is_not_address():

    backend = make_backend([
        ("Cầu Giấy", "Np", "B-NP", "B-LOC")
    ])

    result = analyze_text(
        "Gần khu vực Cầu Giấy",
        backend=backend
    )

    assert result["address"] is None

    assert result["location_candidates"] == [
        "Cầu Giấy"
    ]


# 8. Kiem thu du lieu trong
def test_empty_text():

    result = analyze_text("")

    assert result["owner_name"] is None

    assert result["address"] is None

    assert result["token_count"] == 0


# 9. Kiem thu ket hop Regex va NLP
def test_regex_nlp_pipeline():

    backend = make_backend([])

    result = extract_with_nlp(
        "CCMN 35m2, giá 5tr5, 2PN",
        backend=backend
    )

    assert result["price_vnd"] == 5500000

    assert result["area_m2"] == 35.0

    assert result["bedrooms"] == 2

    assert result["property_type"] == (
        "chung cư mini"
    )

    assert result["owner_name"] is None

    assert result["token_count"] > 0


# 10. Kiem thu hop dong API
def test_pipeline_api_contract():

    backend = make_backend([])

    result = extract_listing_for_etl(
        source="chotot",
        title="CCMN 35m2",
        text="Giá 5tr5, 2PN",
        backend=backend
    )

    assert result == {
        "price_vnd": 5500000,
        "area_m2": 35.0,
        "property_type": "can_ho_mini",
        "bedrooms": 2
    }


# 11. Kiem tra Underthesea thuc te
def test_real_underthesea():

    result = analyze_text(
        "Hà Nội là thủ đô Việt Nam."
    )

    assert result["token_count"] > 0

    assert isinstance(
        result["location_candidates"],
        list
    )

    for location in result[
        "location_candidates"
    ]:

        assert location in (
            "Hà Nội là thủ đô Việt Nam."
        )
