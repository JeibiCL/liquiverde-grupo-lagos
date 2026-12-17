"""Ahorro e impacto de CO2 (funciones PURAS). Ver PLAN.md §8."""

from __future__ import annotations

from dataclasses import dataclass
from statistics import median


@dataclass
class SavingsResult:
    baseline_cost: int  # Σ mediana(categoría) × cantidad
    optimized_cost: int  # Σ precio(elegido) × cantidad
    amount: int  # baseline − optimized (puede ser negativo)
    pct: float  # 100 × amount / baseline


@dataclass
class ImpactResult:
    baseline_co2_kg: float
    optimized_co2_kg: float
    reduction_kg: float  # puede ser negativo
    pct: float


def category_median(values: list[float]) -> float:
    """Mediana (maneja n par e impar vía statistics.median)."""
    return float(median(values))


def compute_savings(baseline_total: float, optimized_total: float) -> SavingsResult:
    amount = baseline_total - optimized_total
    pct = 100.0 * amount / baseline_total if baseline_total > 0 else 0.0
    return SavingsResult(
        baseline_cost=round(baseline_total),
        optimized_cost=round(optimized_total),
        amount=round(amount),
        pct=round(pct, 1),
    )


def factor_a(a: float) -> float:
    """A alto → menor huella. Rango 0.8–1.2 (aproximación, ver README)."""
    return 1.2 - 0.4 * (a / 100.0)


def product_co2(co2_per_kg: float, net_kg: float, quantity: int, a: float) -> float:
    """CO2 de un ítem: huella de la categoría × kg netos × cantidad × factor_A."""
    return co2_per_kg * net_kg * quantity * factor_a(a)


def compute_impact(baseline_co2: float, optimized_co2: float) -> ImpactResult:
    reduction = baseline_co2 - optimized_co2
    pct = 100.0 * reduction / baseline_co2 if baseline_co2 > 0 else 0.0
    return ImpactResult(
        baseline_co2_kg=round(baseline_co2, 2),
        optimized_co2_kg=round(optimized_co2, 2),
        reduction_kg=round(reduction, 2),
        pct=round(pct, 1),
    )
