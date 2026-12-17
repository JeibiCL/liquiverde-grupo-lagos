// Cliente del backend. En dev, Vite proxya /api -> http://127.0.0.1:8000.

export interface Score {
  economic: number | null;
  environmental: number | null;
  environmental_estimated: boolean;
  social: number | null;
  total: number;
  confidence: number; // 0-1
}

export interface Product {
  id: number;
  barcode: string | null;
  name: string;
  brand: string | null;
  category: string;
  price_clp: number;
  net_amount: number;
  net_unit: string;
  ecoscore_score: number | null;
  ecoscore_grade: string | null;
  nutriscore_grade: string | null;
  labels: string[];
  origins: string[];
  packaging: string[];
  image_url: string | null;
  score: Score | null;
  source: "off" | "manual" | string;
  price_is_synthetic: boolean;
}

export interface Category {
  slug: string;
  name: string;
  net_amount: number;
  net_unit: string;
  price_min: number;
  price_max: number;
  product_count: number;
}

export interface Substitute {
  product: Product;
  delta_total: number;
  delta_price: number;
  label: string;
}

export interface Savings {
  baseline_cost: number;
  optimized_cost: number;
  amount: number;
  pct: number;
}

export interface Impact {
  baseline_co2_kg: number;
  optimized_co2_kg: number;
  reduction_kg: number;
  pct: number;
}

export interface BasketItem {
  category: string;
  product: Product;
  quantity: number;
  subtotal: number;
  sustainability: number;
}

export interface Basket {
  items: BasketItem[];
  total_cost: number;
  sustainability_avg: number;
  savings: Savings;
  impact: Impact;
}

export interface FrontierPoint {
  cost: number;
  sustainability_avg: number;
  within_budget: boolean;
}

export interface OptimizeResponse {
  recommended: Basket;
  cheapest: Basket;
  frontier: FrontierPoint[];
}

export interface OptimizeRequest {
  budget: number;
  items: { category: string; quantity: number }[];
  weights?: { eco: number; env: number; soc: number };
}

function parseDetail(detail: unknown, status: number): string {
  if (typeof detail === "string") return detail;
  if (detail && typeof detail === "object") {
    const d = detail as { message?: string; min_cost_required?: number };
    if (d.message && d.min_cost_required != null) {
      return `${d.message} (mínimo requerido: ${formatCLP(d.min_cost_required)})`;
    }
    if (d.message) return d.message;
  }
  if (Array.isArray(detail)) {
    return detail
      .map((e) => (typeof e === "object" && e && "msg" in e ? String((e as { msg: string }).msg) : String(e)))
      .join("; ");
  }
  return `Error ${status}`;
}

async function requestJSON<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init);
  if (!res.ok) {
    let detail: unknown;
    try {
      detail = (await res.json())?.detail;
    } catch {
      detail = res.statusText;
    }
    throw new Error(parseDetail(detail, res.status));
  }
  return res.json() as Promise<T>;
}

export const getCategories = () => requestJSON<Category[]>("/api/categories");

export function searchProducts(q: string, category: string | null): Promise<Product[]> {
  const params = new URLSearchParams({ limit: "50" });
  if (q.trim()) params.set("q", q.trim());
  if (category) params.set("category", category);
  return requestJSON<Product[]>(`/api/products?${params.toString()}`);
}

export const getSubstitutes = (id: number) =>
  requestJSON<Substitute[]>(`/api/products/${id}/substitutes?limit=5`);

export const optimizeList = (body: OptimizeRequest) =>
  requestJSON<OptimizeResponse>("/api/lists/optimize", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });

export const formatCLP = (n: number) =>
  new Intl.NumberFormat("es-CL", {
    style: "currency",
    currency: "CLP",
    maximumFractionDigits: 0,
  }).format(n);
