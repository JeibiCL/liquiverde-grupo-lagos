import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.db import get_session
from app.main import app
from app.models import Product

# DB en memoria compartida entre conexiones (StaticPool).
engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)

SEED = [
    # leche-1l (co2 1.4, net 1.0 l)
    dict(category="leche-1l", name="Leche barata", barcode="7801234567890",
         price_clp=1000, net_amount=1.0, net_unit="l",
         ecoscore_grade="c", nutriscore_grade="b", source="off"),
    dict(category="leche-1l", name="Leche verde", price_clp=1200, net_amount=1.0, net_unit="l",
         ecoscore_grade="a", nutriscore_grade="a", labels=["en:organic"], origins=["en:chile"],
         source="off"),
    dict(category="leche-1l", name="Leche media", price_clp=1400, net_amount=1.0, net_unit="l",
         ecoscore_grade="b", source="off"),
    # arroz-1kg (co2 4.0, net 1.0 kg)
    dict(category="arroz-1kg", name="Arroz barato", price_clp=1200, net_amount=1.0, net_unit="kg",
         ecoscore_grade="c", source="off"),
    dict(category="arroz-1kg", name="Arroz verde", price_clp=1800, net_amount=1.0, net_unit="kg",
         ecoscore_grade="a", nutriscore_grade="b", source="off"),
    dict(category="arroz-1kg", name="Arroz caro", price_clp=2200, net_amount=1.0, net_unit="kg",
         ecoscore_grade="b", nutriscore_grade="a", source="off"),
]


@pytest.fixture(autouse=True)
def seeded_db():
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        for rec in SEED:
            s.add(Product(**rec))
        s.commit()
    app.dependency_overrides[get_session] = _session
    yield
    app.dependency_overrides.clear()
    SQLModel.metadata.drop_all(engine)


def _session():
    with Session(engine) as s:
        yield s


# TestClient sin `with`: no dispara el lifespan (usamos la DB en memoria inyectada).
client = TestClient(app)


def test_health():
    assert client.get("/api/health").json() == {"status": "ok"}


def test_products_returns_scores():
    r = client.get("/api/products", params={"category": "leche-1l"})
    assert r.status_code == 200
    data = r.json()
    assert len(data) == 3
    assert all(p["score"] is not None for p in data)


def test_optimize_happy_path():
    body = {
        "budget": 5000,
        "items": [
            {"category": "leche-1l", "quantity": 2},
            {"category": "arroz-1kg", "quantity": 1},
        ],
    }
    r = client.post("/api/lists/optimize", json=body)
    assert r.status_code == 200, r.text
    data = r.json()

    assert data["recommended"]["total_cost"] <= body["budget"]
    assert len(data["recommended"]["items"]) == 2
    assert data["cheapest"]["total_cost"] <= data["recommended"]["total_cost"]
    assert len(data["frontier"]) >= 1

    # Ahorro e impacto ahora van DENTRO de cada canasta.
    for basket_key in ("recommended", "cheapest"):
        b = data[basket_key]
        assert all(k in b["savings"] for k in ("baseline_cost", "optimized_cost", "amount", "pct"))
        assert all(k in b["impact"] for k in ("baseline_co2_kg", "optimized_co2_kg", "reduction_kg", "pct"))

    # El mismo baseline para ambas; cheapest ahorra al menos tanto como recommended.
    assert data["cheapest"]["savings"]["baseline_cost"] == data["recommended"]["savings"]["baseline_cost"]
    assert data["cheapest"]["savings"]["amount"] >= data["recommended"]["savings"]["amount"]


def test_barcode_local_hit():
    r = client.get("/api/products/barcode/7801234567890")
    assert r.status_code == 200
    data = r.json()
    assert data["name"] == "Leche barata"
    assert data["score"] is not None
    assert data["price_clp"] == 1000


def test_barcode_off_live_without_price(monkeypatch):
    from app.services.off_client import OffProduct
    import app.api.products as products_api

    def fake_fetch(code: str):
        return OffProduct(
            barcode=code,
            name="Producto OFF Demo",
            brand="DemoBrand",
            ecoscore_grade="b",
            nutriscore_grade="c",
            labels=["en:organic"],
            origins=["en:chile"],
            packaging=[],
            image_url=None,
        )

    monkeypatch.setattr(products_api, "fetch_by_barcode", fake_fetch)

    r = client.get("/api/products/barcode/9999999999999")
    assert r.status_code == 200
    data = r.json()
    assert data["id"] is None
    assert data["price_clp"] is None
    assert data["name"] == "Producto OFF Demo"
    assert data["score"]["economic"] is None
    assert data["score"]["total"] is not None


def test_barcode_off_unavailable_is_502(monkeypatch):
    from app.services.off_client import OffUnavailableError
    import app.api.products as products_api

    def boom(code: str):
        raise OffUnavailableError("Open Food Facts no está disponible ahora (HTTP 503).")

    monkeypatch.setattr(products_api, "fetch_by_barcode", boom)
    r = client.get("/api/products/barcode/9999999999998")
    assert r.status_code == 502
    assert "Open Food Facts" in r.json()["detail"]


def test_barcode_not_found_is_404(monkeypatch):
    from app.services.off_client import OffNotFoundError
    import app.api.products as products_api

    def missing(code: str):
        raise OffNotFoundError(f"No se encontró el código {code} en Open Food Facts.")

    monkeypatch.setattr(products_api, "fetch_by_barcode", missing)
    r = client.get("/api/products/barcode/0000000000000")
    assert r.status_code == 404


def test_substitutes_same_category_only():
    leches = client.get("/api/products", params={"category": "leche-1l"}).json()
    target = next(p for p in leches if p["name"] == "Leche barata")
    r = client.get(f"/api/products/{target['id']}/substitutes")
    assert r.status_code == 200
    subs = r.json()
    for s in subs:
        assert s["product"]["category"] == "leche-1l"
        assert s["product"]["id"] != target["id"]
        assert "label" in s


def test_substitutes_404_for_missing_product():
    assert client.get("/api/products/999999/substitutes").status_code == 404


def test_optimize_unknown_category_is_422():
    body = {"budget": 5000, "items": [{"category": "no-existe", "quantity": 1}]}
    assert client.post("/api/lists/optimize", json=body).status_code == 422


def test_optimize_empty_list_is_422():
    body = {"budget": 5000, "items": []}
    r = client.post("/api/lists/optimize", json=body)
    assert r.status_code == 422


def test_optimize_insufficient_budget_returns_min_cost_required():
    # Canasta más barata: leche 1000 + arroz 1200 = 2200; budget por debajo.
    body = {
        "budget": 1500,
        "items": [
            {"category": "leche-1l", "quantity": 1},
            {"category": "arroz-1kg", "quantity": 1},
        ],
    }
    r = client.post("/api/lists/optimize", json=body)
    assert r.status_code == 422
    assert r.json()["detail"]["min_cost_required"] == 2200


def test_optimize_invalid_weights_is_422():
    body = {
        "budget": 5000,
        "items": [{"category": "leche-1l", "quantity": 1}],
        "weights": {"eco": -1, "env": 1, "soc": 1},
    }
    assert client.post("/api/lists/optimize", json=body).status_code == 422
