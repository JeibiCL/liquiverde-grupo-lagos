"""Cliente de Open Food Facts para lookup por código de barras."""

from __future__ import annotations

from dataclasses import dataclass, field

import httpx

from app.config import settings


class OffUnavailableError(Exception):
    """OFF caído, timeout o error de red/servidor."""


class OffNotFoundError(Exception):
    """El barcode no existe en OFF."""


@dataclass
class OffProduct:
    barcode: str
    name: str
    brand: str | None = None
    ecoscore_score: float | None = None
    ecoscore_grade: str | None = None
    nutriscore_grade: str | None = None
    labels: list[str] = field(default_factory=list)
    origins: list[str] = field(default_factory=list)
    packaging: list[str] = field(default_factory=list)
    image_url: str | None = None


def _norm_grade(grade: str | None) -> str | None:
    if not grade:
        return None
    g = str(grade).strip().lower()
    return g if g in {"a", "b", "c", "d", "e"} else None


def _as_list(value) -> list[str]:
    if isinstance(value, list):
        return [str(v) for v in value if v]
    return []


def fetch_by_barcode(code: str) -> OffProduct:
    """Consulta OFF por barcode. Lanza OffNotFoundError o OffUnavailableError."""
    code = code.strip()
    url = f"{settings.off_base_url}/api/v2/product/{code}"
    headers = {"User-Agent": settings.off_user_agent}
    params = {
        "fields": ",".join(
            [
                "code",
                "product_name",
                "brands",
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
    }

    try:
        with httpx.Client(headers=headers, timeout=settings.off_timeout_s) as client:
            resp = client.get(url, params=params)
    except httpx.TimeoutException as exc:
        raise OffUnavailableError(
            "Open Food Facts no respondió a tiempo. Intenta de nuevo más tarde."
        ) from exc
    except httpx.HTTPError as exc:
        raise OffUnavailableError(
            "No se pudo conectar con Open Food Facts. Intenta de nuevo más tarde."
        ) from exc

    if resp.status_code in (429, 500, 502, 503, 504):
        raise OffUnavailableError(
            f"Open Food Facts no está disponible ahora (HTTP {resp.status_code}). "
            "Intenta de nuevo más tarde."
        )
    if resp.status_code == 404:
        raise OffNotFoundError(f"No se encontró el código {code} en Open Food Facts.")
    if resp.status_code >= 400:
        raise OffUnavailableError(
            f"Error al consultar Open Food Facts (HTTP {resp.status_code})."
        )

    try:
        data = resp.json()
    except ValueError as exc:
        raise OffUnavailableError("Respuesta inválida de Open Food Facts.") from exc

    # status 0 = no encontrado (API v2); algunos wrappers usan "product" vacío.
    if data.get("status") == 0 or not data.get("product"):
        raise OffNotFoundError(f"No se encontró el código {code} en Open Food Facts.")

    p = data["product"]
    name = (p.get("product_name") or "").strip()
    if not name:
        raise OffNotFoundError(
            f"El código {code} existe en OFF pero no tiene nombre de producto."
        )

    ecoscore_score = p.get("ecoscore_score")
    if ecoscore_score is None:
        ecoscore_score = p.get("environmental_score_score")

    return OffProduct(
        barcode=str(p.get("code") or code),
        name=name,
        brand=(p.get("brands") or "").split(",")[0].strip() or None,
        ecoscore_score=(
            float(ecoscore_score) if isinstance(ecoscore_score, (int, float)) else None
        ),
        ecoscore_grade=_norm_grade(
            p.get("ecoscore_grade") or p.get("environmental_score_grade")
        ),
        nutriscore_grade=_norm_grade(p.get("nutriscore_grade")),
        labels=_as_list(p.get("labels_tags")),
        origins=_as_list(p.get("origins_tags")),
        packaging=_as_list(p.get("packaging_tags")),
        image_url=p.get("image_front_small_url") or None,
    )
