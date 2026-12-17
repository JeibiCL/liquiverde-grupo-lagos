"""Sustitución de productos (función PURA). Ver PLAN.md §9.

Dado un producto objetivo, busca mejores alternativas DE LA MISMA CATEGORÍA:

  candidatos = { p' en la categoría, p' ≠ p }
  filtro     = Nutri-Score de p' no peor que el de p (si ambos lo tienen)
               Y total(p') > total(p)
  orden      = Δtotal = total(p') − total(p), descendente

La etiqueta explica el porqué comparando precio y sostenibilidad (ambiental+social,
sin el económico): un producto más barato puede tener mayor `total` aunque su
sostenibilidad pura sea menor, porque el económico pesa en el total.
"""

from __future__ import annotations

from dataclasses import dataclass

# a (mejor) ... e (peor)
NUTRI_ORDER = {"a": 0, "b": 1, "c": 2, "d": 3, "e": 4}


@dataclass(frozen=True)
class SubCandidate:
    ref: int  # identificador del producto (id en la DB)
    total: float  # score total T
    sustainability: float  # ambiental + social (sin económico)
    price: int
    nutriscore_grade: str | None


@dataclass(frozen=True)
class Substitute:
    ref: int
    delta_total: float  # total(p') − total(p)
    delta_price: int  # price(p') − price(p)  (negativo = más barato)
    label: str


def _nutri_not_worse(candidate: str | None, target: str | None) -> bool:
    """True si el Nutri-Score del candidato no es peor. Si falta en alguno, no filtra."""
    if candidate is None or target is None:
        return True
    c = NUTRI_ORDER.get(candidate.lower())
    t = NUTRI_ORDER.get(target.lower())
    if c is None or t is None:
        return True
    return c <= t


def _label(target: SubCandidate, cand: SubCandidate) -> str:
    cheaper_or_eq = cand.price <= target.price
    greener_or_eq = cand.sustainability >= target.sustainability
    strict = cand.price < target.price or cand.sustainability > target.sustainability
    if cheaper_or_eq and greener_or_eq and strict:
        return "Más barato y más sustentable"
    if cand.sustainability > target.sustainability:
        return "Más sustentable"
    return "Más barato"


def rank_substitutes(
    target: SubCandidate,
    candidates: list[SubCandidate],
    limit: int = 5,
) -> list[Substitute]:
    subs: list[Substitute] = []
    for c in candidates:
        if c.ref == target.ref:
            continue
        if not _nutri_not_worse(c.nutriscore_grade, target.nutriscore_grade):
            continue
        if c.total <= target.total:
            continue
        subs.append(
            Substitute(
                ref=c.ref,
                delta_total=c.total - target.total,
                delta_price=c.price - target.price,
                label=_label(target, c),
            )
        )
    subs.sort(key=lambda s: s.delta_total, reverse=True)
    return subs[:limit]
