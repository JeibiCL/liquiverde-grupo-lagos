import math

import pytest

from app.algorithms.scoring import (
    economic_score,
    environmental_score,
    labels_score,
    make_weights,
    score_product,
    social_score,
)


def approx(a: float, b: float, tol: float = 1e-6) -> bool:
    return math.isclose(a, b, abs_tol=tol)


# --- Económico: min-max dentro de la categoría -------------------------------

def test_economic_cheapest_is_100_and_most_expensive_is_0():
    # rango de precio por unidad en la categoría: [1190, 2290]
    assert approx(economic_score(1190, 1.0, 1190, 2290), 100.0)
    assert approx(economic_score(2290, 1.0, 1190, 2290), 0.0)


def test_economic_midpoint():
    # u = 1490, (2290-1490)/(2290-1190) = 800/1100
    assert approx(economic_score(1490, 1.0, 1190, 2290), 100 * 800 / 1100)


def test_economic_uses_price_per_unit_not_raw_price():
    # 2000 CLP por 0.5 kg = 4000/kg; rango por kg [2000, 6000] -> mitad
    assert approx(economic_score(2000, 0.5, 2000, 6000), 50.0)


def test_economic_single_product_is_50():
    assert economic_score(1500, 1.0, 1500, 1500) == 50.0
    assert economic_score(1500, 1.0, None, None) == 50.0


def test_economic_without_price_is_none():
    assert economic_score(None, 1.0, 1190, 2290) is None


# --- Ambiental: cascada score -> grade -> fallback ---------------------------

def test_environmental_uses_real_score_first():
    a, estimated = environmental_score(63.0, "a", co2_per_kg=4.0, packaging=["en:plastic"])
    assert approx(a, 63.0) and estimated is False


def test_environmental_falls_back_to_grade():
    a, estimated = environmental_score(None, "b", co2_per_kg=4.0, packaging=[])
    assert a == 70.0 and estimated is False


def test_environmental_fallback_by_co2_and_packaging_penalty():
    # sin eco-score: A = 100*(1 - 4/10) = 60, menos 10 por plástico = 50
    a, estimated = environmental_score(None, None, co2_per_kg=4.0, packaging=["en:plastic"])
    assert approx(a, 50.0) and estimated is True


def test_environmental_fallback_clamped_at_zero():
    a, estimated = environmental_score(None, None, co2_per_kg=20.0, packaging=["en:plastic"])
    assert a == 0.0 and estimated is True


# --- Social: etiquetas + Nutri-Score -----------------------------------------

def test_labels_score_accumulates_and_caps_at_100():
    L = labels_score(
        ["en:fair-trade", "en:organic", "en:rainforest-alliance"],
        ["en:chile"],
    )
    assert L == 100.0  # 40 + 30 + 20 (chile) + 20 -> cap 100


def test_labels_score_zero_when_no_labels():
    assert labels_score([], []) == 0.0


def test_social_with_nutri_blends_L_and_N():
    # L = 50 (organic 30 + chile 20), N(b)=75 -> 0.4*50 + 0.6*75 = 65
    s = social_score(["en:organic"], ["en:chile"], "b")
    assert approx(s, 0.4 * 50 + 0.6 * 75)


def test_social_without_nutri_equals_labels():
    s = social_score(["en:organic"], ["en:chile"], None)
    assert approx(s, 50.0)


def test_social_is_none_without_nutri_and_without_labels():
    # Caso típico en Chile: ni Nutri-Score ni etiquetas sociales -> dato faltante.
    assert social_score([], [], None) is None
    assert social_score(["en:no-gluten"], [], None) is None  # etiqueta sin peso social


def test_social_zero_is_a_real_value_when_nutri_is_e():
    # Nutri-Score e con L=0 -> S = 0 (dato real, NO faltante).
    assert social_score([], [], "e") == 0.0


# --- Pesos: validación y normalización ---------------------------------------

def test_weights_are_normalized_to_sum_one():
    w = make_weights(40, 35, 25)
    assert approx(w.eco + w.env + w.soc, 1.0)
    assert approx(w.eco, 0.40)


def test_weights_reject_negative():
    with pytest.raises(ValueError):
        make_weights(-1, 1, 1)


def test_weights_reject_all_zero():
    with pytest.raises(ValueError):
        make_weights(0, 0, 0)


# --- Total y re-normalización de dimensiones faltantes -----------------------

def _args(**overrides):
    base = dict(
        price_clp=1490,
        net_amount=1.0,
        co2_per_kg=4.0,
        ecoscore_score=None,
        ecoscore_grade="b",
        nutriscore_grade=None,
        labels=["en:organic"],
        origins=["en:chile"],
        packaging=[],
        u_min=1190,
        u_max=2290,
    )
    base.update(overrides)
    return base


def test_product_without_nutri_keeps_social_and_does_not_renormalize():
    """Sin Nutri-Score, Social SIGUE presente (S = L). No se re-normaliza; solo
    baja la confianza y cambia la fórmula de S."""
    r = score_product(**_args())
    E = 100 * (2290 - 1490) / (2290 - 1190)  # 72.7272...
    A = 70.0  # grade b
    S = 50.0  # labels (organic 30 + chile 20), sin nutri
    expected_total = 0.40 * E + 0.35 * A + 0.25 * S  # suma de pesos = 1
    assert approx(r.economic, E)
    assert r.environmental == A and r.environmental_estimated is False
    assert approx(r.social, S)
    assert approx(r.total, expected_total)
    # E real (precio), A real (grade), S no real (sin nutri) -> 2/3
    assert approx(r.confidence, 2 / 3)


def test_missing_price_renormalizes_weights_over_present_dims():
    """E = None (p. ej. lookup por barcode sin precio): el total se calcula solo
    con ambiental y social, re-normalizando sus pesos (no se cuenta E como 0)."""
    r = score_product(**_args(price_clp=None))
    A, S = 70.0, 50.0
    expected = (0.35 * A + 0.25 * S) / (0.35 + 0.25)
    assert r.economic is None
    assert approx(r.total, expected)
    # Comparación: tratar E como 0 daría un total MENOR (castigo injusto).
    assert expected > (0.40 * 0 + 0.35 * A + 0.25 * S)
    assert approx(r.confidence, 1 / 3)  # solo A real


def test_no_social_data_renormalizes_over_economic_and_environmental():
    """Sin Nutri-Score ni etiquetas: Social = None y el total se re-normaliza
    sobre económico y ambiental (no se castiga con S = 0)."""
    r = score_product(**_args(nutriscore_grade=None, labels=[], origins=[]))
    E = 100 * (2290 - 1490) / (2290 - 1190)
    A = 70.0
    expected = (0.40 * E + 0.35 * A) / (0.40 + 0.35)
    assert r.social is None
    assert approx(r.total, expected)
    # Un S = 0 habría dado un total MENOR (castigo injusto por dato faltante).
    assert expected > 0.40 * E + 0.35 * A + 0.25 * 0
    assert approx(r.confidence, 2 / 3)  # E real + A real; social sin dato


def test_estimated_environmental_lowers_confidence():
    r = score_product(**_args(ecoscore_grade=None, nutriscore_grade="a"))
    assert r.environmental_estimated is True
    # E real + A estimado(no) + S real(nutri) = 2/3
    assert approx(r.confidence, 2 / 3)
