from sqlalchemy import Column
from sqlalchemy.types import JSON
from sqlmodel import Field, SQLModel


class Product(SQLModel, table=True):
    """Única tabla del dominio. Los scores se calculan al vuelo (no se persisten)."""

    id: int | None = Field(default=None, primary_key=True)
    barcode: str | None = Field(default=None, index=True, unique=True)
    name: str
    brand: str | None = None
    category: str = Field(index=True)  # slug de categories.py
    price_clp: int  # múltiplo de 10
    net_amount: float  # de la categoría o parseado de OFF
    net_unit: str  # "kg" | "l" | "unit"
    ecoscore_score: float | None = None  # 0-100 (OFF)
    ecoscore_grade: str | None = None  # a-e
    nutriscore_grade: str | None = None  # a-e
    labels: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    origins: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    packaging: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    image_url: str | None = None
    source: str = "off"  # "off" | "manual"
