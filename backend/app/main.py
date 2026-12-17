import json
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlmodel import Session, select

from app.api import lists, meta, products
from app.config import settings
from app.db import create_db_and_tables, engine
from app.models import Product

SEED_PATH = Path(__file__).resolve().parent.parent / "data" / "products_seed.json"


def seed_if_empty() -> None:
    """Si la tabla está vacía y existe el seed, lo carga. No falla si no hay seed."""
    with Session(engine) as session:
        existing = session.exec(select(Product.id).limit(1)).first()
        if existing is not None:
            return
        if not SEED_PATH.exists():
            print(f"[seed] {SEED_PATH.name} no existe todavía; se parte con DB vacía.")
            return

        with SEED_PATH.open(encoding="utf-8") as f:
            records = json.load(f)

        for rec in records:
            session.add(Product(**rec))
        session.commit()
        print(f"[seed] {len(records)} productos cargados desde {SEED_PATH.name}.")


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db_and_tables()
    seed_if_empty()
    yield


app = FastAPI(title="LiquiVerde API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(meta.router, prefix="/api", tags=["meta"])
app.include_router(products.router, prefix="/api", tags=["products"])
app.include_router(lists.router, prefix="/api", tags=["lists"])
