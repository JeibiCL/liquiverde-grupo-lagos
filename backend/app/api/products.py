from dataclasses import asdict

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import case
from sqlmodel import Session, or_, select

from app.algorithms.scoring import Weights, make_weights, score_product
from app.categories import get_category
from app.db import get_session
from app.models import Product
from app.schemas import ProductOut, ScoreOut, SubstituteOut
from app.services.catalog import (
    score_for,
    substitutes_for,
    to_product_out,
    unit_price_stats,
)
from app.services.off_client import OffNotFoundError, OffUnavailableError, fetch_by_barcode

router = APIRouter()


def get_weights(
    w_eco: float = Query(default=0.40, description="peso económico"),
    w_env: float = Query(default=0.35, description="peso ambiental"),
    w_soc: float = Query(default=0.25, description="peso social"),
) -> Weights:
    """Pesos opcionales por query param. Se normalizan; inválidos -> 422."""
    try:
        return make_weights(w_eco, w_env, w_soc)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _to_out(product: Product, stats, weights: Weights) -> ProductOut:
    return to_product_out(product, score_for(product, stats, weights))


@router.get("/products", response_model=list[ProductOut])
def search_products(
    q: str | None = Query(default=None, description="texto a buscar en nombre o marca"),
    category: str | None = Query(default=None, description="slug de categoría"),
    limit: int = Query(default=20, ge=1, le=100),
    weights: Weights = Depends(get_weights),
    session: Session = Depends(get_session),
) -> list[ProductOut]:
    """Búsqueda local por nombre/marca y/o categoría, con score de sostenibilidad."""
    if category is not None and get_category(category) is None:
        raise HTTPException(status_code=422, detail=f"Categoría desconocida: {category}")

    stmt = select(Product)
    if category:
        stmt = stmt.where(Product.category == category)
    if q:
        pattern = f"%{q.strip()}%"
        name_match = Product.name.ilike(pattern)
        stmt = stmt.where(or_(name_match, Product.brand.ilike(pattern)))
        # Coincidencias por nombre primero (0), luego las que solo matchean por marca (1).
        stmt = stmt.order_by(case((name_match, 0), else_=1), Product.name)
    else:
        stmt = stmt.order_by(Product.category, Product.name)
    stmt = stmt.limit(limit)

    products = list(session.exec(stmt).all())
    stats = unit_price_stats(session)
    return [_to_out(p, stats, weights) for p in products]


@router.get("/products/barcode/{code}", response_model=ProductOut)
def get_by_barcode(
    code: str,
    weights: Weights = Depends(get_weights),
    session: Session = Depends(get_session),
) -> ProductOut:
    """1) DB local; 2) OFF en vivo sin precio (E = N/A). 404 / 502 según el caso."""
    code = code.strip()
    if not code:
        raise HTTPException(status_code=422, detail="Código de barras vacío")

    local = session.exec(select(Product).where(Product.barcode == code)).first()
    if local is not None:
        stats = unit_price_stats(session)
        return _to_out(local, stats, weights)

    try:
        off = fetch_by_barcode(code)
    except OffNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except OffUnavailableError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    # Sin precio ni categoría local: económico = None; ambiental usa Eco-Score de OFF.
    sr = score_product(
        price_clp=None,
        net_amount=1.0,
        co2_per_kg=5.0,
        ecoscore_score=off.ecoscore_score,
        ecoscore_grade=off.ecoscore_grade,
        nutriscore_grade=off.nutriscore_grade,
        labels=off.labels,
        origins=off.origins,
        packaging=off.packaging,
        u_min=None,
        u_max=None,
        weights=weights,
    )
    return ProductOut(
        id=None,
        barcode=off.barcode,
        name=off.name,
        brand=off.brand,
        category="off-lookup",
        price_clp=None,
        net_amount=1.0,
        net_unit="unit",
        ecoscore_score=off.ecoscore_score,
        ecoscore_grade=off.ecoscore_grade,
        nutriscore_grade=off.nutriscore_grade,
        labels=off.labels,
        origins=off.origins,
        packaging=off.packaging,
        image_url=off.image_url,
        score=ScoreOut(**asdict(sr)),
        source="off",
        price_is_synthetic=True,
    )


@router.get("/products/{product_id}", response_model=ProductOut)
def get_product(
    product_id: int,
    weights: Weights = Depends(get_weights),
    session: Session = Depends(get_session),
) -> ProductOut:
    product = session.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    stats = unit_price_stats(session)
    return _to_out(product, stats, weights)


@router.get("/products/{product_id}/substitutes", response_model=list[SubstituteOut])
def get_substitutes(
    product_id: int,
    limit: int = Query(default=5, ge=1, le=20),
    weights: Weights = Depends(get_weights),
    session: Session = Depends(get_session),
) -> list[SubstituteOut]:
    product = session.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    stats = unit_price_stats(session)
    return [
        SubstituteOut(
            product=to_product_out(p, sr),
            delta_total=round(sub.delta_total, 1),
            delta_price=sub.delta_price,
            label=sub.label,
        )
        for p, sr, sub in substitutes_for(session, product, stats, weights, limit)
    ]
