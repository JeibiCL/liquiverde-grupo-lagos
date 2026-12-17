import itertools

import pytest

from app.algorithms.knapsack import (
    Alt,
    cheapest_point,
    recommended_point,
    solve_pareto,
    subsample_frontier,
)

STEP = 10
EXPLORE = 1.25


def brute_frontier(groups: list[list[Alt]], budget: int, step: int, explore: float):
    """Frente de Pareto exacto por enumeración (referencia para los tests)."""
    cap = int(budget * explore // step) * step
    best_val: dict[int, float] = {}
    for combo in itertools.product(*[range(len(g)) for g in groups]):
        cost = sum(groups[g][j].cost for g, j in enumerate(combo))
        if cost > cap:
            continue
        val = sum(groups[g][j].value for g, j in enumerate(combo))
        if cost not in best_val or val > best_val[cost]:
            best_val[cost] = val
    # Escalera: por costo ascendente, conservar solo cuando el valor sube.
    front: list[tuple[int, float]] = []
    best = float("-inf")
    for cost in sorted(best_val):
        v = best_val[cost]
        if v > best + 1e-9:
            best = v
            front.append((cost, v))
    return front


# Instancia chica: 3 grupos × 3 productos (27 canastas).
GROUPS_3x3 = [
    [Alt(1000, 20.0), Alt(1500, 50.0), Alt(2000, 80.0)],
    [Alt(800, 30.0), Alt(1200, 40.0), Alt(1600, 90.0)],
    [Alt(500, 10.0), Alt(900, 60.0), Alt(1300, 70.0)],
]


def test_frontier_matches_brute_force():
    budget = 4000
    result = solve_pareto(GROUPS_3x3, budget=budget, step=STEP, explore_factor=EXPLORE)
    got = [(p.cost, round(p.value, 6)) for p in result.frontier]
    expected = [(c, round(v, 6)) for c, v in brute_frontier(GROUPS_3x3, budget, STEP, EXPLORE)]
    assert got == expected


def test_no_frontier_point_dominates_another():
    result = solve_pareto(GROUPS_3x3, budget=4000, step=STEP, explore_factor=EXPLORE)
    pts = result.frontier
    # Costo y valor estrictamente crecientes -> nadie domina a nadie.
    for a, b in zip(pts, pts[1:]):
        assert b.cost > a.cost
        assert b.value > a.value


def test_frontier_choices_reconstruct_reported_cost_and_value():
    result = solve_pareto(GROUPS_3x3, budget=4000, step=STEP, explore_factor=EXPLORE)
    for p in result.frontier:
        cost = sum(GROUPS_3x3[g][j].cost for g, j in enumerate(p.choices))
        value = sum(GROUPS_3x3[g][j].value for g, j in enumerate(p.choices))
        assert cost == p.cost
        assert value == pytest.approx(p.value)


def test_recommended_is_within_budget_and_max_sustainability():
    budget = 3500
    result = solve_pareto(GROUPS_3x3, budget=budget, step=STEP, explore_factor=EXPLORE)
    rec = recommended_point(result, budget)
    assert rec is not None
    assert rec.cost <= budget
    # Ningún punto factible (≤ budget) tiene más valor que el recomendado.
    feasibles = [p for p in result.frontier if p.cost <= budget]
    assert all(p.value <= rec.value for p in feasibles)


def test_cheapest_is_first_point_and_equals_min_cost():
    result = solve_pareto(GROUPS_3x3, budget=4000, step=STEP, explore_factor=EXPLORE)
    cheap = cheapest_point(result)
    assert cheap is not None
    assert cheap.cost == result.min_cost_required
    assert cheap.cost == 1000 + 800 + 500  # alternativa más barata por grupo


def test_insufficient_budget_is_infeasible_with_min_cost_required():
    # min_cost_required = 2300; budget por debajo -> infactible.
    result = solve_pareto(GROUPS_3x3, budget=2000, step=STEP, explore_factor=EXPLORE)
    assert result.min_cost_required == 2300
    assert result.feasible is False
    assert recommended_point(result, 2000) is None


def test_empty_list_raises():
    with pytest.raises(ValueError):
        solve_pareto([], budget=1000, step=STEP, explore_factor=EXPLORE)


def test_group_without_products_raises():
    with pytest.raises(ValueError):
        solve_pareto([[Alt(1000, 10.0)], []], budget=1000, step=STEP, explore_factor=EXPLORE)


def test_single_group_single_product():
    result = solve_pareto([[Alt(1000, 42.0)]], budget=2000, step=STEP, explore_factor=EXPLORE)
    assert len(result.frontier) == 1
    assert result.frontier[0].cost == 1000
    assert result.frontier[0].value == pytest.approx(42.0)
    assert result.frontier[0].within_budget is True


def test_within_budget_flag_marks_points_over_budget():
    budget = 2500  # explora hasta 3125
    result = solve_pareto(GROUPS_3x3, budget=budget, step=STEP, explore_factor=EXPLORE)
    assert any(p.within_budget for p in result.frontier)
    over = [p for p in result.frontier if not p.within_budget]
    assert all(p.cost > budget for p in over)


def test_frontier_matches_brute_force_several_budgets():
    for budget in (2300, 2800, 3200, 4000, 5000):
        result = solve_pareto(GROUPS_3x3, budget=budget, step=STEP, explore_factor=EXPLORE)
        got = [(p.cost, round(p.value, 6)) for p in result.frontier]
        expected = [
            (c, round(v, 6)) for c, v in brute_frontier(GROUPS_3x3, budget, STEP, EXPLORE)
        ]
        assert got == expected, f"budget={budget}"


def test_ceil_rounding_never_underestimates_cost():
    # Precio NO múltiplo de step: el costo en pasos debe redondear hacia arriba.
    # Con floor, la cara ($150 -> 1 paso de $100) caería en el mismo bin que la
    # barata ($100 -> 1 paso) y la taparía por valor, dejando la barata fuera del
    # frente. Con ceil, la cara pasa al bin de $200 y la barata sobrevive.
    groups = [[Alt(150, 100.0), Alt(100, 10.0)]]
    budget = 160
    result = solve_pareto(groups, budget=budget, step=100, explore_factor=1.25)
    costs = [p.cost for p in result.frontier]
    assert 100 in costs  # la opción barata sigue en el frente
    # Y ningún punto reporta un costo menor al real de su canasta.
    for p in result.frontier:
        real = sum(groups[g][j].cost for g, j in enumerate(p.choices))
        assert p.cost == real


def test_subsample_keeps_extremes_and_caps_count():
    result = solve_pareto(GROUPS_3x3, budget=5000, step=STEP, explore_factor=EXPLORE)
    sub = subsample_frontier(result.frontier, max_points=3)
    assert len(sub) <= 3
    assert sub[0] == result.frontier[0]
    assert sub[-1] == result.frontier[-1]
