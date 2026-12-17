import { Badge } from "@mantine/core";

import type { Product } from "../api";

/** Marca visible cuando el producto es fallback manual (datos ilustrativos). */
export function ExampleDataBadge({ product }: { product: Product }) {
  if (product.source !== "manual") return null;
  return (
    <Badge color="orange" variant="filled" size="sm">
      Dato de ejemplo
    </Badge>
  );
}
