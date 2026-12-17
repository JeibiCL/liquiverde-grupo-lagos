from dataclasses import dataclass


@dataclass(frozen=True)
class Category:
    slug: str  # "leche-1l"
    name: str  # "Leche 1 L"
    off_tags: list[str]  # ["en:milks"] para la búsqueda en OFF
    price_min: int  # CLP
    price_max: int  # CLP
    net_amount: float  # 1.0
    net_unit: str  # "kg" | "l" | "unit"
    co2_per_kg: float  # fallback kg CO2e/kg (promedios tipo Agribalyse)
    # Peso neto en kg para el cálculo de CO2. Si es None se usa net_amount
    # (válido para kg/l ≈ 1). Para categorías en "unit" (ej. huevos) hay que dar
    # el peso aproximado del paquete.
    unit_weight_kg: float | None = None

    @property
    def net_kg(self) -> float:
        """Kg netos aproximados para la huella de CO2."""
        if self.net_unit in ("kg", "l"):
            return self.net_amount
        return self.unit_weight_kg if self.unit_weight_kg is not None else self.net_amount


# Categorías finas y por presentación: así todas las alternativas de un grupo
# son comparables y "1 unidad" significa lo mismo. Los rangos de precio son
# aproximados y hay que validarlos contra Lider/Jumbo/Unimarc.
CATEGORIES: list[Category] = [
    Category("leche-1l", "Leche 1 L", ["en:milks"], 990, 1490, 1.0, "l", 1.4),
    Category("arroz-1kg", "Arroz 1 kg", ["en:rices"], 1190, 2290, 1.0, "kg", 4.0),
    Category("fideos-400g", "Fideos 400 g", ["en:pastas"], 690, 1490, 0.4, "kg", 1.8),
    Category("aceite-1l", "Aceite 1 L", ["en:vegetable-oils"], 2190, 4490, 1.0, "l", 3.5),
    Category("azucar-1kg", "Azúcar 1 kg", ["en:sugars"], 1090, 1690, 1.0, "kg", 1.0),
    Category("lentejas-1kg", "Lentejas 1 kg", ["en:lentils"], 1990, 3490, 1.0, "kg", 0.9),
    Category("atun-lata", "Atún lata ~160 g", ["en:canned-tunas"], 1290, 2490, 0.16, "kg", 6.0),
    Category("cafe-170g", "Café instantáneo ~170 g", ["en:instant-coffees"], 3990, 7990, 0.17, "kg", 12.0),
    Category("yogurt-1l", "Yogurt 1 L", ["en:yogurts"], 1490, 2990, 1.0, "l", 2.0),
    Category("cereal-500g", "Cereal ~500 g", ["en:breakfast-cereals"], 2290, 4990, 0.5, "kg", 2.5),
    Category("galletas", "Galletas paquete", ["en:biscuits"], 590, 1790, 0.3, "kg", 2.0),
    Category("mantequilla-250g", "Mantequilla 250 g", ["en:butters"], 2290, 3990, 0.25, "kg", 9.0),
    Category(
        "huevos-12", "Huevos x12", ["en:chicken-eggs"], 2990, 4990, 12.0, "unit", 4.5,
        unit_weight_kg=0.72,  # 12 huevos × ~60 g
    ),
    Category("jugo-1l", "Jugo/néctar 1 L", ["en:fruit-juices"], 890, 2290, 1.0, "l", 1.0),
]

CATEGORIES_BY_SLUG: dict[str, Category] = {c.slug: c for c in CATEGORIES}


def get_category(slug: str) -> Category | None:
    return CATEGORIES_BY_SLUG.get(slug)
