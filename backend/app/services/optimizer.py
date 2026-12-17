"""Orquesta la optimización de una lista: scoring + mochila + ahorro + impacto.

Devuelve dataclasses de dominio; la capa API las mapea a schemas Pydantic.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlmodel import Session, select

from app.algorithms.knapsack import (
    Alt,
    FrontierPoint,
    cheapest_point,
    recommended_point,
    solve_pareto,
    subsample_frontier,
)
from app.algorithms.savings import (
    ImpactResult,
    SavingsResult,
    category_median,
    compute_impact,
    compute_savings,
    product_co2,
)
from app.algorithms.scoring import ScoreResult, Weights, sustainability
from app.categories import Category, get_category
from app.models import Product
from app.services.catalog import score_for, unit_price_stats


class OptimizeError(Exception):
    """Error de negocio -> la API lo traduce a 422."""

    def __init__(self, message: str, min_cost_required: int | None = None):
        super().__init__(message)
        self.message = message
        self.min_cost_required = min_cost_required


@dataclass
class BasketLine:
    category: str
    product: Product
    score: ScoreResult
    quantity: int
    subtotal: int
    sustainability: float


@dataclass
class Basket:
    items: list[BasketLine]
    total_cost: int
    sustainability_avg: float


@dataclass
class FrontierPointData:
    cost: int
    sustainability_avg: float
    within_budget: bool


@dataclass
class OptimizeOutcome:
    recommended: Basket
    cheapest: Basket
    frontier: list[FrontierPointData]
    savings: SavingsResult
    impact: ImpactResult


def optimize_list(
    session: Session,
    *,
    budget: int,
    items: list[tuple[str, int]],  # (category_slug, quantity)
    weights: Weights,
    step: int,
    explore_factor: float,
) -> OptimizeOutcome:
    if not items:
        raise OptimizeError("La lista no tiene ítems.")

    # 1) Cargar productos por ítem y validar categorías.
    cats: list[Category] = []
    quantities: list[int] = []
    products_by_group: list[list[Product]] = []
    for slug, qty in items:
        cat = get_category(slug)
        if cat is None:
            raise OptimizeError(f"Categoría desconocida: {slug}")
        prods = list(session.exec(select(Product).where(Product.category == slug)).all())
        if not prods:
            raise OptimizeError(f"La categoría '{slug}' no tiene productos.")
        cats.append(cat)
        quantities.append(qty)
        products_by_group.append(prods)

    # 2) Scores y alternativas para la mochila.
    stats = unit_price_stats(session)
    scores_by_group: list[list[ScoreResult]] = []
    sust_by_group: list[list[float]] = []
    groups: list[list[Alt]] = []
    for gi, prods in enumerate(products_by_group):
        qty = quantities[gi]
        scores, susts, alts = [], [], []
        for p in prods:
            sr = score_for(p, stats, weights)
            s = sustainability(sr.environmental, sr.social, weights)
            scores.append(sr)
            susts.append(s)
            alts.append(Alt(cost=p.price_clp * qty, value=qty * s))
        scores_by_group.append(scores)
        sust_by_group.append(susts)
        groups.append(alts)

    # 3) Frente de Pareto.
    result = solve_pareto(groups, budget=budget, step=step, explore_factor=explore_factor)
    rec_point = recommended_point(result, budget)
    if rec_point is None or not result.feasible:
        raise OptimizeError(
            "Presupuesto insuficiente incluso para la canasta más barata.",
            min_cost_required=result.min_cost_required,
        )
    cheap_point = cheapest_point(result)
    assert cheap_point is not None  # feasible -> hay al menos un punto

    total_qty = sum(quantities)

    def build_basket(point: FrontierPoint) -> Basket:
        lines: list[BasketLine] = []
        for gi, choice in enumerate(point.choices):
            prod = products_by_group[gi][choice]
            qty = quantities[gi]
            lines.append(
                BasketLine(
                    category=cats[gi].slug,
                    product=prod,
                    score=scores_by_group[gi][choice],
                    quantity=qty,
                    subtotal=prod.price_clp * qty,
                    sustainability=round(sust_by_group[gi][choice], 1),
                )
            )
        return Basket(
            items=lines,
            total_cost=point.cost,
            sustainability_avg=round(point.value / total_qty, 1) if total_qty else 0.0,
        )

    recommended = build_basket(rec_point)
    cheapest = build_basket(cheap_point)

    # 4) Ahorro: baseline = mediana de precio por categoría × cantidad.
    baseline_total = sum(
        category_median([p.price_clp for p in products_by_group[gi]]) * quantities[gi]
        for gi in range(len(cats))
    )
    savings = compute_savings(baseline_total, rec_point.cost)

    # 5) Impacto CO2: baseline con A mediana de la categoría, optimizado con A elegido.
    baseline_co2 = 0.0
    optimized_co2 = 0.0
    for gi, cat in enumerate(cats):
        qty = quantities[gi]
        a_values = [sr.environmental for sr in scores_by_group[gi] if sr.environmental is not None]
        a_median = category_median(a_values) if a_values else 0.0
        baseline_co2 += product_co2(cat.co2_per_kg, cat.net_kg, qty, a_median)
        a_chosen = scores_by_group[gi][rec_point.choices[gi]].environmental or 0.0
        optimized_co2 += product_co2(cat.co2_per_kg, cat.net_kg, qty, a_chosen)
    impact = compute_impact(baseline_co2, optimized_co2)

    # 6) Frente submuestreado para el gráfico.
    frontier = [
        FrontierPointData(
            cost=pt.cost,
            sustainability_avg=round(pt.value / total_qty, 1) if total_qty else 0.0,
            within_budget=pt.within_budget,
        )
        for pt in subsample_frontier(result.frontier)
    ]

    return OptimizeOutcome(
        recommended=recommended,
        cheapest=cheapest,
        frontier=frontier,
        savings=savings,
        impact=impact,
    )
