# LiquiVerde

Prueba técnica — asistente de compra que puntúa productos de supermercado por
sostenibilidad (económica, ambiental y social) y optimiza una lista de compras
dentro de un presupuesto.

> Este README está en construcción; se completa según el checklist de la §14 del
> `PLAN.md`. Por ahora documenta el backend y, sobre todo, el origen de los datos.

## Stack

- **Backend:** FastAPI + SQLModel + SQLite
- **Frontend:** React + Vite (pendiente)
- **Datos:** dataset semi-sintético derivado de [Open Food Facts](https://world.openfoodfacts.org) (OFF)

## Correr local

### Backend

```bash
cd backend
python -m venv .venv
# Windows:
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
# Linux/Mac:
# source .venv/bin/activate && pip install -r requirements.txt
# uvicorn app.main:app --reload --port 8000
```

- Docs interactivas: `http://127.0.0.1:8000/docs`
- Health: `GET /api/health`
- Categorías: `GET /api/categories`
- Productos: `GET /api/products?q=&category=&limit=20`, `GET /api/products/{id}`

En el primer arranque, si la tabla está vacía, se carga `backend/data/products_seed.json`.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Abre `http://localhost:5173`. Vite proxya `/api` al backend en el puerto 8000 (hay que tener el backend levantado).

## Datos: origen, precios y transparencia

Esto es importante leerlo antes de interpretar los números de la app.

### De dónde salen los productos

El catálogo se arma con `backend/scripts/build_dataset.py`, que consulta Open
Food Facts por categoría y guarda el resultado en `backend/data/products_seed.json`
(se commitea; la app no depende de OFF en runtime). El script es incremental:
reintenta ante los 503/429 de OFF y guarda lo que va bajando.

### Limpieza de datos de OFF

Las categorías de OFF son más amplias que nuestras presentaciones finas
(p. ej. `en:milks` mezcla leche natural con saborizadas/proteicas; `en:sugars`
puede traer bebidas “zero azúcar”). El script aplica un **filtro por
nombre/marca** antes de aceptar un producto:

| Categoría | Se excluye si el nombre/marca contiene… |
|---|---|
| `leche-1l` | chocolate, sabor, proteína, zero, kefir, avena, yogurt, polvo, mamá… |
| `azucar-1kg` | zero, coca, cola, bebida, gaseosa… |

Al re-correr el script, se **purga** el seed de productos que ya no pasan el
filtro y se vuelven a consultar esas categorías. Es una limpieza heurística:
sigue siendo posible que OFF traiga ruido residual.

Cada producto expone un campo **`source`** en la API:

| `source` | Qué significa |
|---|---|
| `"off"` | Producto real traído de Open Food Facts. Sus etiquetas, Eco-Score y Nutri-Score son los que OFF reporta. |
| `"manual"` | **Producto de ejemplo armado a mano**, usado solo como *fallback* cuando OFF no entrega suficientes productos en una categoría (para no dejar categorías vacías). |

### ⚠️ Los precios son sintéticos (todos)

**Ningún precio es real.** Open Food Facts no tiene precios, así que se generan
de forma determinística por categoría (rango realista por presentación, redondeado
a múltiplos de $10, con un pequeño premium para orgánico/comercio justo). Son
reproducibles —el mismo barcode siempre da el mismo precio— pero son **datos de
ejemplo**, no precios de góndola. La API lo marca con `price_is_synthetic: true`
en cada producto.

### ⚠️ Los productos `manual` usan marcas reales con datos ilustrativos

Los productos de `source: "manual"` usan nombres de marcas reales **solo para que
el ejemplo se vea verosímil**. Sus etiquetas (orgánico, comercio justo,
free-range…), Eco-Score y Nutri-Score son **inventados con fines de
demostración**:

> **No representan certificaciones, sellos ni puntajes reales de esas marcas.**
> No debe inferirse que un producto comercial tiene una certificación por aparecer
> así en este dataset de ejemplo.

El campo `source: "manual"` existe precisamente para que el frontend pueda
marcar esos productos como datos de ejemplo y distinguirlos de los de OFF.

## Score de sostenibilidad

Cada producto se puntúa al vuelo en tres dimensiones (0–100): **económico**
(precio por unidad, min-max dentro de la categoría), **ambiental** (Eco-Score de
OFF; si no hay, estimación por huella de CO₂ de la categoría) y **social**
(etiquetas + Nutri-Score). Los pesos por defecto son 40 / 35 / 25 y se pueden
pasar por query param (`w_eco`, `w_env`, `w_soc`).

### Manejo de datos faltantes (re-normalización)

El total **no** cuenta una dimensión faltante como 0: re-normaliza los pesos
sobre las dimensiones que sí tienen dato. Así, a un producto no se le castiga por
un dato que falta, solo por los datos que sí tiene.

La dimensión **social** merece una regla explícita, porque en Chile casi ningún
producto trae etiquetas ni Nutri-Score:

| Situación | Social (S) |
|---|---|
| Hay Nutri-Score (N) | `S = 0.4·L + 0.6·N` |
| No hay Nutri-Score pero sí etiquetas (`L > 0`) | `S = L` |
| **No hay Nutri-Score ni etiquetas (`L = 0`)** | **`S = None`** → la social no entra y el total se re-normaliza sobre económico y ambiental |

donde `L` es el puntaje por etiquetas (comercio justo, orgánico, origen Chile,
otras certificaciones), con tope 100.

> Importante: un `S = 0` solo ocurre cuando **hay dato** que lo justifica (p. ej.
> Nutri-Score `e` sin etiquetas). La ausencia total de dato social es `None`, no 0.

Cada score incluye además una **confianza** (0–1): la fracción de dimensiones que
vienen de dato real (económico con precio, ambiental sin estimación, social con
Nutri-Score). Sirve para mostrar en la UI "dato completo / parcial".

### Limitación conocida de la re-normalización

Como una dimensión faltante no cuenta como 0 sino que se re-normaliza, un producto
con un Nutri-Score **regular** puede terminar con un total un poco **más bajo** que
uno sin ningún dato social. Ejemplo real del dataset (arroz Banquete):

- Con Nutri-Score `b` (S = 45): total ≈ **51.9**
- Sin dato social (S = None, re-normalizado sobre económico + ambiental): total ≈ **54.2**

Es un trade-off aceptado de re-normalizar en vez de castigar con 0: el producto sin
dato "se beneficia" de no arrastrar una social mediocre. Para eso está el campo de
**confianza**, que en el primer caso es 1.0 (dato completo) y en el segundo 0.67
(parcial): el total hay que leerlo junto con la confianza, no solo.

## Regenerar el dataset

```bash
cd backend
.\.venv\Scripts\python.exe -m scripts.build_dataset            # incremental
.\.venv\Scripts\python.exe -m scripts.build_dataset --dry-run  # solo reporta
.\.venv\Scripts\python.exe -m scripts.build_dataset --force    # re-baja todo
```
