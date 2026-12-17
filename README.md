# LiquiVerde

**Demo en vivo:** [https://liquiverde-grupo-lagos.onrender.com/](https://liquiverde-grupo-lagos.onrender.com/)

> En el plan gratis de Render el servicio se duerme tras unos minutos sin uso; la primera carga puede tardar cerca de un minuto.

Asistente de compra sustentable: puntúa productos de supermercado en tres
dimensiones (económica, ambiental y social) y arma una lista óptima dentro de un
presupuesto, mostrando el **frente de Pareto** entre costo y sostenibilidad.

Prueba técnica — Grupo Lagos (Software Engineer I).

## Stack

| Capa | Tecnología |
|---|---|
| Backend | FastAPI + SQLModel + SQLite |
| Frontend | React + TypeScript + Vite + Mantine + Recharts |
| Datos | Dataset semi-sintético a partir de [Open Food Facts](https://world.openfoodfacts.org) (OFF) |

---

## Funcionalidades

### Pestaña **Productos**

- Buscar por nombre o marca y filtrar por categoría.
- Ver score total, confianza y desglose (económico / ambiental / social).
- Badge **Dato de ejemplo** en productos manuales.
- Consultar **código de barras**: primero en el catálogo local; si no está, se
  consulta Open Food Facts en vivo (sin precio → score económico N/A). Si OFF
  no responde, se muestra un error claro (502).
- Al hacer clic en un producto: desglose del score y sustitutos sugeridos.

### Pestaña **Mi lista**

- Armar una lista eligiendo categorías y cantidades, más un presupuesto.
- Optimizar: canasta **más barata** y **recomendada** (máx. sostenibilidad
  dentro del presupuesto), cada una con ahorro e impacto de CO₂.
- Gráfico del frente de Pareto (costo vs. sostenibilidad).

### Capturas

<!-- Agrega aquí las capturas en docs/, por ejemplo:

![Búsqueda de productos](docs/productos.png)
![Optimización de lista](docs/lista.png)

-->

---

## Cómo correr local

Se necesitan **dos terminales**: backend (puerto 8000) y frontend (puerto 5173).

### Requisitos

- Python 3.11+ (probado con 3.13)
- Node.js 18+ y npm

### 1. Backend

```bash
cd backend
python -m venv .venv
```

**Windows (PowerShell):**

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

**Linux / macOS:**

```bash
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Comprueba que responde:

- Health: [http://127.0.0.1:8000/api/health](http://127.0.0.1:8000/api/health)
- Docs interactivas: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

En el **primer arranque**, si la base está vacía, se carga
`backend/data/products_seed.json` (128 productos). Si regeneras el seed y
quieres forzar la recarga, borra el archivo SQLite (`backend/liquiverde.db`) y
reinicia uvicorn.

### 2. Frontend

En **otra terminal**, con el backend ya levantado:

```bash
cd frontend
npm install
npm run dev
```

Abre [http://localhost:5173](http://localhost:5173).

Vite proxya `/api` → `http://127.0.0.1:8000`, así que no hace falta configurar
CORS a mano en desarrollo (igual el backend lo tiene habilitado para ese origen).

### 3. Con Docker Compose (local, dos contenedores)

Requisito: [Docker Desktop](https://www.docker.com/products/docker-desktop/) (o Docker Engine + Compose).

Desde la raíz del repo:

```bash
docker compose up --build
```

La app queda en [http://localhost:8080](http://localhost:8080).

- **frontend**: build de Vite servido con nginx; `/api` se proxea al backend (sin CORS).
- **backend**: uvicorn + seed al primer arranque.
- **SQLite**: volumen Docker `sqlite_data` (persiste entre reinicios).

Para bajarlo: `Ctrl+C` o `docker compose down`.  
Para borrar también la base: `docker compose down -v`.

> El `Dockerfile` de la **raíz** es para el deploy en un solo servicio (Render).
> Compose sigue usando `backend/Dockerfile` y `frontend/Dockerfile`.

### 4. Tests del backend

Hay **63 tests** que cubren:

- **scoring**: min-max económico, cascada ambiental, social con/sin
  Nutri-Score, re-normalización de pesos, pesos inválidos
- **knapsack**: frente vs. fuerza bruta, no-dominancia, presupuesto
  insuficiente, redondeo ceil del costo
- **savings**: mediana par/impar, ahorro negativo, factor CO₂
- **substitution**: misma categoría, filtro Nutri-Score, etiquetas
- **api**: health, productos con score, optimize happy path y 422s,
  sustitutos, barcode (local / OFF / 404 / 502)

```bash
cd backend
.\.venv\Scripts\python.exe -m pytest -q   # Windows
# o: pytest -q
```

---

## Variables de entorno

Copia `.env.example` a `backend/.env` (o a la raíz desde donde corres uvicorn) si
quieres sobreescribir los defaults. **No se necesitan API keys**: Open Food Facts
es abierta.

| Variable | Default | Para qué sirve |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./liquiverde.db` | Ruta de la base SQLite |
| `OFF_BASE_URL` | `https://world.openfoodfacts.org` | Base de la API de OFF (dataset offline + lookup por código de barras) |
| `OFF_USER_AGENT` | `LiquiVerde/0.1 (tu-email@ejemplo.com)` | OFF pide un User-Agent identificable; reemplaza el email |
| `OFF_TIMEOUT_S` | `5` | Timeout de requests a OFF (segundos) |
| `CORS_ORIGINS` | `http://localhost:5173` | Orígenes permitidos (separados por coma) |
| `KNAPSACK_STEP_CLP` | `10` | Discretización del presupuesto en la mochila (CLP) |
| `KNAPSACK_EXPLORE_FACTOR` | `1.25` | El frente se calcula hasta presupuesto × este factor |

---

## Datos: origen, precios y transparencia

### De dónde salen los productos

El catálogo se arma **offline** con `backend/scripts/build_dataset.py`, que
consulta OFF por categoría y guarda el resultado en
`backend/data/products_seed.json` (se versiona en el repo). En runtime la app
usa ese seed; el lookup por código de barras es la única llamada opcional a OFF.

El script es incremental: respeta rate limits (pausa ~8 s entre categorías),
reintenta ante 503/429 con backoff, y guarda tras cada categoría.

### Limpieza de datos de OFF

Las categorías de OFF son más amplias que nuestras presentaciones finas
(p. ej. `en:milks` mezcla leche natural con saborizadas; `en:sugars` puede
traer bebidas “zero azúcar”). El script aplica un **filtro por nombre/marca**:

| Categoría | Se excluye si el nombre/marca contiene… |
|---|---|
| `leche-1l` | chocolate, sabor, proteína, zero, kefir, avena, yogurt, polvo, mamá… |
| `azucar-1kg` | zero, coca, cola, bebida, gaseosa… |

Al re-correr, se **purga** el seed de productos que ya no pasan el filtro y se
vuelven a consultar esas categorías. Es heurístico: puede quedar ruido residual.

### Campo `source`

| `source` | Significado |
|---|---|
| `"off"` | Producto real de Open Food Facts (etiquetas / Eco-Score / Nutri-Score de OFF). |
| `"manual"` | **Producto de ejemplo** armado a mano, fallback si OFF no alcanza el mínimo por categoría. |

### ⚠️ Los precios son sintéticos (todos)

Open Food Facts no tiene precios. Se generan de forma **determinística** por
categoría (rango realista, múltiplos de $10, premium ×1.15 si hay orgánico /
comercio justo). Reproducibles, pero **no son precios de góndola**. La API los
marca con `price_is_synthetic: true`.

Los productos encontrados solo por barcode en OFF **no tienen precio**: el score
económico queda N/A y el total se re-normaliza sobre ambiental y social.

### ⚠️ Los productos `manual` usan marcas reales con datos ilustrativos

Los nombres de marca son solo para verosimilitud. Sus etiquetas, Eco-Score y
Nutri-Score son **inventados con fines de demostración**:

> **No representan certificaciones ni puntajes reales de esas marcas.**

El frontend muestra el badge **Dato de ejemplo** cuando `source === "manual"`.

### Imágenes de productos

Las miniaturas se **descargan al repo** (`backend/data/images/`) al armar el
dataset. El seed guarda rutas locales (`/api/images/...`) y el backend las
sirve: la UI **no depende** de `images.openfoodfacts.org` en runtime. Si una
imagen no se pudo bajar o falla al cargar, se muestra un placeholder (hoja).

```bash
# Solo miniaturas faltantes (reintentable si OFF está lento):
.\.venv\Scripts\python.exe -m scripts.build_dataset --images-only
```

Crédito: las fotos de producto provienen de
[Open Food Facts](https://world.openfoodfacts.org) y se usan bajo licencia
[Creative Commons Attribution-ShareAlike (CC BY-SA)](https://creativecommons.org/licenses/by-sa/4.0/).

### Regenerar el dataset

```bash
cd backend
.\.venv\Scripts\python.exe -m scripts.build_dataset            # incremental (+ imágenes)
.\.venv\Scripts\python.exe -m scripts.build_dataset --dry-run  # solo reporta
.\.venv\Scripts\python.exe -m scripts.build_dataset --force    # re-baja todo
.\.venv\Scripts\python.exe -m scripts.build_dataset --images-only  # solo miniaturas
```

Después de regenerar, borra `liquiverde.db` y reinicia el backend para reseedear.

### Decisión de modelado: categorías por presentación

Las categorías son **finas** (ej. “Leche 1 L”, no “Lácteos”). Así todas las
alternativas de un ítem de la lista son comparables y “1 unidad” significa lo
mismo. Es una decisión consciente de modelado.

---

## Algoritmos

Los algoritmos viven en `backend/app/algorithms/` como funciones **puras**
(sin DB ni FastAPI). La I/O queda en `services/` y `api/`.

### 1. Score de sostenibilidad

Tres dimensiones en escala 0–100. Pesos por defecto: **40 / 35 / 25**
(económico / ambiental / social). Se pueden pasar como `w_eco`, `w_env`, `w_soc`
(se normalizan; negativos o todos 0 → 422).

#### Económico (E)

Precio por unidad de medida, min-max **solo dentro de la categoría**:

```
u(p) = price_clp / net_amount
E(p) = 100 × (u_max − u(p)) / (u_max − u_min)
```

El más barato por unidad = 100, el más caro = 0. Si hay un solo producto (o
rango nulo) → E = 50. Sin precio → E = `None`.

#### Ambiental (A) — en cascada

1. Si hay `ecoscore_score` → A = clamp(score, 0, 100) *(dato real)*
2. Si hay `ecoscore_grade` → a=90, b=70, c=50, d=30, e=10 *(dato real)*
3. Si no: fallback por huella de la categoría  
   `A = 100 × (1 − min(co2_per_kg / 10, 1)) − 10` si el packaging tiene plástico  
   *(marcado como estimado)*

#### Social (S)

```
L = min(suma de etiquetas, 100)
    comercio justo +40, orgánico +30, origen Chile +20, otras cert. +20
N = Nutri-Score  a=100 … e=0   (o ausente)
```

| Situación | Social |
|---|---|
| Hay Nutri-Score | `S = 0.4·L + 0.6·N` |
| Sin Nutri-Score, `L > 0` | `S = L` |
| Sin Nutri-Score ni etiquetas (`L = 0`) | `S = None` (dato faltante) |

Un `S = 0` solo ocurre cuando **hay dato** (ej. Nutri-Score `e`). La ausencia
total de dato social es `None`, no 0.

#### Total y re-normalización

```
T = Σ (w_d · X_d) / Σ w_d    sobre las dimensiones presentes
```

Una dimensión `None` **no cuenta como 0**: se re-normalizan los pesos. Así no se
castiga por un dato que falta.

**Confianza** (0–1) = fracción de dimensiones con dato real (E con precio, A sin
fallback, S con Nutri-Score). En la UI: “dato completo / parcial”.

**Limitación:** un producto con Nutri-Score regular puede quedar con total un
poco más bajo que uno sin dato social (ej. ~51.9 vs ~54.2). Es un trade-off
aceptado; por eso el total se lee junto con la confianza.

### 2. Mochila de Pareto (MCKP bi-objetivo)

La lista tiene **G ítems**. Por cada uno hay que elegir **exactamente un**
producto de su categoría.

- Costo del ítem: `precio × cantidad`
- Valor: `cantidad × sust(p)`, donde `sust` combina **solo** ambiental y social
  (el precio no entra: ya es el otro objetivo)

Objetivos: **minimizar costo** y **maximizar sostenibilidad**.

#### La DP

Se discretiza el presupuesto en pasos Δ = $10 (ceil si un precio no es múltiplo,
para nunca subestimar el costo):

```
dp[g][b] = máxima sostenibilidad con un producto de cada uno de los primeros g
           grupos, gastando como máximo b·Δ
```

`dp[G][b]` es no decreciente en b. El punto `(b, dp[G][b])` es **Pareto-óptimo**
si y solo si el valor **sube estrictamente** respecto de `b−1`. Como la DP es
exacta, el frente es exacto (ε-restricción sobre todos los ε a la vez).

Se exploran canastas hasta presupuesto × 1.25 para mostrar “con $X más, la
sostenibilidad sube Y”.

#### Ejemplo chico (2 grupos × 2 alternativas)

Δ = $500 para que la tabla sea legible. Presupuesto = **$3.500**.

| Grupo | Alternativa | costo | pasos | valor |
|---|---|---|---|---|
| Leche | barata | $1.000 | 2 | 20 |
| | verde | $1.500 | 3 | 50 |
| Arroz | barato | $1.500 | 3 | 30 |
| | verde | $2.000 | 4 | 70 |

Tras la DP, el frente (donde el valor sube) es:

| Canasta | costo | sostenibilidad |
|---|---|---|
| leche barata + arroz barato | $2.500 | 50 *(más barata)* |
| leche barata + arroz verde | $3.000 | 90 |
| leche verde + arroz verde | $3.500 | 120 *(recomendada)* |

La canasta “leche verde + arroz barato” ($3.000, valor 80) **queda dominada**
por la de valor 90 al mismo costo y no aparece en el frente.

El endpoint devuelve `recommended` (máx. sostenibilidad ≤ presupuesto) y
`cheapest` (primer punto del frente), cada una con su propio ahorro e impacto
(mismo baseline) para mostrar el trade-off.

### 3. Ahorro e impacto

**Ahorro** (por canasta):

```
baseline   = Σ mediana(precio de la categoría) × cantidad
optimized  = costo de la canasta
ahorro     = baseline − optimized   (puede ser negativo)
```

**Impacto CO₂** (aproximación documentada):

```
co2 = co2_per_kg_categoría × kg_netos × cantidad × factor_A
factor_A = 1.2 − 0.4 × (A / 100)     # A alto → menor huella (0.8–1.2)
```

Baseline usa la mediana de A de la categoría; optimizado, el A del producto
elegido. El `factor_A` es una aproximación: la huella real por producto no está
disponible para todos.

### 4. Sustitución

Dado un producto p, candidatos de la **misma categoría**:

1. Nutri-Score de p' no peor que el de p (si ambos lo tienen)
2. `total(p') > total(p)`
3. Orden por Δtotal descendente

Etiquetas explicativas según precio y sostenibilidad (ambiental+social):
“Más barato y más sustentable”, “Más sustentable” o “Más barato”.

---

## Endpoints principales

Base: `/api`. Docs: `/docs`.

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/health` | `{ "status": "ok" }` |
| `GET` | `/categories` | Categorías con conteo de productos |
| `GET` | `/products?q=&category=&limit=` | Búsqueda local (nombre/marca); score incluido. Coincidencias por nombre antes que por marca |
| `GET` | `/products/{id}` | Detalle + score |
| `GET` | `/products/barcode/{code}` | Local primero; si no, OFF en vivo (sin precio). 404 si no existe; 502 si OFF falla |
| `GET` | `/products/{id}/substitutes?limit=` | Sustitutos rankeados |
| `POST` | `/lists/optimize` | Mochila de Pareto + ahorro + impacto |

Pesos opcionales en productos/sustitutos/barcode: query `w_eco`, `w_env`, `w_soc`.

### Ejemplo `POST /lists/optimize`

```json
{
  "budget": 25000,
  "items": [
    { "category": "leche-1l", "quantity": 4 },
    { "category": "arroz-1kg", "quantity": 1 },
    { "category": "fideos-400g", "quantity": 2 },
    { "category": "aceite-1l", "quantity": 1 }
  ],
  "weights": { "eco": 0.40, "env": 0.35, "soc": 0.25 }
}
```

Respuesta: `recommended` y `cheapest` (cada una con `items`, `savings`,
`impact`) y `frontier` (puntos submuestreados para el gráfico).

Errores frecuentes → **422**: categoría inexistente, lista vacía, pesos
inválidos, presupuesto insuficiente (incluye `min_cost_required` en el body).
Barcode: **404** si no está en local ni en OFF; **502** si OFF está caído o
timeout.

---

## Limitaciones conocidas

- **Precios sintéticos**: no son precios de góndola; sirven para comparar
  dentro del modelo.
- **Productos manuales**: marcas reales con etiquetas/scores ilustrativos
  (marcados en la UI).
- **Ruido residual de OFF**: el filtro por keywords es heurístico.
- **Re-normalización social**: un Nutri-Score mediocre puede bajar el total
  respecto de “sin dato”; la confianza mitiga la lectura.
- **CO₂ aproximado**: `factor_A` y `co2_per_kg` por categoría, no por producto.
- **Categorías fijas**: no hay búsqueda libre de nuevas categorías en runtime.
- **Barcode sin precio**: un producto solo encontrado en OFF no tiene precio
  local; el score económico queda N/A.

## Deploy (Render)

La app se despliega como **un solo servicio** Web en [Render](https://render.com):

- El `Dockerfile` de la raíz hace el build de Vite, copia el `dist` a `static/`
  y arranca uvicorn sirviendo **API (`/api`) + frontend**.
- uvicorn escucha en `0.0.0.0` y el puerto `$PORT` (lo define Render).
- Al arrancar se crea la DB SQLite y se carga el seed (en el plan gratis el
  disco **no es persistente**: cada cold start reseedea).

**URL:** [https://liquiverde-grupo-lagos.onrender.com/](https://liquiverde-grupo-lagos.onrender.com/)

### Nota sobre el plan gratis

En el plan free de Render el servicio **se duerme** tras unos minutos sin uso.
La primera carga después de eso puede tardar **cerca de un minuto** (cold start).
Las siguientes, mientras esté despierto, son normales.

### Variables útiles en Render

| Variable | Valor sugerido |
|---|---|
| `OFF_USER_AGENT` | `LiquiVerde/0.1 (tu-email@ejemplo.com)` |
| `CORS_ORIGINS` | la URL pública de Render (por si acaso; el front y la API van en el mismo origen) |

---

## Mejoras futuras

- Sliders de pesos en el frontend
- Ítems opcionales en la mochila (“saltar” un grupo)
- Validar rangos de precio contra Lider/Jumbo/Unimarc
- Ampliar filtros de limpieza por categoría

---

## Uso de IA

Desarrollé este proyecto con apoyo de dos herramientas de IA, usando cada una para algo distinto:

- **Claude (chat):** para planificar y tomar decisiones de diseño. Partí compartiendo el enunciado y mi idea inicial de stack, revisamos opciones para el score de sostenibilidad y la mochila multi-objetivo, y elegí el enfoque de frente de Pareto, la mediana de la categoría como baseline de ahorro y un dataset semi-sintético a partir de Open Food Facts. Con esas decisiones armamos el `PLAN.md`.
- **Cursor (modo agente):** para implementar el código siguiendo el `PLAN.md`, avanzando por pasos. Después de cada paso corrí el backend, los tests y el frontend en mi computador antes de seguir.

Las decisiones de diseño las tomé yo, y revisé y probé cada resultado. Varias correcciones salieron de esa revisión:

- **Score social:** al revisar los resultados del arroz vi que los productos sin Nutri-Score ni etiquetas quedaban con social = 0, castigándolos por un dato faltante. Cambié la regla para que esa dimensión quede sin dato y se re-normalicen los pesos.
- **Redondeo en la mochila:** pregunté qué pasaba con precios que no fueran múltiplos de $10 y encontramos que el costo se redondeaba hacia abajo. Se cambió a redondeo hacia arriba para nunca pasarse del presupuesto.
- **Ahorro por canasta:** el ahorro de la canasta recomendada daba solo 3,9% porque gasta casi todo el presupuesto, así que pedí mostrar el ahorro de la más barata y de la recomendada para que se vea el trade-off.
- **Limpieza de datos:** probando la app vi una Coca-Cola Zero en la categoría de azúcar y leches de chocolate en la canasta de leche. Agregamos un filtro de exclusión en el script del dataset.
- **Transparencia de datos:** pedí marcar los productos armados a mano (`source: manual`) y aclarar que sus etiquetas y puntajes son de ejemplo, para no atribuir certificaciones falsas a marcas reales.

También verifiqué a mano algunos cálculos del score y el ejemplo de la DP de la mochila.
