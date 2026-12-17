from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str


class CategoryOut(BaseModel):
    slug: str
    name: str
    net_amount: float
    net_unit: str
    price_min: int
    price_max: int
    product_count: int
