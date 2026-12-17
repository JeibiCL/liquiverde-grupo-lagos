"""Genera data/products_seed.json bajando productos de Open Food Facts (OFF).

Se corre (una o varias veces) offline, y el JSON resultante se commitea. La app
no depende de OFF para funcionar.

Es INCREMENTAL: guarda lo que va bajando por categoría apenas la termina. Si se
vuelve a correr, salta las categorías que ya tienen suficientes productos de OFF
y solo reintenta las que faltan o quedaron bajo el mínimo. Así, aunque OFF tire
503 en varias seguidas, se puede correr de nuevo y completar sin perder lo ya
bajado.

Uso:
    cd backend
    python -m scripts.build_dataset              # baja/completa lo que falte
    python -m scripts.build_dataset --dry-run    # no escribe nada, solo reporta
    python -m scripts.build_dataset --limit 3    # solo las 3 primeras categorías
    python -m scripts.build_dataset --force      # re-baja todas, ignora lo guardado
    python -m scripts.build_dataset --images-only  # solo descarga miniaturas faltantes

OFF tiene un rate limit agresivo en /search: dormimos entre requests y
reintentamos con backoff creciente ante 503/429. Las categorías que igual queden
bajo el mínimo se completan con data/manual_products.json (productos a mano).

Las miniaturas se descargan a data/images/ y el seed apunta a /api/images/...
para no depender de images.openfoodfacts.org en runtime.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

import httpx

# Permite correr el script como módulo (`python -m scripts.build_dataset`) desde backend/.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.categories import CATEGORIES, CATEGORIES_BY_SLUG, Category  # noqa: E402
from app.config import settings  # noqa: E402

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
SEED_PATH = DATA_DIR / "products_seed.json"
MANUAL_PATH = DATA_DIR / "manual_products.json"
IMAGES_DIR = DATA_DIR / "images"
IMAGE_SOURCES_PATH = DATA_DIR / "image_sources.json"  # barcode -> URL original OFF

PER_CATEGORY_TARGET = 10  # hasta cuántos nos quedamos por categoría
MIN_PER_CATEGORY = 4  # bajo esto, completamos con manual_products.json
RATE_LIMIT_SLEEP_S = 8.0  # pausa entre categorías que sí consultan OFF
MAX_RETRIES = 5  # reintentos ante 503/429 de OFF
RETRY_BACKOFF_S = 15.0  # espera base entre reintentos (crece linealmente: 15, 30, 45...)
IMAGE_MAX_RETRIES = 4
IMAGE_RETRY_BACKOFF_S = 5.0
IMAGE_SLEEP_S = 0.8  # pausa entre descargas de miniaturas
LOCAL_IMAGE_PREFIX = "/api/images/"

FIELDS = ",".join(
    [
        "code",
        "product_name",
        "brands",
        "quantity",
        "ecoscore_score",
        "ecoscore_grade",
        "environmental_score_score",
        "environmental_score_grade",
        "nutriscore_grade",
        "labels_tags",
        "origins_tags",
        "packaging_tags",
        "image_front_small_url",
    ]
)

LABEL_PREMIUM_MARKERS = (
    "en:organic",
    "en:eu-organic",
    "en:fair-trade",
    "en:fairtrade-international",
)

# Limpieza de ruido de OFF: palabras/frases que descalifican un producto para
# la presentación fina de la categoría. OFF etiqueta mal (Coca-Cola Zero en
# "sugars", leches saborizadas/proteicas en "milks"). Se busca en
# nombre+marca (minúsculas, sin acentos).
EXCLUDE_KEYWORDS: dict[str, tuple[str, ...]] = {
    "leche-1l": (
        "chocolate",
        "sabor",
        "flavour",
        "flavor",
        "proteina",
        "protein",
        "zero",
        "kefir",
        "avena",
        "berries",
        "frutilla",
        "vainilla",
        "banana",
        "yogurt",
        "yoghurt",
        "yogur",
        "yogu",  # bebidas tipo Yogu Yogu
        "polvo",  # no es presentación 1 L líquida
        "mama",  # fórmulas / leches maternales
        "maternal",
    ),
    "azucar-1kg": (
        "zero",
        "coca",
        "cola",
        "bebida",
        "gaseosa",
        "sprite",
        "fanta",
        "refresco",
        "soft drink",
    ),
}


def _fold(text: str) -> str:
    """Minúsculas + sin acentos simples, para matching robusto."""
    table = str.maketrans("áéíóúüñÁÉÍÓÚÜÑ", "aeiouunAEIOUUN")
    return text.translate(table).lower()


def matches_category(cat: Category, name: str, brand: str | None = None) -> bool:
    """False si el producto es ruido de OFF para esa categoría."""
    banned = EXCLUDE_KEYWORDS.get(cat.slug)
    if not banned:
        return True
    haystack = _fold(f"{name} {brand or ''}")
    return not any(_fold(kw) in haystack for kw in banned)


def _norm_grade(grade: str | None) -> str | None:
    if not grade:
        return None
    g = str(grade).strip().lower()
    return g if g in {"a", "b", "c", "d", "e"} else None


def _as_list(value) -> list[str]:
    if isinstance(value, list):
        return [str(v) for v in value if v]
    return []


def deterministic_price(barcode: str, cat: Category, is_premium: bool) -> int:
    """Precio semi-sintético reproducible: mismo barcode -> mismo precio."""
    seed = int(hashlib.sha256(barcode.encode("utf-8")).hexdigest(), 16)
    rng = random.Random(seed)
    base = rng.uniform(cat.price_min, cat.price_max)
    if is_premium:
        base *= 1.15  # premium realista para orgánico / comercio justo
    capped = min(base, cat.price_max * 1.15)
    return int(round(capped / 10) * 10)  # múltiplo de 10, como en Chile


def build_product(
    cat: Category,
    *,
    barcode: str,
    name: str,
    brand: str | None = None,
    ecoscore_score: float | None = None,
    ecoscore_grade: str | None = None,
    nutriscore_grade: str | None = None,
    labels: list[str] | None = None,
    origins: list[str] | None = None,
    packaging: list[str] | None = None,
    image_url: str | None = None,
    source: str = "off",
) -> dict:
    """Arma el registro final (precio incluido). Lo usan OFF y el fallback manual."""
    labels = labels or []
    origins = origins or []
    packaging = packaging or []
    is_premium = any(m in labels for m in LABEL_PREMIUM_MARKERS)
    return {
        "barcode": barcode,
        "name": name,
        "brand": brand,
        "category": cat.slug,
        "price_clp": deterministic_price(barcode, cat, is_premium),
        "net_amount": cat.net_amount,
        "net_unit": cat.net_unit,
        "ecoscore_score": (
            float(ecoscore_score) if isinstance(ecoscore_score, (int, float)) else None
        ),
        "ecoscore_grade": ecoscore_grade,
        "nutriscore_grade": nutriscore_grade,
        "labels": labels,
        "origins": origins,
        "packaging": packaging,
        "image_url": image_url,
        "source": source,
    }


def fetch_category(client: httpx.Client, cat: Category) -> list[dict]:
    """Consulta OFF para una categoría y devuelve productos normalizados."""
    url = f"{settings.off_base_url}/api/v2/search"
    params = {
        "categories_tags_en": ",".join(cat.off_tags),
        "countries_tags_en": "chile",
        "fields": FIELDS,
        "page_size": 50,
    }
    # OFF /search devuelve 503/429 de forma intermitente: reintentamos con backoff.
    data = None
    for attempt in range(1, MAX_RETRIES + 1):
        resp = client.get(url, params=params)
        if resp.status_code in (429, 503) and attempt < MAX_RETRIES:
            wait = RETRY_BACKOFF_S * attempt
            print(
                f"    . OFF {resp.status_code}, reintento {attempt}/{MAX_RETRIES - 1} en {wait:.0f}s",
                flush=True,
            )
            time.sleep(wait)
            continue
        resp.raise_for_status()
        data = resp.json()
        break

    raw_products = (data or {}).get("products", [])

    out: list[dict] = []
    seen_barcodes: set[str] = set()
    skipped = 0
    for rp in raw_products:
        barcode = str(rp.get("code") or "").strip()
        name = (rp.get("product_name") or "").strip()
        brand = (rp.get("brands") or "").split(",")[0].strip() or None
        if not barcode or not name or barcode in seen_barcodes:
            continue
        if not matches_category(cat, name, brand):
            skipped += 1
            continue
        seen_barcodes.add(barcode)

        # OFF renombró Eco-Score a Green-Score: leemos ambos nombres de campo.
        ecoscore_score = rp.get("ecoscore_score")
        if ecoscore_score is None:
            ecoscore_score = rp.get("environmental_score_score")
        ecoscore_grade = _norm_grade(
            rp.get("ecoscore_grade") or rp.get("environmental_score_grade")
        )

        out.append(
            build_product(
                cat,
                barcode=barcode,
                name=name,
                brand=brand,
                ecoscore_score=ecoscore_score,
                ecoscore_grade=ecoscore_grade,
                nutriscore_grade=_norm_grade(rp.get("nutriscore_grade")),
                labels=_as_list(rp.get("labels_tags")),
                origins=_as_list(rp.get("origins_tags")),
                packaging=_as_list(rp.get("packaging_tags")),
                image_url=rp.get("image_front_small_url") or None,
                source="off",
            )
        )
        if len(out) >= PER_CATEGORY_TARGET:
            break
    if skipped:
        print(f"    · limpieza: {skipped} productos excluidos por nombre/marca")
    return out


def load_manual(slug: str) -> list[dict]:
    """Productos armados a mano para completar categorías débiles."""
    if not MANUAL_PATH.exists():
        return []
    with MANUAL_PATH.open(encoding="utf-8") as f:
        manual = json.load(f)
    cat = CATEGORIES_BY_SLUG.get(slug)
    if cat is None:
        return []

    out: list[dict] = []
    for m in manual:
        if m.get("category") != slug:
            continue
        out.append(
            build_product(
                cat,
                barcode=str(m["barcode"]),
                name=m["name"],
                brand=m.get("brand"),
                ecoscore_score=m.get("ecoscore_score"),
                ecoscore_grade=_norm_grade(m.get("ecoscore_grade")),
                nutriscore_grade=_norm_grade(m.get("nutriscore_grade")),
                labels=_as_list(m.get("labels")),
                origins=_as_list(m.get("origins")),
                packaging=_as_list(m.get("packaging")),
                image_url=m.get("image_url"),
                source="manual",
            )
        )
    return out


def load_existing_seed() -> dict[str, list[dict]]:
    """Carga el seed previo agrupado por categoría (para el modo incremental)."""
    if not SEED_PATH.exists():
        return {}
    with SEED_PATH.open(encoding="utf-8") as f:
        data = json.load(f)
    by_cat: dict[str, list[dict]] = {}
    for p in data:
        by_cat.setdefault(p.get("category", ""), []).append(p)
    return by_cat


def purge_incompatible(by_cat: dict[str, list[dict]]) -> tuple[int, set[str]]:
    """Saca del seed productos OFF que no pasan el filtro de categoría.

    Así, al re-correr el script en modo incremental, las categorías tocadas se
    vuelven a consultar a OFF (para rellenar con productos limpios). Los
    `manual` no se tocan (ya son curados a mano).

    Returns: (n° removidos, set de slugs que perdieron al menos un producto).
    """
    removed = 0
    dirty: set[str] = set()
    for slug, prods in list(by_cat.items()):
        cat = CATEGORIES_BY_SLUG.get(slug)
        if cat is None:
            continue
        kept: list[dict] = []
        for p in prods:
            if p.get("source") == "manual" or matches_category(
                cat, p.get("name", ""), p.get("brand")
            ):
                kept.append(p)
            else:
                removed += 1
                dirty.add(slug)
        by_cat[slug] = kept
    return removed, dirty


def flatten(by_cat: dict[str, list[dict]]) -> list[dict]:
    """Aplana respetando el orden del catálogo (archivo estable entre corridas)."""
    out: list[dict] = []
    for cat in CATEGORIES:
        out.extend(by_cat.get(cat.slug, []))
    known = {c.slug for c in CATEGORIES}
    for slug, prods in by_cat.items():
        if slug not in known:
            out.extend(prods)
    return out


def write_seed(by_cat: dict[str, list[dict]]) -> int:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    products = flatten(by_cat)
    with SEED_PATH.open("w", encoding="utf-8") as f:
        json.dump(products, f, ensure_ascii=False, indent=2)
    return len(products)


def _off_count(prods: list[dict]) -> int:
    return sum(1 for p in prods if p.get("source") == "off")


def print_summary(by_cat: dict[str, list[dict]], categories: list[Category]) -> None:
    print("\n=== Resumen del dataset ===")
    print(f"{'categoría':<18} {'n':>3} {'off':>4} {'man':>4} {'% eco':>7} {'% nutri':>8}")
    total = 0
    for cat in categories:
        prods = by_cat.get(cat.slug, [])
        n = len(prods)
        total += n
        off = _off_count(prods)
        man = n - off
        if n:
            eco = 100 * sum(
                1 for p in prods if p.get("ecoscore_score") is not None or p.get("ecoscore_grade")
            ) / n
            nutri = 100 * sum(1 for p in prods if p.get("nutriscore_grade")) / n
        else:
            eco = nutri = 0.0
        flag = "  <-- bajo mínimo" if n < MIN_PER_CATEGORY else ""
        print(f"{cat.slug:<18} {n:>3} {off:>4} {man:>4} {eco:>6.0f}% {nutri:>7.0f}%{flag}")
    print(f"{'TOTAL':<18} {total:>3}")


def _safe_barcode(code: str) -> str:
    cleaned = "".join(c for c in str(code) if c.isalnum())
    return cleaned or "unknown"


def _image_ext(url: str, content_type: str | None) -> str:
    path = urlparse(url).path.lower()
    for ext in (".jpg", ".jpeg", ".png", ".webp", ".gif"):
        if path.endswith(ext):
            return ".jpg" if ext == ".jpeg" else ext
    if content_type:
        ct = content_type.split(";")[0].strip().lower()
        if ct in ("image/jpeg", "image/jpg"):
            return ".jpg"
        if ct == "image/png":
            return ".png"
        if ct == "image/webp":
            return ".webp"
        if ct == "image/gif":
            return ".gif"
    return ".jpg"


def _load_image_sources() -> dict[str, str]:
    if not IMAGE_SOURCES_PATH.exists():
        return {}
    with IMAGE_SOURCES_PATH.open(encoding="utf-8") as f:
        data = json.load(f)
    return {str(k): str(v) for k, v in data.items() if v}


def _save_image_sources(sources: dict[str, str]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with IMAGE_SOURCES_PATH.open("w", encoding="utf-8") as f:
        json.dump(dict(sorted(sources.items())), f, ensure_ascii=False, indent=2)


def _local_image_path(barcode: str) -> Path | None:
    """Devuelve el archivo local si existe (cualquier extensión conocida)."""
    stem = _safe_barcode(barcode)
    for ext in (".jpg", ".jpeg", ".png", ".webp", ".gif"):
        candidate = IMAGES_DIR / f"{stem}{ext}"
        if candidate.is_file() and candidate.stat().st_size > 0:
            return candidate
    return None


def _download_one_image(client: httpx.Client, url: str, dest: Path) -> Path | None:
    for attempt in range(1, IMAGE_MAX_RETRIES + 1):
        try:
            resp = client.get(url, follow_redirects=True)
            if resp.status_code in (429, 500, 502, 503, 504) and attempt < IMAGE_MAX_RETRIES:
                wait = IMAGE_RETRY_BACKOFF_S * attempt
                print(f"    . imagen HTTP {resp.status_code}, reintento {attempt} en {wait:.0f}s")
                time.sleep(wait)
                continue
            if resp.status_code != 200:
                return None
            ctype = resp.headers.get("content-type", "")
            if "image" not in ctype and not urlparse(url).path.lower().endswith(
                (".jpg", ".jpeg", ".png", ".webp", ".gif")
            ):
                return None
            dest.parent.mkdir(parents=True, exist_ok=True)
            final = dest.with_suffix(_image_ext(url, ctype))
            final.write_bytes(resp.content)
            if final.is_file() and final.stat().st_size > 0:
                return final
            return None
        except httpx.HTTPError:
            if attempt < IMAGE_MAX_RETRIES:
                wait = IMAGE_RETRY_BACKOFF_S * attempt
                print(f"    . error de red en imagen, reintento {attempt} en {wait:.0f}s")
                time.sleep(wait)
                continue
            return None
    return None


def localize_images(
    products: list[dict],
    *,
    dry_run: bool = False,
    force: bool = False,
) -> tuple[int, int, int]:
    """Descarga miniaturas a data/images/ y reescribe image_url a /api/images/...

    Returns: (ok_local, descargadas, fallidas).
    """
    sources = _load_image_sources()
    # Registrar URLs remotas actuales para poder reintentar después.
    for p in products:
        barcode = str(p.get("barcode") or "")
        url = p.get("image_url")
        if barcode and isinstance(url, str) and url.startswith("http"):
            sources[barcode] = url

    headers = {"User-Agent": settings.off_user_agent}
    ok = downloaded = failed = 0
    pending = 0

    with httpx.Client(headers=headers, timeout=settings.off_timeout_s + 20) as client:
        for i, p in enumerate(products):
            barcode = str(p.get("barcode") or "")
            if not barcode:
                p["image_url"] = None
                failed += 1
                continue

            existing = None if force else _local_image_path(barcode)
            if existing is not None:
                p["image_url"] = f"{LOCAL_IMAGE_PREFIX}{existing.name}"
                ok += 1
                continue

            remote = sources.get(barcode) or (
                p.get("image_url") if isinstance(p.get("image_url"), str) and p["image_url"].startswith("http") else None
            )
            if not remote:
                p["image_url"] = None
                failed += 1
                continue

            pending += 1
            stem = _safe_barcode(barcode)
            dest = IMAGES_DIR / f"{stem}{_image_ext(remote, None)}"
            print(f"  [{pending}] {barcode} ...", flush=True)
            if dry_run:
                print("      (dry-run) se descargaría")
                continue

            saved = _download_one_image(client, remote, dest)
            if saved is not None:
                p["image_url"] = f"{LOCAL_IMAGE_PREFIX}{saved.name}"
                sources[barcode] = remote
                downloaded += 1
                ok += 1
                print(f"      ok -> {saved.name}")
            else:
                p["image_url"] = None
                failed += 1
                print("      falló")

            if i < len(products) - 1:
                time.sleep(IMAGE_SLEEP_S)

    if not dry_run:
        _save_image_sources(sources)
    return ok, downloaded, failed


def main() -> None:
    parser = argparse.ArgumentParser(description="Construye products_seed.json desde OFF.")
    parser.add_argument("--dry-run", action="store_true", help="no escribe el archivo")
    parser.add_argument("--limit", type=int, default=0, help="solo N categorías (debug)")
    parser.add_argument(
        "--force", action="store_true", help="re-baja todas las categorías (ignora lo guardado)"
    )
    parser.add_argument(
        "--images-only",
        action="store_true",
        help="solo descarga miniaturas faltantes y actualiza image_url en el seed",
    )
    parser.add_argument(
        "--force-images",
        action="store_true",
        help="vuelve a descargar miniaturas aunque ya existan en data/images/",
    )
    args = parser.parse_args()

    if args.images_only:
        if not SEED_PATH.exists():
            print("No hay products_seed.json; corre el dataset completo primero.")
            return
        products = json.loads(SEED_PATH.read_text(encoding="utf-8"))
        print(f"[images-only] {len(products)} productos en el seed.")
        ok, downloaded, failed = localize_images(
            products, dry_run=args.dry_run, force=args.force_images
        )
        print(f"\nImágenes: {ok} locales, {downloaded} descargadas, {failed} sin imagen.")
        if not args.dry_run:
            SEED_PATH.write_text(
                json.dumps(products, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            print(f"Actualizado {SEED_PATH}")
        return

    categories = CATEGORIES[: args.limit] if args.limit > 0 else CATEGORIES

    # Partimos del seed existente: así solo completamos lo que falta.
    by_cat = load_existing_seed()
    dirty: set[str] = set()
    if by_cat and not args.force:
        print(f"[incremental] seed previo con {sum(len(v) for v in by_cat.values())} productos.")
        n_purged, dirty = purge_incompatible(by_cat)
        if n_purged:
            print(f"[limpieza] {n_purged} productos OFF fuera de categoría: {', '.join(sorted(dirty))}")
            if not args.dry_run:
                write_seed(by_cat)

    headers = {"User-Agent": settings.off_user_agent}
    with httpx.Client(headers=headers, timeout=settings.off_timeout_s + 25) as client:
        for i, cat in enumerate(categories):
            existing = by_cat.get(cat.slug, [])
            # Re-baja si: --force, la limpieza sacó ruido, o la categoría quedó
            # bajo el mínimo (cuenta OFF+manual). Si ya hay ≥MIN con fallback
            # manual, no insistimos en OFF en cada corrida.
            needs_fetch = (
                args.force
                or cat.slug in dirty
                or len(existing) < MIN_PER_CATEGORY
            )
            if not needs_fetch:
                print(
                    f"[{i + 1}/{len(categories)}] {cat.slug} -> ya tiene "
                    f"{_off_count(existing)} de OFF, se salta."
                )
                continue

            print(f"[{i + 1}/{len(categories)}] {cat.slug} ...", flush=True)
            try:
                prods = fetch_category(client, cat)
            except Exception as exc:  # noqa: BLE001
                print(f"    ! error consultando OFF: {exc}")
                prods = []

            # Si OFF falló o no trajo nada, NO pisar productos limpios que ya teníamos.
            existing_off = [p for p in existing if p.get("source") == "off"]
            if not prods and existing_off:
                print(
                    f"    · OFF vacío/falló; se conservan {len(existing_off)} productos OFF limpios"
                )
                prods = list(existing_off)

            # Fallback manual si aún no alcanzamos el mínimo (evita categorías vacías).
            if len(prods) < MIN_PER_CATEGORY:
                have = {p["barcode"] for p in prods}
                manual = [m for m in load_manual(cat.slug) if m["barcode"] not in have]
                if manual:
                    print(f"    + {len(manual)} productos manuales (fallback)")
                    prods.extend(manual)

            by_cat[cat.slug] = prods
            print(f"    -> {len(prods)} productos ({_off_count(prods)} OFF)")

            # Persistimos apenas termina la categoría: si OFF se cae después,
            # lo ya bajado queda guardado y la próxima corrida lo respeta.
            if not args.dry_run:
                n = write_seed(by_cat)
                print(f"    guardado parcial -> {SEED_PATH.name} ({n} en total)")

            if i < len(categories) - 1:
                time.sleep(RATE_LIMIT_SLEEP_S)  # respetar rate limit de OFF

    print_summary(by_cat, categories)

    if args.dry_run:
        print("\n[dry-run] no se escribió el archivo.")
        return

    n = write_seed(by_cat)
    print(f"\nEscrito {SEED_PATH} ({n} productos).")

    # Miniaturas locales (incremental: solo las que falten en data/images/).
    products = flatten(by_cat)
    print("\n=== Miniaturas ===")
    ok, downloaded, failed = localize_images(
        products, dry_run=False, force=args.force_images
    )
    # Reagrupar por categoría tras reescribir image_url
    by_cat = {}
    for p in products:
        by_cat.setdefault(p.get("category", ""), []).append(p)
    write_seed(by_cat)
    print(f"Imágenes: {ok} locales, {downloaded} nuevas, {failed} sin imagen.")


if __name__ == "__main__":
    main()
