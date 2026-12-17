from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str


class ScoreOut(BaseModel):
    economic: float | None
    environmental: float | None
    environmental_estimated: bool
    social: float | None
    total: float
    confidence: float  # 0-1: fracción de dimensiones con dato real


class ProductOut(BaseModel):
    id: int
    barcode: str | None
    name: str
    brand: str | None
    category: str
    price_clp: int
    net_amount: float
    net_unit: str
    ecoscore_score: float | None
    ecoscore_grade: str | None
    nutriscore_grade: str | None
    labels: list[str]
    origins: list[str]
    packaging: list[str]
    image_url: str | None
    score: ScoreOut | None = None
    # Trazabilidad del dato:
    #   "off"    -> viene de Open Food Facts (etiquetas/scores reales de OFF)
    #   "manual" -> producto de ejemplo armado a mano; sus etiquetas y scores
    #               son ILUSTRATIVOS, no certificaciones reales de la marca.
    # El precio es sintético en ambos casos (ver README).
    source: str
    price_is_synthetic: bool = True

    class Config:
        from_attributes = True


class CategoryOut(BaseModel):
    slug: str
    name: str
    net_amount: float
    net_unit: str
    price_min: int
    price_max: int
    product_count: int
