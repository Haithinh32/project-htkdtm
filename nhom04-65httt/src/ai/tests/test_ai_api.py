
"""Tests for Commit 21 FastAPI AI Service."""

import pytest

from fastapi.testclient import TestClient

import main

from api_schemas import ScoreResponse

from model_registry import (
    ModelRegistry,
    load_registry
)


EXTRACT_FIELDS = {
    "price_vnd",
    "area_m2",
    "property_type",
    "bedrooms"
}

SCORE_FIELDS = {
    "predicted_group",
    "owner_score",
    "reasons",
    "model_name",
    "model_version"
}


# ============================================================
# 1. TEST FIXTURES
# ============================================================

@pytest.fixture
def client(monkeypatch):

    monkeypatch.delenv(
        "AI_OWNER_MODEL_DIR",
        raising=False
    )

    monkeypatch.delenv(
        "AI_OWNER_MODEL_CONFIG",
        raising=False
    )

    # Container api co GEMINI_API_KEY that: test khong duoc phu thuoc moi truong
    monkeypatch.delenv(
        "GEMINI_API_KEY",
        raising=False
    )

    application = main.create_app()

    with TestClient(application) as test_client:

        yield test_client


def score_payload():

    return {

        "poster_key": 12,

        "source": "chotot",

        "features": {

            "n_listings": 1,

            "n_locations": 1,

            "n_property_types": 1,

            "source_active_ads": None,

            "is_company_ad": False
        },

        "texts": [
            "Chính chủ cho thuê phòng"
        ]
    }


# ============================================================
# 2. HEALTH AND DOCUMENTATION
# ============================================================

def test_health(client):

    response = client.get("/health")

    assert response.status_code == 200

    result = response.json()

    assert result["status"] == "ok"

    assert result["score_mode"] == "baseline"

    assert result["trained_model_loaded"] is False

    assert result["gemini_enabled"] is False


def test_openapi(client):

    response = client.get("/openapi.json")

    assert response.status_code == 200

    paths = response.json()["paths"]

    assert "/health" in paths

    assert "/extract" in paths

    assert "/score" in paths


def test_swagger_docs(client):

    assert client.get("/docs").status_code == 200


# ============================================================
# 3. ACTUAL EXTRACTION PIPELINE
# ============================================================

def test_extract_listing(client):

    response = client.post(

        "/extract",

        json={

            "source": "phongtro123",

            "title": "Cho thuê phòng trọ",

            "text": (
                "Diện tích 25m2, "
                "giá 3tr5/tháng, 1 phòng ngủ."
            )
        }
    )

    assert response.status_code == 200

    result = response.json()

    assert set(result) == EXTRACT_FIELDS

    assert result["price_vnd"] == 3500000

    assert result["area_m2"] == 25.0

    assert result["property_type"] == "phong_tro"

    assert result["bedrooms"] == 1


def test_extract_empty(client):

    response = client.post(

        "/extract",

        json={
            "source": "chotot"
        }
    )

    assert response.status_code == 200

    assert response.json() == {

        "price_vnd": None,

        "area_m2": None,

        "property_type": None,

        "bedrooms": None
    }


# ============================================================
# 4. EXTRACTION PRIVACY AND OUTPUT LIMITS
# ============================================================

def test_extract_privacy(client, monkeypatch):

    received = []

    def fake_stages(text):

        received.append(text)

        return {

            "M3_verified_local": {

                "price_vnd": 3500000,

                "area_m2": 25.0,

                "property_type": "phong_tro",

                "bedrooms": 1,

                "phone": "0900000000",

                "owner_name": "Synthetic Test",

                "address": "Synthetic Address"
            }
        }

    monkeypatch.setattr(
        main,
        "predict_stages",
        fake_stages
    )

    response = client.post(

        "/extract",

        json={

            "source": "chotot",

            "title": "Cho thuê phòng",

            "text": "LH 0900000000"
        }
    )

    assert response.status_code == 200

    assert "0900000000" not in received[0]

    assert "[SĐT]" in received[0]

    assert set(response.json()) == EXTRACT_FIELDS

    assert "Synthetic Test" not in response.text

    assert "Synthetic Address" not in response.text


def test_extract_dw_limits(client, monkeypatch):

    def fake_stages(text):

        return {

            "M3_verified_local": {

                "price_vnd": 9223372036854775808,

                "area_m2": 1000000.0,

                "property_type": "phong_tro",

                "bedrooms": 32768
            }
        }

    monkeypatch.setattr(
        main,
        "predict_stages",
        fake_stages
    )

    response = client.post(

        "/extract",

        json={

            "source": "chotot",

            "text": "Synthetic listing"
        }
    )

    assert response.status_code == 200

    assert response.json() == {

        "price_vnd": None,

        "area_m2": None,

        "property_type": "phong_tro",

        "bedrooms": None
    }


# ============================================================
# 5. BASELINE CLASSIFICATION
# ============================================================

@pytest.mark.parametrize(

    "title,expected_group,expected_score",

    [

        (
            "Chính chủ cho thuê phòng",
            "chinh_chu",
            90.0
        ),

        (
            "Chuyên môi giới nhận ký gửi nhà đất",
            "moi_gioi",
            10.0
        ),

        (
            "Pass lại phòng đang thuê",
            "pass_phong",
            20.0
        ),

        (
            "Vận hành hệ thống căn hộ dịch vụ",
            "van_hanh_mini",
            40.0
        )
    ]
)
def test_score_groups(
    client,
    title,
    expected_group,
    expected_score
):

    payload = score_payload()

    payload["texts"] = [title]

    response = client.post(
        "/score",
        json=payload
    )

    assert response.status_code == 200

    result = response.json()

    assert set(result) == SCORE_FIELDS

    assert result["predicted_group"] == expected_group

    assert result["owner_score"] == expected_score

    assert result["model_name"] == "owner_score_baseline"

    assert result["reasons"]


# ============================================================
# 6. ABSTENTION
# ============================================================

@pytest.mark.parametrize(

    "texts",

    [

        [],

        ["Cho thuê phòng đẹp 25m2"],

        ["Miễn trung gian"],

        [
            "Chính chủ cho thuê phòng",
            "Chuyên môi giới nhận ký gửi nhà đất"
        ]
    ]
)
def test_score_abstention(client, texts):

    payload = score_payload()

    payload["texts"] = texts

    response = client.post(
        "/score",
        json=payload
    )

    assert response.status_code == 200

    result = response.json()

    assert result["predicted_group"] is None

    assert result["owner_score"] is None

    assert result["reasons"]


def test_nullable_features(client):

    payload = score_payload()

    payload["features"] = {

        "n_listings": None,

        "n_locations": None,

        "n_property_types": None,

        "source_active_ads": None,

        "is_company_ad": None
    }

    response = client.post(
        "/score",
        json=payload
    )

    assert response.status_code == 200


# ============================================================
# 7. INVALID SCORE REQUESTS
# ============================================================

@pytest.mark.parametrize(

    "case",

    [

        "negative_poster_key",

        "string_poster_key",

        "negative_feature",

        "string_feature",

        "invalid_company_flag",

        "too_many_texts",

        "unknown_field",

        "empty_source"
    ]
)
def test_invalid_score_request(client, case):

    payload = score_payload()

    if case == "negative_poster_key":

        payload["poster_key"] = -1

    elif case == "string_poster_key":

        payload["poster_key"] = "12"

    elif case == "negative_feature":

        payload["features"]["n_listings"] = -1

    elif case == "string_feature":

        payload["features"]["n_listings"] = "3"

    elif case == "invalid_company_flag":

        payload["features"]["is_company_ad"] = "true"

    elif case == "too_many_texts":

        payload["texts"] = ["Listing"] * 6

    elif case == "unknown_field":

        payload["unknown"] = True

    else:

        payload["source"] = " "

    response = client.post(
        "/score",
        json=payload
    )

    assert response.status_code == 422

    assert response.json() == {

        "detail": "Invalid request data"
    }


# ============================================================
# 8. INVALID EXTRACT REQUESTS
# ============================================================

@pytest.mark.parametrize(

    "payload",

    [

        {"title": "Missing source"},

        {"source": "chotot", "title": 123},

        {"source": "chotot", "text": "a" * 20001}
    ]
)
def test_invalid_extract_request(
    client,
    payload
):

    response = client.post(
        "/extract",
        json=payload
    )

    assert response.status_code == 422


def test_validation_error_privacy(client):

    response = client.post(

        "/score",

        json={

            "poster_key": "private-test-input",

            "source": "chotot"
        }
    )

    assert response.status_code == 422

    assert "private-test-input" not in response.text


# ============================================================
# 9. SERVICE FAILURE HANDLING
# ============================================================

def test_extract_failure(client, monkeypatch):

    def fail(text):

        raise RuntimeError("internal-test-secret")

    monkeypatch.setattr(
        main,
        "predict_stages",
        fail
    )

    response = client.post(

        "/extract",

        json={

            "source": "chotot",

            "text": "Synthetic listing"
        }
    )

    assert response.status_code == 503

    assert "internal-test-secret" not in response.text


def test_score_failure(client, monkeypatch):

    def fail(*args, **kwargs):

        raise RuntimeError("internal-test-secret")

    monkeypatch.setattr(
        ModelRegistry,
        "predict",
        fail
    )

    response = client.post(

        "/score",

        json=score_payload()
    )

    assert response.status_code == 503

    assert "internal-test-secret" not in response.text


# ============================================================
# 10. SCORE RESPONSE CONSISTENCY
# ============================================================

@pytest.mark.parametrize(

    "group,score",

    [

        (None, 90.0),

        ("chinh_chu", None),

        ("chinh_chu", 101.0)
    ]
)
def test_invalid_score_response(group, score):

    with pytest.raises(ValueError):

        ScoreResponse(

            predicted_group=group,

            owner_score=score,

            model_name="test",

            model_version="test"
        )


# ============================================================
# 11. MODEL REGISTRY
# ============================================================

def test_default_registry():

    registry = load_registry("", "")

    assert registry.mode == "baseline"

    assert registry.trained_model_loaded is False


@pytest.mark.parametrize(

    "directory,configuration",

    [

        ("model-dir", ""),

        ("", "LR1"),

        ("model-dir", "unknown")
    ]
)
def test_invalid_registry_config(
    directory,
    configuration
):

    with pytest.raises(ValueError):

        load_registry(
            directory,
            configuration
        )


def test_missing_model_directory(tmp_path):

    directory = tmp_path / "not-found"

    with pytest.raises(ValueError):

        load_registry(directory, "LR1")


def test_invalid_model_startup(tmp_path):

    application = main.create_app(

        model_dir=tmp_path / "not-found",

        configuration="LR1"
    )

    with pytest.raises(ValueError):

        with TestClient(application):

            pass


# ============================================================
# 12. TRAINED MODEL INTEGRATION FIXTURE
# ============================================================

def test_trained_model_integration(
    tmp_path
):

    from owner_dataset import write_json

    from owner_features import (
        FEATURE_VERSION,
        WEAK_TRAIN_FEATURE_NAMES
    )

    from train_owner_model import (
        make_demo_data,
        train_real
    )

    rows, weak_rows = make_demo_data()

    # Synthetic temporary fixtures.
    # These files must never be deployed.

    manifest = {

        "schema_version": 1,

        "batch_id": "synthetic-api-test",

        "rows": [

            {
                key: value

                for key, value in row.items()

                if key not in (
                    "label",
                    "label_source"
                )
            }

            for row in rows
        ]
    }

    gold = {

        "schema_version": 1,

        "batch_id": manifest["batch_id"],

        "rows": [

            {
                **row,
                "label_source": "manual"
            }

            for row in rows
        ]
    }

    weak = {

        "schema_version": 1,

        "feature_version": FEATURE_VERSION,

        "dataset_type": "weak_candidates",

        "feature_names": list(
            WEAK_TRAIN_FEATURE_NAMES
        ),

        "rows": weak_rows
    }

    manifest_path = tmp_path / "manifest.json"

    gold_path = tmp_path / "owner_gold.json"

    weak_path = tmp_path / "owner_weak.json"

    model_dir = tmp_path / "test-models"

    write_json(manifest_path, manifest)

    write_json(gold_path, gold)

    write_json(weak_path, weak)

    train_real(

        manifest_path,

        gold_path,

        model_dir,

        weak_path
    )

    application = main.create_app(

        model_dir=model_dir,

        configuration="LR2"
    )

    with TestClient(application) as ml_client:

        health = ml_client.get(
            "/health"
        ).json()

        assert health["score_mode"] == (
            "logistic_regression"
        )

        assert health["trained_model_loaded"] is True

        response = ml_client.post(

            "/score",

            json=score_payload()
        )

        assert response.status_code == 200

        result = response.json()

        assert set(result) == SCORE_FIELDS

        assert result["predicted_group"] in (

            "chinh_chu",

            "moi_gioi",

            "pass_phong",

            "van_hanh_mini"
        )

        assert 0 <= result["owner_score"] <= 100

        assert result["model_name"] == (
            "owner_score"
        )

        assert result["model_version"].startswith(
            "0.1-LR2-"
        )


def test_score_description(client):
    payload = score_payload()
    payload.update(texts=[], description="Chính chủ cho thuê")
    assert client.post("/score", json=payload).json()["predicted_group"] == "chinh_chu"
    payload["description"] = "x" * 701
    assert client.post("/score", json=payload).status_code == 422
