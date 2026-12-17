"""Mochila de Pareto (MCKP bi-objetivo). Función PURA: sin DB, sin FastAPI.

Problema (ver PLAN.md §7): la lista tiene G ítems (grupos). Por cada grupo hay que
elegir EXACTAMENTE un producto. Cada alternativa tiene:

  - cost  = precio × cantidad        (CLP, múltiplo de `step`)
  - value = cantidad × sust(p)       (sostenibilidad; el precio NO entra acá)

Objetivos: minimizar Σ cost y maximizar Σ value.

Se resuelve con una DP sobre el presupuesto discretizado en pasos de `step`:

  dp[g][b] = máxima sostenibilidad usando exactamente un producto de cada uno de
             los primeros g grupos, gastando COMO MÁXIMO b·step.

`dp[G][b]` es no decreciente en b. El punto (b, dp[G][b]) es Pareto-óptimo sii
dp[G][b] > dp[G][b-1]: si el valor sube, ninguna canasta más barata lo alcanza
(no está dominada); si no sube, gastar más no mejora (dominado). Como la DP es
exacta, el frente es exacto (método ε-restricción sobre todos los ε a la vez).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

NEG = -np.inf


@dataclass(frozen=True)
class Alt:
    """Una alternativa (producto elegible) dentro de un grupo."""

    cost: int  # precio × cantidad, en CLP (múltiplo de `step`)
    value: float  # cantidad × sustentabilidad del producto


@dataclass(frozen=True)
class FrontierPoint:
    cost: int  # costo REAL de la canasta (CLP)
    value: float  # Σ value de la canasta
    choices: tuple[int, ...]  # índice de alternativa elegida por grupo
    within_budget: bool


@dataclass
class KnapsackResult:
    frontier: list[FrontierPoint]  # orden por costo ascendente (y valor ascendente)
    min_cost_required: int  # Σ_g min_p cost  (canasta más barata posible)
    feasible: bool  # existe canasta con costo ≤ budget


def _backtrack(
    choice: np.ndarray,
    cost_steps: list[list[int]],
    b: int,
    groups_n: int,
) -> list[int]:
    chosen = [0] * groups_n
    cur = b
    for g in range(groups_n - 1, -1, -1):
        j = int(choice[g][cur])
        chosen[g] = j
        cur -= cost_steps[g][j]
    return chosen


def solve_pareto(
    groups: list[list[Alt]],
    *,
    budget: int,
    step: int,
    explore_factor: float,
) -> KnapsackResult:
    if not groups:
        raise ValueError("La lista no tiene ítems.")
    for gi, group in enumerate(groups):
        if not group:
            raise ValueError(f"El ítem {gi} no tiene productos.")

    groups_n = len(groups)
    min_cost_required = sum(min(a.cost for a in group) for group in groups)
    feasible = min_cost_required <= budget

    # Presupuesto explorado (un poco más allá del budget) en cantidad de pasos.
    budget_steps = int(budget * explore_factor // step)

    # Costo en pasos redondeado HACIA ARRIBA. Con precios múltiplos de `step`
    # (el caso del dataset) es exacto; si algún precio no lo fuera, el ceil evita
    # subestimar el costo —así nunca se arma una canasta que exceda el presupuesto
    # ni se tapa una alternativa barata metiéndola en un bin más barato del real.
    # (-(-x // step) es el ceil entero, sin pasar por float.)
    cost_steps = [[-(-a.cost // step) for a in group] for group in groups]

    # DP vectorizada con numpy: dp_prev = dp[g-1], dp_g = dp[g].
    dp_prev = np.zeros(budget_steps + 1)  # dp[0]: prefijo vacío, costo 0, valor 0
    choice = np.full((groups_n, budget_steps + 1), -1, dtype=np.int64)

    for g in range(groups_n):
        dp_g = np.full(budget_steps + 1, NEG)
        for j, (cstep, alt) in enumerate(zip(cost_steps[g], groups[g])):
            if cstep > budget_steps:
                continue
            cand = np.full(budget_steps + 1, NEG)
            # cand[b] = dp_prev[b - cstep] + value   (para b >= cstep)
            cand[cstep:] = dp_prev[: budget_steps + 1 - cstep] + alt.value
            better = cand > dp_g
            dp_g = np.where(better, cand, dp_g)
            choice[g][better] = j
        dp_prev = dp_g

    dp_final = dp_prev

    # Extracción del frente: puntos donde dp_final SUBE estrictamente.
    frontier: list[FrontierPoint] = []
    best = NEG
    for b in range(budget_steps + 1):
        v = dp_final[b]
        if v == NEG or v <= best + 1e-9:
            continue
        best = v
        choices_b = _backtrack(choice, cost_steps, b, groups_n)
        # Costo real desde las alternativas elegidas (no b·step, que es solo la cota).
        real_cost = sum(groups[g][choices_b[g]].cost for g in range(groups_n))
        frontier.append(
            FrontierPoint(
                cost=real_cost,
                value=float(v),
                choices=tuple(choices_b),
                within_budget=real_cost <= budget,
            )
        )

    return KnapsackResult(
        frontier=frontier,
        min_cost_required=min_cost_required,
        feasible=feasible,
    )


def recommended_point(result: KnapsackResult, budget: int) -> FrontierPoint | None:
    """Punto de MÁXIMA sostenibilidad con costo ≤ presupuesto."""
    feasibles = [p for p in result.frontier if p.cost <= budget]
    return max(feasibles, key=lambda p: p.value) if feasibles else None


def cheapest_point(result: KnapsackResult) -> FrontierPoint | None:
    """Canasta más barata del frente (primer punto factible)."""
    return result.frontier[0] if result.frontier else None


def subsample_frontier(
    frontier: list[FrontierPoint], max_points: int = 30
) -> list[FrontierPoint]:
    """Submuestrea el frente a ~max_points para el gráfico, conservando extremos."""
    n = len(frontier)
    if n <= max_points:
        return list(frontier)
    idxs = {round(i * (n - 1) / (max_points - 1)) for i in range(max_points)}
    idxs.add(0)
    idxs.add(n - 1)
    return [frontier[i] for i in sorted(idxs)]
