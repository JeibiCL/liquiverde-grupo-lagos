"""Score de sostenibilidad (función PURA: sin DB, sin FastAPI).

Tres dimensiones en escala 0-100 (ver PLAN.md §6):
  - Económico (E): precio por unidad comparado dentro de la categoría (min-max).
  - Ambiental (A): Eco-Score real si existe; si no, fallback estimado por CO2.
  - Social (S): etiquetas (L) + Nutri-Score (N).

Una dimensión puede quedar en None: E si el producto no tiene precio, o S si no
hay Nutri-Score ni etiquetas (L == 0). El total re-normaliza los pesos sobre las
dimensiones presentes: una dimensión faltante NO cuenta como 0.
"""

from __future__ import annotations

from dataclasses import dataclass

CO2_REF = 10.0  # kg CO2e/kg de referencia para el fallback ambiental
ENV_GRADE = {"a": 90.0, "b": 70.0, "c": 50.0, "d": 30.0, "e": 10.0}
NUTRI_GRADE = {"a": 100.0, "b": 75.0, "c": 50.0, "d": 25.0, "e": 0.0}
PACKAGING_PENALTY = 10.0

DEFAULT_W_ECO = 0.40
DEFAULT_W_ENV = 0.35
DEFAULT_W_SOC = 0.25


@dataclass(frozen=True)
class Weights:
    """Pesos ya normalizados (suman 1)."""

    eco: float
    env: float
    soc: float


def make_weights(
    eco: float = DEFAULT_W_ECO,
    env: float = DEFAULT_W_ENV,
    soc: float = DEFAULT_W_SOC,
) -> Weights:
    """Valida y normaliza. Lanza ValueError si hay negativos o si todos son 0."""
    vals = (eco, env, soc)
    if any(v < 0 for v in vals):
        raise ValueError("Los pesos no pueden ser negativos.")
    total = sum(vals)
    if total <= 0:
        raise ValueError("Al menos un peso debe ser mayor que 0.")
    return Weights(eco / total, env / total, soc / total)


DEFAULT_WEIGHTS = make_weights()


@dataclass
class ScoreResult:
    economic: float | None
    environmental: float | None
    environmental_estimated: bool
    social: float | None
    total: float
    confidence: float  # 0-1: fracción de dimensiones con dato real


def _clamp(x: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, x))


def economic_score(
    price_clp: int | None,
    net_amount: float,
    u_min: float | None,
    u_max: float | None,
) -> float | None:
    """Min-max del precio por unidad dentro de la categoría.

    El más barato por unidad = 100, el más caro = 0. Con 1 solo producto (o
    rango nulo) = 50. Sin precio -> None.
    """
    if price_clp is None or net_amount <= 0:
        return None
    if u_min is None or u_max is None or u_max == u_min:
        return 50.0
    u = price_clp / net_amount
    return _clamp(100.0 * (u_max - u) / (u_max - u_min))


def environmental_score(
    ecoscore_score: float | None,
    ecoscore_grade: str | None,
    co2_per_kg: float,
    packaging: list[str] | None,
) -> tuple[float, bool]:
    """Devuelve (A, estimado). En cascada: score real -> grade real -> fallback CO2."""
    if ecoscore_score is not None:
        return _clamp(ecoscore_score), False
    grade = (ecoscore_grade or "").strip().lower()
    if grade in ENV_GRADE:
        return ENV_GRADE[grade], False
    # Fallback estimado por huella de la categoría, con penalización por plástico.
    a = 100.0 * (1.0 - min(co2_per_kg / CO2_REF, 1.0))
    penalty = PACKAGING_PENALTY if any("plastic" in p for p in (packaging or [])) else 0.0
    return _clamp(a - penalty), True


def labels_score(labels: list[str] | None, origins: list[str] | None) -> float:
    """L: suma por tipo de etiqueta, tope 100. Sin etiquetas = 0 (dato válido)."""
    labels = labels or []
    origins = origins or []

    def has(needles: tuple[str, ...]) -> bool:
        return any(any(n in tag for n in needles) for tag in labels)

    L = 0.0
    if has(("fair-trade", "fairtrade")):
        L += 40.0
    if has(("organic",)):
        L += 30.0
    if any("chile" in o for o in origins):
        L += 20.0
    if has(("rainforest-alliance", "utz", "msc", "sustainable-seafood")):
        L += 20.0
    return min(L, 100.0)


def nutri_value(nutriscore_grade: str | None) -> float | None:
    grade = (nutriscore_grade or "").strip().lower()
    return NUTRI_GRADE.get(grade)


def social_score(
    labels: list[str] | None,
    origins: list[str] | None,
    nutriscore_grade: str | None,
) -> float | None:
    """Score social, con manejo honesto del dato faltante:

      - hay Nutri-Score          -> S = 0.4·L + 0.6·N
      - no hay Nutri-Score, L>0  -> S = L
      - no hay Nutri-Score, L==0 -> S = None (no hay ningún dato social)

    El último caso (muy común en Chile: ni Nutri-Score ni etiquetas) deja la
    dimensión faltante para que el total re-normalice sobre económico y
    ambiental, en vez de castigar al producto con un 0 que no corresponde.
    """
    L = labels_score(labels, origins)
    N = nutri_value(nutriscore_grade)
    if N is not None:
        return 0.4 * L + 0.6 * N
    if L > 0:
        return L
    return None


def _weighted(parts: list[tuple[float, float]]) -> float:
    """Σ w·x / Σ w sobre las dimensiones presentes (re-normalización)."""
    wsum = sum(w for w, _ in parts)
    if wsum <= 0:
        return 0.0
    return sum(w * x for w, x in parts) / wsum


def sustainability(
    environmental: float | None,
    social: float | None,
    weights: Weights = DEFAULT_WEIGHTS,
) -> float:
    """Sostenibilidad para la mochila: combina SOLO ambiental y social.

    El precio NO entra (es el otro objetivo de la optimización; meterlo acá sería
    contarlo dos veces). Re-normaliza sobre las dimensiones presentes.
    """
    parts: list[tuple[float, float]] = []
    if environmental is not None:
        parts.append((weights.env, environmental))
    if social is not None:
        parts.append((weights.soc, social))
    return _weighted(parts)


def score_product(
    *,
    price_clp: int | None,
    net_amount: float,
    co2_per_kg: float,
    ecoscore_score: float | None,
    ecoscore_grade: str | None,
    nutriscore_grade: str | None,
    labels: list[str] | None,
    origins: list[str] | None,
    packaging: list[str] | None,
    u_min: float | None,
    u_max: float | None,
    weights: Weights = DEFAULT_WEIGHTS,
) -> ScoreResult:
    E = economic_score(price_clp, net_amount, u_min, u_max)
    A, estimated = environmental_score(ecoscore_score, ecoscore_grade, co2_per_kg, packaging)
    N = nutri_value(nutriscore_grade)
    S = social_score(labels, origins, nutriscore_grade)

    parts: list[tuple[float, float]] = []
    if E is not None:
        parts.append((weights.eco, E))
    if A is not None:
        parts.append((weights.env, A))
    if S is not None:
        parts.append((weights.soc, S))
    total = _weighted(parts)

    # Confianza: dimensiones con DATO REAL (E con precio, A sin fallback, S con Nutri).
    real = (E is not None) + (not estimated) + (N is not None)
    confidence = real / 3.0

    return ScoreResult(
        economic=E,
        environmental=A,
        environmental_estimated=estimated,
        social=S,
        total=total,
        confidence=confidence,
    )
