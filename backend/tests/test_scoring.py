"""Тесты Модуля 4: скоринг путей."""

from src.services.scoring_service import _confidence, _novelty, _risk, score_path


def _path(edges, docs):
    return {"edges": edges, "documents": docs, "entities": []}


def test_confidence_product():
    edges = [{"confidence": 0.9}, {"confidence": 0.5}]
    assert abs(_confidence(edges) - 0.45) < 1e-9


def test_confidence_empty():
    assert _confidence([]) == 0.0


def test_novelty_grows_with_docs_and_length():
    short = _novelty([{"rel": "INCREASES"}], ["a"])
    long = _novelty([{"rel": "INCREASES"}, {"rel": "INCREASES"}], ["a", "b"])
    assert long > short
    assert 0.0 <= short <= 1.0 and 0.0 <= long <= 1.0


def test_risk_penalizes_decreases_to_kpi():
    edges = [{"rel": "DECREASES", "to": "пластичность"}]
    high = _risk(edges, ["пластичность"])
    low = _risk(edges, ["прочность"])
    assert high > low


def test_score_path_prefers_confident_positive_path():
    good = _path([{"rel": "INCREASES", "to": "прочность", "confidence": 0.95}], ["d1.pdf", "d2.pdf"])
    risky = _path([{"rel": "DECREASES", "to": "пластичность", "confidence": 0.5}], ["d1.pdf"])
    s_good, _ = score_path(good, user_kpis=["прочность", "пластичность"])
    s_risky, _ = score_path(risky, user_kpis=["прочность", "пластичность"])
    assert s_good > s_risky


def test_score_breakdown_keys():
    _, breakdown = score_path(_path([{"rel": "INCREASES", "confidence": 0.8}], ["d.pdf"]))
    assert set(breakdown) == {"confidence", "novelty", "risk"}


def test_custom_weights_applied():
    p = _path([{"rel": "INCREASES", "confidence": 0.8}], ["d.pdf", "e.pdf"])
    only_conf, _ = score_path(p, weights={"w1": 1.0, "w2": 0.0, "w3": 0.0})
    only_nov, _ = score_path(p, weights={"w1": 0.0, "w2": 1.0, "w3": 0.0})
    assert only_conf != only_nov
