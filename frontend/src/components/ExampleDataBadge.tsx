import { Badge } from "@mantine/core";

import type { Product } from "../api";

/** Marca visible cuando el producto es fallback manual (datos ilustrativos). */
export function ExampleDataBadge({ product }: { product: Product }) {
  if (product.source !== "manual") return null;
  return (
    <Badge
      size="sm"
      variant="filled"
      style={{
        backgroundColor: "var(--lv-yellow)",
        color: "var(--lv-text)",
        fontWeight: 700,
        border: "1px solid #e5d48a",
      }}
    >
      Dato de ejemplo
    </Badge>
  );
}
