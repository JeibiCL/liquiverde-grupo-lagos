"""Capa de servicio: lee la DB y aplica el scoring puro sobre los productos.

Toda la I/O (DB) vive acá; `algorithms/scoring.py` se mantiene puro.
"""

from __future__ import annotations

from dataclasses import asdict

from sqlmodel import Session, select

from app.algorithms.scoring import ScoreResult, Weights, score_product, sustainability
from app.algorithms.substitution import SubCandidate, Substitute, rank_substitutes
from app.categories import get_category
from app.models import Product
from app.schemas import ProductOut, ScoreOut


def unit_price_stats(session: Session) -> dict[str, tuple[float, float]]:
    """Min/max del precio POR UNIDAD (price_clp / net_amount) por categoría.

    Se calcula sobre todo el catálogo (una vez por request) para alimentar el
    score económico min-max.
    """
    rows = session.exec(select(Product.category, Product.price_clp, Product.net_amount)).all()
    units: dict[str, list[float]] = {}
    for category, price_clp, net_amount in rows:
        if price_clp is None or not net_amount:
            continue
        units.setdefault(category, []).append(price_clp / net_amount)
    return {cat: (min(vals), max(vals)) for cat, vals in units.items() if vals}


def score_for(
    product: Product,
    stats: dict[str, tuple[float, float]],
    weights: Weights,
) -> ScoreResult:
    cat = get_category(product.category)
    co2 = cat.co2_per_kg if cat else 0.0
    u_min, u_max = stats.get(product.category, (None, None))
    return score_product(
        price_clp=product.price_clp,
        net_amount=product.net_amount,
        co2_per_kg=co2,
        ecoscore_score=product.ecoscore_score,
        ecoscore_grade=product.ecoscore_grade,
        nutriscore_grade=product.nutriscore_grade,
        labels=product.labels,
        origins=product.origins,
        packaging=product.packaging,
        u_min=u_min,
        u_max=u_max,
        weights=weights,
    )


def to_product_out(product: Product, score: ScoreResult) -> ProductOut:
    """Serializa un Product + su ScoreResult a ProductOut."""
    out = ProductOut.model_validate(product)
    out.score = ScoreOut(**asdict(score))
    return out


def substitutes_for(
    session: Session,
    product: Product,
    stats: dict[str, tuple[float, float]],
    weights: Weights,
    limit: int = 5,
) -> list[tuple[Product, ScoreResult, Substitute]]:
    """Sustitutos rankeados de la misma categoría. Devuelve (producto, score, sub)."""
    siblings = list(
        session.exec(select(Product).where(Product.category == product.category)).all()
    )
    by_id: dict[int, tuple[Product, ScoreResult]] = {}
    candidates: list[SubCandidate] = []
    target: SubCandidate | None = None
    for p in siblings:
        sr = score_for(p, stats, weights)
        by_id[p.id] = (p, sr)
        sc = SubCandidate(
            ref=p.id,
            total=sr.total,
            sustainability=sustainability(sr.environmental, sr.social, weights),
            price=p.price_clp,
            nutriscore_grade=p.nutriscore_grade,
        )
        candidates.append(sc)
        if p.id == product.id:
            target = sc

    if target is None:
        return []

    ranked = rank_substitutes(target, candidates, limit)
    out: list[tuple[Product, ScoreResult, Substitute]] = []
    for sub in ranked:
        p, sr = by_id[sub.ref]
        out.append((p, sr, sub))
    return out
