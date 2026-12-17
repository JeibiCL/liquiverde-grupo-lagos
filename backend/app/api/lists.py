from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from app.algorithms.scoring import make_weights
from app.config import settings
from app.db import get_session
from app.schemas import (
    BasketItemOut,
    BasketOut,
    FrontierPointOut,
    OptimizeRequest,
    OptimizeResponse,
    SavingsOut,
    ImpactOut,
)
from app.services.catalog import to_product_out
from app.services.optimizer import Basket, OptimizeError, optimize_list

router = APIRouter()


def _basket_out(basket: Basket) -> BasketOut:
    return BasketOut(
        items=[
            BasketItemOut(
                category=line.category,
                product=to_product_out(line.product, line.score),
                quantity=line.quantity,
                subtotal=line.subtotal,
                sustainability=line.sustainability,
            )
            for line in basket.items
        ],
        total_cost=basket.total_cost,
        sustainability_avg=basket.sustainability_avg,
    )


@router.post("/lists/optimize", response_model=OptimizeResponse)
def optimize(
    req: OptimizeRequest,
    session: Session = Depends(get_session),
) -> OptimizeResponse:
    # Pesos del body (opcionales); se normalizan y validan.
    w = req.weights
    try:
        weights = make_weights(w.eco, w.env, w.soc) if w else make_weights()
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    try:
        outcome = optimize_list(
            session,
            budget=req.budget,
            items=[(it.category, it.quantity) for it in req.items],
            weights=weights,
            step=settings.knapsack_step_clp,
            explore_factor=settings.knapsack_explore_factor,
        )
    except OptimizeError as exc:
        detail: dict = {"message": exc.message}
        if exc.min_cost_required is not None:
            detail["min_cost_required"] = exc.min_cost_required
        raise HTTPException(status_code=422, detail=detail) from exc

    return OptimizeResponse(
        recommended=_basket_out(outcome.recommended),
        cheapest=_basket_out(outcome.cheapest),
        frontier=[
            FrontierPointOut(
                cost=p.cost,
                sustainability_avg=p.sustainability_avg,
                within_budget=p.within_budget,
            )
            for p in outcome.frontier
        ],
        savings=SavingsOut(**outcome.savings.__dict__),
        impact=ImpactOut(**outcome.impact.__dict__),
    )
