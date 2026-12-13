
import json

from extractor import extract_information

from nlp_extractor import analyze_text

from api_contract import normalize_api_response


# 1. Ket hop Regex va Underthesea
def extract_with_nlp(
    text,
    backend=None
):

    text = text or ""

    # Tang 1 - Regex
    regex_result = extract_information(
        text
    )

    # Tang 2 - Underthesea
    nlp_result = analyze_text(
        text,
        backend=backend
    )

    return {
        **regex_result,
        **nlp_result
    }


# 2. Pipeline xu ly tieu de va noi dung
def extract_listing(
    source,
    title="",
    text="",
    backend=None
):

    combined_text = "\n".join(

        part.strip()

        for part in (title, text)

        if part and part.strip()
    )

    result = extract_with_nlp(
        combined_text,
        backend=backend
    )

    return result


# 3. Chuan hoa ket qua cho ETL
def extract_listing_for_etl(
    source,
    title="",
    text="",
    backend=None
):

    result = extract_listing(
        source=source,
        title=title,
        text=text,
        backend=backend
    )

    return normalize_api_response(
        result
    )


# 4. Chay thu pipeline
if __name__ == "__main__":

    # Du lieu gia lap dung de kiem thu
    sample = {
        "source": "phongtro123",

        "title": (
            "Chính chủ cho thuê CCMN "
            "35m2, giá 5tr5, 2PN"
        ),

        "text": (
            "Địa chỉ: Cầu Giấy, Hà Nội. "
            "Không qua trung gian."
        )
    }

    result = extract_listing(
        **sample
    )

    # Chi hien thi cac truong API
    # va thong ke NLP
    output = {
        "api_result":
            normalize_api_response(result),

        "owner_name_detected":
            result["owner_name"] is not None,

        "address_detected":
            result["address"] is not None,

        "person_count":
            len(result["person_candidates"]),

        "location_count":
            len(result["location_candidates"]),

        "token_count":
            result["token_count"]
    }

    print(
        json.dumps(
            output,
            ensure_ascii=False,
            indent=4
        )
    )
