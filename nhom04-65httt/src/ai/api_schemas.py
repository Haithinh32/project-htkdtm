
"""Commit 21 - Request and response schemas for AI Service."""

from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator
)


# ============================================================
# 1. API DATA TYPES
# ============================================================

PropertyType = Literal[
    "nha_nguyen_can",
    "chung_cu",
    "can_ho_mini",
    "phong_tro"
]

PosterGroup = Literal[
    "chinh_chu",
    "moi_gioi",
    "pass_phong",
    "van_hanh_mini"
]

SourceName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=64
    )
]

ListingTitle = Annotated[
    str,
    StringConstraints(max_length=2000)
]

NonNegativeCount = Annotated[
    int,
    Field(ge=0, le=2147483647)
]


class StrictSchema(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        strict=True
    )


# ============================================================
# 2. EXTRACT REQUEST
# ============================================================

class ExtractRequest(StrictSchema):

    source: SourceName

    title: ListingTitle = ""

    text: str = Field(
        default="",
        max_length=20000
    )


# ============================================================
# 3. EXTRACT RESPONSE
# ============================================================

class ExtractResponse(StrictSchema):

    price_vnd: int | None = Field(
        default=None,
        gt=0,
        le=9223372036854775807
    )

    area_m2: float | None = Field(
        default=None,
        ge=0.01,
        le=999999.99,
        allow_inf_nan=False
    )

    property_type: PropertyType | None = None

    bedrooms: int | None = Field(
        default=None,
        ge=0,
        le=32767
    )


# ============================================================
# 4. OWNER SCORE FEATURES
# ============================================================

class ScoreFeatures(StrictSchema):

    n_listings: NonNegativeCount | None = None

    n_locations: NonNegativeCount | None = None

    n_property_types: NonNegativeCount | None = None

    source_active_ads: NonNegativeCount | None = None

    is_company_ad: bool | None = None


# ============================================================
# 5. SCORE REQUEST
# ============================================================

class ScoreRequest(StrictSchema):

    poster_key: int = Field(
        gt=0,
        le=2147483647
    )

    source: SourceName

    features: ScoreFeatures = Field(
        default_factory=ScoreFeatures
    )

    description: str | None = Field(default=None, max_length=700)

    texts: list[ListingTitle] = Field(
        default_factory=list,
        max_length=5
    )


# ============================================================
# 6. SCORE RESPONSE
# ============================================================

class ScoreResponse(StrictSchema):

    predicted_group: PosterGroup | None = None

    owner_score: float | None = Field(
        default=None,
        ge=0,
        le=100,
        allow_inf_nan=False
    )

    reasons: list[str] = Field(
        default_factory=list
    )

    model_name: str = Field(min_length=1)

    model_version: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_group_score(self):

        # A classified result must have a score.
        # An abstained result must not have a score.

        if (
            (self.predicted_group is None)
            != (self.owner_score is None)
        ):
            raise ValueError(
                "Group and score must both be present or null"
            )

        return self


# ============================================================
# 7. HEALTH RESPONSE
# ============================================================

class HealthResponse(StrictSchema):

    status: Literal["ok"] = "ok"

    service: str = "htkdtm-ai"

    api_version: str = "0.1.0"

    extraction_mode: str = "M3_verified_local"

    score_mode: Literal[
        "baseline",
        "logistic_regression"
    ]

    model_name: str

    model_version: str

    trained_model_loaded: bool

    gemini_enabled: bool = False


# ============================================================
# 8. TANG 3 GEMINI THEO LO (POST /extract/llm)
# ============================================================

ExtractField = Literal[
    "price_vnd",
    "area_m2",
    "property_type",
    "bedrooms"
]


class LlmExtractItem(StrictSchema):

    id: Annotated[
        str,
        StringConstraints(min_length=1, max_length=64)
    ]

    title: ListingTitle = ""

    text: str = Field(
        default="",
        max_length=20000
    )

    # Truong kho dang thieu; de trong = moi truong con thieu
    fields: list[ExtractField] | None = None


class LlmExtractRequest(StrictSchema):

    items: list[LlmExtractItem] = Field(
        min_length=1,
        max_length=25
    )


class LlmExtractResult(StrictSchema):

    id: str

    status: Literal[
        "local",
        "no_evidence",
        "no_answer",
        "completed",
        "rejected_or_null"
    ]

    # Chi cac truong da qua kiem chung bang chung
    added: ExtractResponse = Field(
        default_factory=ExtractResponse
    )

    # Gia tri tang 1-2 (+ M3) tu tim duoc cho truong duoc hoi
    local: ExtractResponse = Field(
        default_factory=ExtractResponse
    )


class LlmExtractResponse(StrictSchema):

    results: list[LlmExtractResult]

    sent_to_gemini: int

    gemini_calls: int

    added_fields: int

    model: str | None = None
