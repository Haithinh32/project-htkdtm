from pydantic import BaseModel, Field


class EmbeddedDashboardOut(BaseModel):
    slug: str
    title: str
    embedded_id: str | None      # None: dashboard chưa được tạo (chưa chạy "Khởi tạo hệ thống")


class EmbeddedDashboardListOut(BaseModel):
    items: list[EmbeddedDashboardOut]
    total: int
    superset_domain: str         # địa chỉ Superset trình duyệt tải khung dashboard


class GuestTokenRequest(BaseModel):
    embedded_id: str = Field(min_length=1, max_length=64)


class GuestTokenOut(BaseModel):
    token: str
