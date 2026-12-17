import pytest

from app.algorithms.savings import (
    category_median,
    compute_impact,
    compute_savings,
    factor_a,
    product_co2,
)


# --- Mediana: n par e impar --------------------------------------------------

def test_median_odd():
    assert category_median([1190, 1490, 2290]) == 1490


def test_median_even_is_average_of_middle_two():
    assert category_median([1000, 1200, 1400, 2000]) == 1300  # (1200+1400)/2


# --- Ahorro ------------------------------------------------------------------

def test_savings_positive():
    r = compute_savings(26100, 23890)
    assert r.baseline_cost == 26100
    assert r.optimized_cost == 23890
    assert r.amount == 2210
    assert r.pct == pytest.approx(8.5, abs=0.05)


def test_savings_can_be_negative():
    # El punto recomendado puede priorizar sostenibilidad y costar más.
    r = compute_savings(20000, 23000)
    assert r.amount == -3000
    assert r.pct < 0


def test_savings_zero_baseline_is_safe():
    r = compute_savings(0, 0)
    assert r.pct == 0.0


# --- Impacto CO2 -------------------------------------------------------------

def test_factor_a_range():
    assert factor_a(100) == pytest.approx(0.8)  # A alto -> menor huella
    assert factor_a(0) == pytest.approx(1.2)  # A bajo -> mayor huella
    assert factor_a(50) == pytest.approx(1.0)


def test_product_co2_scales_with_quantity_and_factor():
    # co2_per_kg=4, net_kg=1, q=2, A=50 -> 4*1*2*1.0 = 8
    assert product_co2(4.0, 1.0, 2, 50) == pytest.approx(8.0)


def test_impact_reduction_when_choosing_greener_product():
    # baseline con A mediana=50 (factor 1.0), elegido A=90 (factor 0.84)
    baseline = product_co2(4.0, 1.0, 1, 50)  # 4.0
    optimized = product_co2(4.0, 1.0, 1, 90)  # 4*0.84 = 3.36
    r = compute_impact(baseline, optimized)
    assert r.baseline_co2_kg == pytest.approx(4.0)
    assert r.optimized_co2_kg == pytest.approx(3.36)
    assert r.reduction_kg == pytest.approx(0.64)
    assert r.pct == pytest.approx(16.0, abs=0.1)
