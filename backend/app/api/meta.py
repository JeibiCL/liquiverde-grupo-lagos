from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlmodel import Session, select

from app.categories import CATEGORIES
from app.db import get_session
from app.models import Product
from app.schemas import CategoryOut, HealthResponse

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok")


@router.get("/categories", response_model=list[CategoryOut])
def list_categories(session: Session = Depends(get_session)) -> list[CategoryOut]:
    # Conteo de productos por categoría en una sola query.
    rows = session.exec(
        select(Product.category, func.count(Product.id)).group_by(Product.category)
    ).all()
    counts = {category: count for category, count in rows}

    return [
        CategoryOut(
            slug=c.slug,
            name=c.name,
            net_amount=c.net_amount,
            net_unit=c.net_unit,
            price_min=c.price_min,
            price_max=c.price_max,
            product_count=counts.get(c.slug, 0),
        )
        for c in CATEGORIES
    ]
