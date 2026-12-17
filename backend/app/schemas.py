from pydantic import BaseModel, ConfigDict, Field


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
    # id/price_clp pueden ser None en lookup por barcode solo en OFF (sin precio).
    id: int | None = None
    barcode: str | None
    name: str
    brand: str | None
    category: str
    price_clp: int | None = None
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

    model_config = ConfigDict(from_attributes=True)


class SubstituteOut(BaseModel):
    product: ProductOut
    delta_total: float  # mejora de score total vs. el producto base
    delta_price: int  # diferencia de precio (negativo = más barato)
    label: str  # texto explicativo del porqué


class CategoryOut(BaseModel):
    slug: str
    name: str
    net_amount: float
    net_unit: str
    price_min: int
    price_max: int
    product_count: int


# --- POST /lists/optimize ----------------------------------------------------


class WeightsIn(BaseModel):
    eco: float = 0.40
    env: float = 0.35
    soc: float = 0.25


class ListItemIn(BaseModel):
    category: str
    quantity: int = Field(ge=1)


class OptimizeRequest(BaseModel):
    budget: int = Field(gt=0)
    items: list[ListItemIn]
    weights: WeightsIn | None = None


class BasketItemOut(BaseModel):
    category: str
    product: ProductOut
    quantity: int
    subtotal: int
    sustainability: float


class SavingsOut(BaseModel):
    baseline_cost: int
    optimized_cost: int
    amount: int
    pct: float


class ImpactOut(BaseModel):
    baseline_co2_kg: float
    optimized_co2_kg: float
    reduction_kg: float
    pct: float


class BasketOut(BaseModel):
    items: list[BasketItemOut]
    total_cost: int
    sustainability_avg: float
    # Ahorro e impacto propios de ESTA canasta (mismo baseline para ambas), para
    # mostrar en el front el trade-off entre ahorrar (cheapest) y ser más
    # sustentable (recommended).
    savings: SavingsOut
    impact: ImpactOut


class FrontierPointOut(BaseModel):
    cost: int
    sustainability_avg: float
    within_budget: bool


class OptimizeResponse(BaseModel):
    recommended: BasketOut
    cheapest: BasketOut
    frontier: list[FrontierPointOut]
