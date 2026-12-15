from pydantic import BaseModel, Field

from admin.enums import AiSource, PropertyType


class ExtractIn(BaseModel):
    source: AiSource
    title: str = Field(default="", max_length=2000)
    text: str = Field(min_length=1, max_length=20000)


class ExtractOut(BaseModel):
    price_vnd: int | None = None
    area_m2: float | None = None
    property_type: PropertyType | None = None
    bedrooms: int | None = None


class ScoreIn(BaseModel):
    source: AiSource
    n_listings: int | None = Field(default=None, ge=0, le=100000)
    n_locations: int | None = Field(default=None, ge=0, le=100000)
    n_property_types: int | None = Field(default=None, ge=0, le=100)
    source_active_ads: int | None = Field(default=None, ge=0, le=100000)
    is_company_ad: bool | None = None
    texts: list[str] = Field(default_factory=list, max_length=5)


class ScoreOut(BaseModel):
    predicted_group: str | None = None
    owner_score: float | None = None
    reasons: list[str] = Field(default_factory=list)
    model_name: str
    model_version: str
