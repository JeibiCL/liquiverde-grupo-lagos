# PLAN.md — LiquiVerde

Guía de implementación para la prueba técnica de Grupo Lagos (Software Engineer I).
Plazo: viernes 18-12 a las 10:00.

**Principio general:** que lo principal funcione bien antes de agregar pantallas o features. El front se queda chico.

---

## 0. Decisiones tomadas

| Tema | Decisión |
|---|---|
| Stack | FastAPI + SQLModel + SQLite · React + Vite · Docker Compose (bonus) |
| Datos | Dataset semi-sintético: productos reales de Open Food Facts (OFF) con precios generados dentro de rangos realistas por categoría |
| Score | 3 dimensiones (económico, ambiental, social). Social = etiquetas + Nutri-Score |
| Pesos | Por defecto 40 / 35 / 25 (eco / amb / soc). El backend los recibe como parámetro. Sliders solo si sobra tiempo |
| Mochila | Elección múltiple (un producto por ítem de la lista) con **frente de Pareto exacto vía DP** (costo vs. sostenibilidad) |
| Ahorro | Baseline = **precio mediano de la categoría** × cantidad |
| Sustitución | Misma categoría, Nutri-Score no peor, rankeada por mejora de score total |
| Fuera de alcance | Mapa/rutas, historial de listas, auth, PWA |

---

## 1. Estructura del repo

```
liquiverde/
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI app, CORS, routers, seed al startup
│   │   ├── config.py               # Settings (pydantic-settings)
│   │   ├── db.py                   # engine SQLite + get_session
│   │   ├── categories.py           # catálogo de categorías (config estática)
│   │   ├── models.py               # SQLModel: Product
│   │   ├── schemas.py              # DTOs de request/response
│   │   ├── api/
│   │   │   ├── products.py
│   │   │   ├── lists.py
│   │   │   └── meta.py             # /health, /categories
│   │   ├── services/
│   │   │   ├── off_client.py       # cliente OFF (lookup por barcode, timeout, cache)
│   │   │   └── catalog.py          # carga productos + stats por categoría + scoring
│   │   └── algorithms/             # funciones PURAS (sin DB, sin FastAPI)
│   │       ├── scoring.py
│   │       ├── knapsack.py
│   │       ├── savings.py
│   │       └── substitution.py
│   ├── data/
│   │   └── products_seed.json      # dataset generado (se commitea)
│   ├── scripts/
│   │   └── build_dataset.py        # baja de OFF + genera precios → products_seed.json
│   ├── tests/
│   │   ├── test_scoring.py
│   │   ├── test_knapsack.py
│   │   ├── test_savings.py
│   │   ├── test_substitution.py
│   │   └── test_api.py
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── api.ts                  # fetch wrapper
│   │   ├── App.tsx                 # 2 tabs: Productos | Mi lista
│   │   ├── pages/
│   │   │   ├── ProductsPage.tsx    # búsqueda + barcode + detalle + sustitutos
│   │   │   └── ListPage.tsx        # armar lista + presupuesto + resultado
│   │   └── components/
│   │       ├── ScoreBadge.tsx
│   │       ├── ScoreBreakdown.tsx
│   │       ├── ParetoChart.tsx     # Recharts
│   │       └── SavingsCard.tsx
│   └── Dockerfile
├── docker-compose.yml
├── .env.example
├── PLAN.md
└── README.md
```

Regla: `algorithms/` recibe y devuelve dataclasses o dicts simples. Toda la I/O (DB, OFF, HTTP) queda en `services/` y `api/`.

---

## 2. Configuración (`.env.example`)

```
DATABASE_URL=sqlite:///./liquiverde.db
OFF_BASE_URL=https://world.openfoodfacts.org
OFF_USER_AGENT=LiquiVerde/0.1 (tu-email@ejemplo.com)   # OFF pide User-Agent identificable
OFF_TIMEOUT_S=5
CORS_ORIGINS=http://localhost:5173
KNAPSACK_STEP_CLP=10          # discretización del presupuesto
KNAPSACK_EXPLORE_FACTOR=1.25  # el frente se calcula hasta presupuesto × 1.25
```

No se necesitan API keys (OFF es abierta).

---

## 3. Categorías (`categories.py`)

Las categorías son **finas y por presentación** (ej. "Leche entera 1 L", no "Lácteos"). Así todas las alternativas de un grupo son comparables, y "1 unidad" significa lo mismo para todas. Esta es una decisión de modelado que hay que explicar en el README.

```python
@dataclass(frozen=True)
class Category:
    slug: str               # "leche-1l"
    name: str               # "Leche 1 L"
    off_tags: list[str]     # ["en:milks"] para la búsqueda en OFF
    price_min: int          # CLP
    price_max: int          # CLP
    net_amount: float       # 1.0
    net_unit: str           # "kg" | "l" | "unit"
    co2_per_kg: float       # fallback kg CO2e/kg (promedios tipo Agribalyse)
```

Propuesta inicial (12–15 categorías). **Los rangos son aproximados y hay que validarlos** contra Lider/Jumbo/Unimarc:

| slug | Presentación | Rango CLP aprox. |
|---|---|---|
| leche-1l | Leche 1 L | 990 – 1.490 |
| arroz-1kg | Arroz 1 kg | 1.190 – 2.290 |
| fideos-400g | Fideos 400 g | 690 – 1.490 |
| aceite-1l | Aceite 1 L | 2.190 – 4.490 |
| azucar-1kg | Azúcar 1 kg | 1.090 – 1.690 |
| lentejas-1kg | Lentejas 1 kg | 1.990 – 3.490 |
| atun-lata | Atún lata ~160 g | 1.290 – 2.490 |
| cafe-170g | Café instantáneo ~170 g | 3.990 – 7.990 |
| yogurt-1l | Yogurt 1 L | 1.490 – 2.990 |
| cereal-500g | Cereal ~500 g | 2.290 – 4.990 |
| galletas | Galletas paquete | 590 – 1.790 |
| mantequilla-250g | Mantequilla 250 g | 2.290 – 3.990 |
| huevos-12 | Huevos x12 | 2.990 – 4.990 |
| jugo-1l | Jugo/néctar 1 L | 890 – 2.290 |

---

## 4. Modelo de datos

Hay una sola tabla. Los scores **se calculan al vuelo**, porque son unos 120 productos y los pesos son un parámetro del request. Así nunca hay scores desactualizados.

```python
class Product(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    barcode: str | None = Field(index=True, unique=True)
    name: str
    brand: str | None
    category: str = Field(index=True)      # slug de categories.py
    price_clp: int                         # múltiplo de 10
    net_amount: float                      # de la categoría o parseado de OFF
    net_unit: str                          # "kg" | "l" | "unit"
    ecoscore_score: float | None           # 0–100 (OFF)
    ecoscore_grade: str | None             # a–e
    nutriscore_grade: str | None           # a–e
    labels: list[str] = Field(sa_column=Column(JSON))     # ["en:organic", "en:fair-trade"]
    origins: list[str] = Field(sa_column=Column(JSON))    # ["en:chile"]
    packaging: list[str] = Field(sa_column=Column(JSON))  # ["en:plastic"]
    image_url: str | None
    source: str = "off"                    # "off" | "manual"
```

Seed: en el startup, si la tabla está vacía, se carga `data/products_seed.json`.

---

## 5. Endpoints

Base: `/api`. Los pesos opcionales van como query params `w_eco`, `w_env` y `w_soc` (se normalizan para que sumen 1; si alguno es negativo o todos son 0 → 422).

| Método | Ruta | Qué hace |
|---|---|---|
| GET | `/health` | `{status: "ok"}` |
| GET | `/categories` | lista de categorías (slug, nombre, n° productos) |
| GET | `/products?q=&category=&limit=20` | búsqueda local por nombre/marca, con score |
| GET | `/products/{id}` | detalle + desglose del score + sustitutos (top 3) |
| GET | `/products/barcode/{code}` | 1) busca en la DB local; 2) si no está, consulta OFF y devuelve un análisis **sin precio** (score económico = N/A); 404 si no existe en ninguno |
| GET | `/products/{id}/substitutes?limit=5` | sustitutos rankeados |
| POST | `/lists/optimize` | mochila de Pareto + ahorro + impacto |

### `POST /lists/optimize`

Request:
```json
{
  "budget": 25000,
  "items": [
    { "category": "leche-1l", "quantity": 4 },
    { "category": "arroz-1kg", "quantity": 1 }
  ],
  "weights": { "eco": 0.40, "env": 0.35, "soc": 0.25 }
}
```

Response:
```json
{
  "recommended": {
    "items": [{ "category": "...", "product": {...}, "quantity": 4, "subtotal": 4760, "sustainability": 72.5 }],
    "total_cost": 23890,
    "sustainability_avg": 68.2
  },
  "cheapest": { ... },                       // punto más barato del frente
  "frontier": [ { "cost": 18450, "sustainability_avg": 51.0, "within_budget": true }, ... ],
  "savings": { "baseline_cost": 26100, "optimized_cost": 23890, "amount": 2210, "pct": 8.5 },
  "impact":  { "baseline_co2_kg": 12.4, "optimized_co2_kg": 10.1, "reduction_kg": 2.3, "pct": 18.5 }
}
```

Errores:
- Categoría inexistente → 422
- Presupuesto insuficiente incluso para la opción más barata → **422 con `min_cost_required`** en el body
- OFF caído o con timeout (solo en lo de barcode) → 502 con mensaje claro, sin romper el resto

---

## 6. Score de sostenibilidad (`algorithms/scoring.py`)

Las tres dimensiones van en escala 0–100. Una dimensión puede quedar como `None` si falta el dato.

### 6.1 Económico (E)

Precio por unidad de medida, comparado **solo dentro de su categoría**:

```
u(p)  = price_clp / net_amount                       # CLP por kg, L o unidad
E(p)  = 100 × (u_max − u(p)) / (u_max − u_min)        # min-max dentro de la categoría
        si u_max == u_min (o hay 1 producto) → E = 50
```

El más barato por unidad obtiene 100 y el más caro 0. Para productos de OFF sin precio, E = None.

### 6.2 Ambiental (A)

En cascada, según el dato disponible:

1. Si hay `ecoscore_score` → `A = clamp(ecoscore_score, 0, 100)` (dato real)
2. Si hay `ecoscore_grade` → a=90, b=70, c=50, d=30, e=10 (dato real)
3. Si no hay ninguno, fallback estimado:
   ```
   A = 100 × (1 − min(co2_per_kg_categoria / CO2_REF, 1)) − penal_packaging
   CO2_REF = 10 kg CO2e/kg
   penal_packaging = 10 si "plastic" está en packaging, si no 0
   A = clamp(A, 0, 100)                                   # marcado como "estimado"
   ```

> ⚠️ OFF renombró Eco-Score a **Green-Score**. En el script del dataset hay que revisar si los campos vienen como `ecoscore_*` o `environmental_score_*` y leer ambos.

### 6.3 Social (S)

```
L (etiquetas, tope 100):
  comercio justo (en:fair-trade, en:fairtrade-international…)   +40
  orgánico (en:organic, en:eu-organic…)                          +30
  origen Chile (en:chile en origins)                             +20
  otras certificaciones (rainforest-alliance, utz…)              +20
  L = min(suma, 100)                     # sin etiquetas → 0 (es un dato válido, no faltante)

N (Nutri-Score):  a=100, b=75, c=50, d=25, e=0   |  None si no hay

S = 0.4·L + 0.6·N      si hay N
S = L                  si no hay N
```

N pesa más porque casi todos los productos chilenos tienen L = 0. Si N pesara poco, S quedaría plano.

### 6.4 Total

```
pesos por defecto: w_eco = 0.40, w_env = 0.35, w_soc = 0.25

T = Σ_{d ∈ disponibles} w_d · X_d  /  Σ_{d ∈ disponibles} w_d
```

Si falta una dimensión, se re-normalizan los pesos sobre las que sí están (no cuenta como 0).

**Confianza** = fracción de dimensiones que vienen de dato real (E con precio, A sin fallback, S con Nutri-Score). Se muestra en la UI como "dato completo / parcial".

### 6.5 Salida

```python
@dataclass
class ScoreResult:
    economic: float | None
    environmental: float | None
    environmental_estimated: bool
    social: float | None
    total: float
    confidence: float        # 0–1
```

---

## 7. Mochila de Pareto (`algorithms/knapsack.py`)

### 7.1 El problema

- La lista tiene **G ítems** (grupos). El ítem g pide `q_g` unidades de una categoría.
- Para cada grupo hay que elegir **exactamente un producto** p de su categoría.
- Costo del ítem: `c(g,p) = price(p) × q_g`
- Valor de sostenibilidad: `v(g,p) = q_g × sust(p)`, donde

```
sust(p) = (w_env·A + w_soc·S) / (w_env + w_soc)
```

  El precio **no** entra en el valor, porque ya es el otro objetivo. Meterlo ahí sería contarlo dos veces.

- Objetivos: **minimizar Σ costo** y **maximizar Σ valor**.

Esto es una **mochila de elección múltiple (MCKP)** con dos objetivos.

### 7.2 La DP

Se discretiza el presupuesto en pasos de Δ = $10. Como los precios del dataset son múltiplos de 10, no hay error de redondeo.

```
B = floor(budget × EXPLORE_FACTOR / Δ)         # se explora un poco más allá del presupuesto
c'(g,p) = price(p) × q_g / Δ                   # costo en "pasos"

dp[0][b] = 0                       para todo b ∈ [0, B]
dp[g][b] = max_{p ∈ grupo g, c'(g,p) ≤ b} ( dp[g−1][b − c'(g,p)] + v(g,p) )
           (−∞ si ningún p cabe)
choice[g][b] = el p que logró el máximo        # para reconstruir
```

**Significado:** `dp[G][b]` = la máxima sostenibilidad posible gastando **como máximo** b·Δ pesos.

Implementación: con numpy, vectorizando por alternativa. Para cada p del grupo, `cand = shift(dp_prev, c') + v`, y luego `dp_g = max(dp_g, cand)`.

### 7.3 Por qué esto da el frente de Pareto

`dp[G][b]` es no decreciente en b. Se recorre b de 0 a B:

```
el punto (b, dp[G][b]) es Pareto-óptimo  ⇔  dp[G][b] > dp[G][b−1]
```

- Si el valor sube en b, ninguna solución más barata alcanza ese valor (si existiera, `dp[G][b−1]` ya lo tendría). Entonces **no está dominada**.
- Si no sube, gastar más no mejora nada: es un punto dominado.

En otras palabras, es el **método ε-restricción** (maximizar sostenibilidad sujeto a costo ≤ ε) aplicado a **todos** los ε posibles de una vez. Como la DP es exacta, el frente es **exacto**, no una aproximación heurística.

Para cada punto del frente se reconstruye la canasta con backtracking sobre `choice` (G pasos) y se reporta el **costo real**, que puede ser menor que b·Δ.

### 7.4 Qué se devuelve

- `frontier`: los puntos del frente, submuestreados a unos 30 para el gráfico, cada uno con `within_budget = cost ≤ budget`
- `recommended`: el punto de **máxima sostenibilidad con costo ≤ presupuesto**
- `cheapest`: el primer punto factible del frente (la canasta más barata)

Los puntos sobre el presupuesto (hasta ×1.25) son los que permiten decir "con $X más, la sostenibilidad sube Y puntos".

### 7.5 Complejidad

- Tiempo: O(G · B · k), con k = alternativas por grupo. Con G=20, B=3.125 (presupuesto $25.000 × 1.25 / 10) y k=10, son ~600k operaciones vectorizadas: instantáneo.
- Memoria: O(G · B) para `choice`.
- Es pseudo-polinomial (depende del presupuesto, no solo del input). Por eso se discretiza en Δ.

### 7.6 Casos borde

- Lista vacía → 422
- Categoría sin productos → 422
- `dp[G][floor(budget/Δ)] = −∞` → 422 con `min_cost_required = Σ_g min_p c(g,p)`
- Todos los ítems son obligatorios en v1. Si sobra tiempo: ítems opcionales (opción "saltar" con costo 0 y bonus de cobertura).

---

## 8. Ahorro e impacto (`algorithms/savings.py`)

```
baseline_g      = mediana(price de la categoría) × q_g
baseline_total  = Σ_g baseline_g
optimized_total = Σ_g price(p_g) × q_g
ahorro          = baseline_total − optimized_total
ahorro_pct      = 100 × ahorro / baseline_total
```

El ahorro puede ser negativo si el punto recomendado prioriza sostenibilidad. Se muestra igual, porque es honesto, y el `cheapest` del frente siempre muestra el ahorro máximo posible.

**Impacto (CO₂):**
```
kg_netos(p)  = net_amount (si unidad es kg/l; para "unit" usar peso aproximado de la categoría)
co2(p)       = co2_per_kg_categoria × kg_netos × q_g × factor_A
factor_A     = 1.2 − 0.4 × (A / 100)        # A alto → menor huella (rango 0.8–1.2)

baseline_co2  = Σ_g co2 con A = mediana de A en la categoría
optimized_co2 = Σ_g co2 con A del producto elegido
```

El factor_A es una aproximación (la huella real por producto no está disponible para todos). Hay que documentarlo como tal en el README.

---

## 9. Sustitución (`algorithms/substitution.py`)

Input: producto p y pesos.

```
candidatos = { p' ∈ misma categoría, p' ≠ p }
filtro     = nutriscore(p') no peor que nutriscore(p)      (si ambos lo tienen)
             y T(p') > T(p)
orden      = Δ = T(p') − T(p), descendente
etiqueta   = "Más barato y más sustentable"   si price ≤ y sust ≥ (con al menos una estricta)
             "Más sustentable"                si sust mayor pero más caro
             "Más barato"                     si más barato pero sust menor
```

Se devuelve el top-k con `delta_total`, `delta_price` y la etiqueta como texto explicativo.

---

## 10. Script del dataset (`scripts/build_dataset.py`)

Se corre **una vez, offline**, y el JSON resultante se commitea. La app no depende de OFF para funcionar.

1. Para cada categoría de `categories.py`, consultar OFF:
   ```
   GET {OFF}/api/v2/search
       ?categories_tags_en=<tag>&countries_tags_en=chile
       &fields=code,product_name,brands,quantity,ecoscore_score,ecoscore_grade,
               environmental_score_score,environmental_score_grade,nutriscore_grade,
               labels_tags,origins_tags,packaging_tags,image_front_small_url
       &page_size=50
   ```
   - Header `User-Agent` con `OFF_USER_AGENT`
   - **Rate limit**: la búsqueda de OFF es muy restrictiva, así que hay que dormir unos 6–7 s entre requests
   - Verificar los nombres exactos de los params en la primera corrida
2. Filtrar: que tenga nombre y que `quantity` sea compatible con la presentación de la categoría (o se acepta y se usa `net_amount` de la categoría).
3. Quedarse con hasta 8–10 productos por categoría.
4. **Precio semi-sintético, determinístico**:
   ```python
   rng = random.Random(int(sha256(barcode).hexdigest(), 16))
   base = rng.uniform(cat.price_min, cat.price_max)
   if es_organico or es_comercio_justo: base *= 1.15     # premium realista
   price = int(round(min(base, cat.price_max * 1.15) / 10) * 10)
   ```
   Así el dataset es reproducible y los precios terminan en 0, como en Chile.
5. Si una categoría queda con menos de 4 productos, completar con `data/manual_products.json` (`source: "manual"`).
6. Escribir `data/products_seed.json` e imprimir un resumen por categoría (n° de productos, % con Eco-Score y % con Nutri-Score). Ese resumen sirve para el README.

---

## 11. Frontend (mínimo)

**Dos tabs y nada más:**

**Productos**
- Input de búsqueda (nombre/marca) + filtro de categoría + input de código de barras
- Lista de resultados: nombre, marca, precio y `ScoreBadge` (total con color)
- Al hacer clic en un producto: panel con `ScoreBreakdown` (3 barras + "estimado" o "dato completo") y los sustitutos

**Mi lista**
- Filas de categoría (select) + cantidad, más el presupuesto
- Botón **Optimizar**
- Resultado:
  - `SavingsCard`: ahorro en $ y %, CO₂ evitado
  - `ParetoChart`: costo (x) vs. sostenibilidad (y), línea vertical en el presupuesto, punto recomendado destacado
  - Tabla de la canasta recomendada (producto, cantidad, subtotal y sostenibilidad)
  - Toggle "Recomendada / Más barata"

Estilos: CSS simple o una librería liviana. Sin router (los tabs se manejan con `useState`). Para el gráfico, Recharts.

---

## 12. Orden de implementación

| # | Tarea | Listo cuando… |
|---|---|---|
| 1 | Setup backend (FastAPI, config, db, `/health`) + setup front (Vite) | `uvicorn` y `npm run dev` levantan |
| 2 | `categories.py` + `build_dataset.py` → `products_seed.json` | JSON con ≥ 80 productos, resumen OK |
| 3 | `models.py` + seed al startup + `GET /categories`, `GET /products` | búsqueda devuelve productos |
| 4 | `scoring.py` + tests | tests verdes, `/products` devuelve scores |
| 5 | `knapsack.py` + tests (casos chicos verificados contra fuerza bruta) | frente correcto en tests |
| 6 | `savings.py` + `POST /lists/optimize` + tests | endpoint responde el JSON de la §5 |
| 7 | Front: tab **Mi lista** completo | se optimiza una lista end-to-end |
| 8 | Front: tab **Productos** (búsqueda + detalle) | se ve el desglose del score |
| 9 | `substitution.py` + endpoint + UI en el detalle | se ven sustitutos |
| 10 | Barcode vía OFF con manejo de errores | lookup funciona y falla bien |
| 11 | Docker Compose | `docker compose up` levanta todo |
| 12 | README | ver §14 |
| — | Si sobra tiempo: sliders de pesos, ítems opcionales, deploy | — |

**Cortes si se acaba el tiempo** (en este orden): deploy → sliders → Docker → barcode OFF.

---

## 13. Tests clave

- **scoring**: min-max (más barato = 100, más caro = 0), categoría con 1 producto → 50, cascada ambiental (score → grade → fallback), re-normalización con dimensiones faltantes, pesos inválidos.
- **knapsack**:
  - instancia chica (3 grupos × 3 productos) comparada contra **fuerza bruta** que enumera las 27 canastas y calcula el frente de Pareto a mano
  - ningún punto del frente domina a otro
  - presupuesto insuficiente → error con `min_cost_required` correcto
  - `recommended.total_cost ≤ budget`
- **savings**: mediana con n par/impar, ahorro negativo posible.
- **substitution**: no sugiere productos de otra categoría ni con peor Nutri-Score.
- **api**: `/lists/optimize` happy path + 422s (con `TestClient` y DB en memoria).

---

## 14. README (checklist)

- [ ] Descripción + screenshot
- [ ] Cómo correr local (backend, frontend) y con Docker
- [ ] Variables de entorno (`.env.example`)
- [ ] Dataset: de dónde viene, cómo se generan los precios y cómo regenerarlo
- [ ] Algoritmos: score (fórmulas de la §6), mochila de Pareto (§7, con la explicación del frente), ahorro e impacto (§8), sustitución (§9)
- [ ] Decisiones y limitaciones (precios sintéticos, factor CO₂ aproximado, categorías por presentación)
- [ ] Tests: cómo correrlos
- [ ] **Uso de IA**: qué se hizo con asistencia (planificación, revisión de diseño, generación de código), qué decidí yo y cómo validé el código generado (tests contra fuerza bruta, revisión manual)