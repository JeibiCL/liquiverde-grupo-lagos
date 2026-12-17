from app.algorithms.substitution import (
    SubCandidate,
    rank_substitutes,
)


def c(ref, total, sust, price, nutri=None):
    return SubCandidate(ref=ref, total=total, sustainability=sust, price=price, nutriscore_grade=nutri)


TARGET = c(1, total=50.0, sust=40.0, price=2000, nutri="c")


def test_only_more_sustainable_total_are_returned():
    cands = [TARGET, c(2, 60.0, 50.0, 2200), c(3, 40.0, 30.0, 1500)]
    subs = rank_substitutes(TARGET, cands)
    refs = [s.ref for s in subs]
    assert 2 in refs  # total 60 > 50
    assert 3 not in refs  # total 40 < 50
    assert 1 not in refs  # el mismo producto nunca


def test_worse_nutriscore_is_filtered_out():
    # candidato con mejor total pero Nutri-Score peor (d > c) -> descartado.
    cands = [TARGET, c(2, 70.0, 60.0, 2100, nutri="d")]
    assert rank_substitutes(TARGET, cands) == []


def test_better_nutriscore_passes():
    cands = [TARGET, c(2, 70.0, 60.0, 2100, nutri="a")]
    subs = rank_substitutes(TARGET, cands)
    assert [s.ref for s in subs] == [2]


def test_missing_nutri_does_not_filter():
    target_no_nutri = c(1, 50.0, 40.0, 2000, nutri=None)
    cands = [target_no_nutri, c(2, 70.0, 60.0, 2100, nutri="e")]
    subs = rank_substitutes(target_no_nutri, cands)
    assert [s.ref for s in subs] == [2]


def test_sorted_by_delta_total_desc():
    cands = [TARGET, c(2, 55.0, 45.0, 2100), c(3, 80.0, 70.0, 2300), c(4, 65.0, 55.0, 2200)]
    subs = rank_substitutes(TARGET, cands)
    assert [s.ref for s in subs] == [3, 4, 2]
    assert subs[0].delta_total == 30.0


def test_limit_respected():
    cands = [TARGET] + [c(i, 50.0 + i, 40.0 + i, 2100) for i in range(2, 10)]
    assert len(rank_substitutes(TARGET, cands, limit=3)) == 3


def test_labels():
    # más barato y más sustentable: precio menor y sust mayor
    subs = rank_substitutes(TARGET, [TARGET, c(2, 70.0, 60.0, 1800)])
    assert subs[0].label == "Más barato y más sustentable"
    assert subs[0].delta_price == -200

    # más sustentable pero más caro
    subs = rank_substitutes(TARGET, [TARGET, c(2, 70.0, 60.0, 2500)])
    assert subs[0].label == "Más sustentable"

    # más barato pero menos sustentable (sube el total por lo económico)
    subs = rank_substitutes(TARGET, [TARGET, c(2, 55.0, 30.0, 1200)])
    assert subs[0].label == "Más barato"
