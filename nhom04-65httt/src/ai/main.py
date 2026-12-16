
"""Commit 21 - FastAPI service for HTKDTM AI models."""

import logging
import re

from contextlib import asynccontextmanager

from fastapi import (
    FastAPI,
    HTTPException,
    Request
)

from fastapi.exceptions import RequestValidationError

from fastapi.responses import JSONResponse

from api_schemas import (
    ExtractRequest,
    ExtractResponse,
    ScoreRequest,
    ScoreResponse,
    HealthResponse,
    LlmExtractRequest,
    LlmExtractResponse,
    LlmExtractResult
)

from gemini_extractor import (
    GeminiQuotaExhausted,
    client_from_env,
    extract_llm_batch
)

from api_contract import normalize_api_response

from evaluate_extraction import predict_stages

from model_registry import load_registry

from owner_dataset import mask_text


# ============================================================
# 1. SERVICE CONFIGURATION
# ============================================================

SERVICE_NAME = "htkdtm-ai"

API_VERSION = "0.1.0"

log = logging.getLogger(__name__)


# Defense in depth.
# ETL already masks phone numbers.

PHONE_PATTERN = re.compile(
    r"(?:\+?84|0)(?:[\t .\-]?\d){8,10}"
)


# ============================================================
# 2. PRIVACY FILTER
# ============================================================

def mask_listing_phone(text):

    # Preserve line breaks for NLP and
    # evidence validation.

    return PHONE_PATTERN.sub(
        "[SĐT]",
        text or ""
    )


# ============================================================
# 3. EXTRACTION PIPELINE
# ============================================================

def extract_listing(request):

    title = mask_listing_phone(
        request.title
    )

    text = mask_listing_phone(
        request.text
    )

    combined = "\n".join(
        part.strip()
        for part in (title, text)
        if part.strip()
    )

    if not combined:

        return ExtractResponse()

    # Reuse the exact M3 configuration
    # evaluated in commit 15.
    #
    # Regex + Underthesea + local evidence.
    # No live Gemini calls.

    stages = predict_stages(combined)

    result = normalize_api_response(
        stages["M3_verified_local"]
    )

    # Prevent values outside the DW column ranges.

    if (
        result["price_vnd"] is not None
        and result["price_vnd"] > 9223372036854775807
    ):

        result["price_vnd"] = None

    if (
        result["area_m2"] is not None
        and not 0.01 <= result["area_m2"] <= 999999.99
    ):

        result["area_m2"] = None

    if (
        result["bedrooms"] is not None
        and result["bedrooms"] > 32767
    ):

        result["bedrooms"] = None

    # Only expose the four fields required by ETL.
    # Never return phone, owner name or address.

    return ExtractResponse(**result)


# ============================================================
# 4. OWNER SCORE PIPELINE
# ============================================================

def score_poster(request, registry):

    features = request.features.model_dump()

    texts = list(dict.fromkeys(mask_text(t) for t in request.texts if t.strip()))

    result = registry.predict(

        source=request.source,

        features=features,

        texts=texts,
        description=mask_text(request.description) or None
    )

    # Only expose the public API contract.
    # Internal feature vectors and probabilities
    # are not returned to ETL.

    return ScoreResponse(

        predicted_group=result["predicted_group"],

        owner_score=result["owner_score"],

        reasons=result["reasons"],

        model_name=result["model_name"],

        model_version=result["model_version"]
    )


# ============================================================
# 5. APPLICATION FACTORY
# ============================================================

def create_app(
    model_dir=None,
    configuration=None,
    gemini_client=None
):

    @asynccontextmanager
    async def lifespan(application):

        application.state.registry = load_registry(
            model_dir=model_dir,
            configuration=configuration
        )

        # Tang 3: chi bat khi co GEMINI_API_KEY
        application.state.gemini = (
            gemini_client
            if gemini_client is not None
            else client_from_env()
        )

        log.info(
            "AI Service started in %s mode",
            application.state.registry.mode
        )

        yield

    application = FastAPI(

        title="HTKDTM AI Service",

        version=API_VERSION,

        description=(
            "Local listing extraction and "
            "Owner Score classification for ETL"
        ),

        lifespan=lifespan
    )

    # ========================================================
    # 6. REQUEST VALIDATION ERROR
    # ========================================================

    @application.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request,
        error: RequestValidationError
    ):

        # Do not echo raw listing text or
        # invalid input values in error responses.

        return JSONResponse(

            status_code=422,

            content={
                "detail": "Invalid request data"
            }
        )

    # ========================================================
    # 7. HEALTH ENDPOINT
    # ========================================================

    @application.get(
        "/health",
        response_model=HealthResponse
    )
    def health(request: Request):

        registry = request.app.state.registry

        return HealthResponse(

            service=SERVICE_NAME,

            api_version=API_VERSION,

            score_mode=registry.mode,

            model_name=registry.model_name,

            model_version=registry.model_version,

            trained_model_loaded=(
                registry.trained_model_loaded
            ),

            gemini_enabled=(
                request.app.state.gemini is not None
            )
        )

    # ========================================================
    # 8. EXTRACT ENDPOINT
    # ========================================================

    @application.post(
        "/extract",
        response_model=ExtractResponse
    )
    def extract(payload: ExtractRequest):

        try:

            return extract_listing(payload)

        except Exception as error:

            # Log the exception type only.
            # Do not log request text.

            log.error(
                "Extraction failed: %s",
                type(error).__name__
            )

            raise HTTPException(

                status_code=503,

                detail="Extraction service unavailable"

            ) from None

    # ========================================================
    # 8B. TANG 3 GEMINI THEO LO
    # ========================================================

    @application.post(
        "/extract/llm",
        response_model=LlmExtractResponse
    )
    def extract_llm(
        payload: LlmExtractRequest,
        request: Request
    ):

        client = request.app.state.gemini

        if client is None:

            raise HTTPException(
                status_code=503,
                detail="Gemini disabled (GEMINI_API_KEY empty)"
            )

        items = [

            {
                "id": item.id,

                "text": "\n".join(
                    part.strip()
                    for part in (
                        mask_listing_phone(item.title),
                        mask_listing_phone(item.text)
                    )
                    if part.strip()
                ),

                "fields": item.fields
            }

            for item in payload.items
        ]

        try:

            results, meta = extract_llm_batch(items, client)

        except GeminiQuotaExhausted:

            raise HTTPException(
                status_code=429,
                detail="Gemini daily quota exhausted"
            ) from None

        except Exception as error:

            log.error(
                "LLM extraction failed: %s",
                type(error).__name__
            )

            raise HTTPException(
                status_code=503,
                detail="LLM extraction unavailable"
            ) from None

        return LlmExtractResponse(

            results=[
                LlmExtractResult(
                    id=key,
                    status=value["status"],
                    added=value["added"],
                    local=value.get("local") or {}
                )
                for key, value in results.items()
            ],

            sent_to_gemini=meta["sent_to_gemini"],

            gemini_calls=meta["gemini_calls"],

            added_fields=meta["added_fields"],

            model=meta["model"]
        )

    # ========================================================
    # 9. SCORE ENDPOINT
    # ========================================================

    @application.post(
        "/score",
        response_model=ScoreResponse
    )
    def score(
        payload: ScoreRequest,
        request: Request
    ):

        try:

            return score_poster(

                payload,

                request.app.state.registry
            )

        except Exception as error:

            log.error(
                "Owner Score failed: %s",
                type(error).__name__
            )

            raise HTTPException(

                status_code=503,

                detail="Owner Score service unavailable"

            ) from None

    return application


# ============================================================
# 10. UVICORN ENTRY POINT
# ============================================================

app = create_app()
