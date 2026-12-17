import json
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlmodel import Session, select

from app.api import lists, meta, products
from app.config import settings
from app.db import create_db_and_tables, engine
from app.models import Product

SEED_PATH = Path(__file__).resolve().parent.parent / "data" / "products_seed.json"
# En el deploy (Dockerfile raíz) el build de Vite vive en backend/../static → /app/static.
STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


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

# Frontend embebido (Render / Dockerfile raíz). En local sin `static/` no se monta:
# Vite sigue en :5173 y docker-compose sigue con nginx.
if STATIC_DIR.is_dir() and (STATIC_DIR / "index.html").is_file():
    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="frontend")

