from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import case
from sqlmodel import Session, or_, select

from app.algorithms.scoring import Weights, make_weights
from app.categories import get_category
from app.db import get_session
from app.models import Product
from app.schemas import ProductOut, SubstituteOut
from app.services.catalog import (
    score_for,
    substitutes_for,
    to_product_out,
    unit_price_stats,
)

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
