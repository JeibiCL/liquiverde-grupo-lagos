import {
  Alert,
  Badge,
  Card,
  Divider,
  Drawer,
  Group,
  Loader,
  Select,
  Stack,
  Text,
  TextInput,
} from "@mantine/core";
import { useDebouncedValue } from "@mantine/hooks";
import { useEffect, useState } from "react";

import {
  Category,
  Product,
  Substitute,
  formatCLP,
  getCategories,
  getSubstitutes,
  searchProducts,
} from "../api";
import { ExampleDataBadge } from "../components/ExampleDataBadge";
import { ProductThumb } from "../components/ProductThumb";
import { ScoreBadge } from "../components/ScoreBadge";
import { ScoreBreakdown } from "../components/ScoreBreakdown";

function ProductCard({
  product,
  onClick,
}: {
  product: Product;
  onClick: () => void;
}) {
  return (
    <Card withBorder padding="md" radius="md" onClick={onClick} style={{ cursor: "pointer" }}>
      <Group justify="space-between" wrap="nowrap" align="flex-start" gap="md">
        <Group wrap="nowrap" gap="md" style={{ minWidth: 0, flex: 1 }}>
          <ProductThumb url={product.image_url} alt={product.name} />
          <div style={{ minWidth: 0 }}>
            <Group gap="xs" wrap="wrap">
              <Text fw={600} lineClamp={2}>
                {product.name}
              </Text>
              <ExampleDataBadge product={product} />
            </Group>
            <Text size="sm" c="dimmed">
              {product.brand ?? "Sin marca"}
            </Text>
            <Text size="lg" fw={700} mt={4}>
              {formatCLP(product.price_clp)}
            </Text>
          </div>
        </Group>
        {product.score && (
          <Stack gap={2} align="center" style={{ flexShrink: 0 }}>
            <ScoreBadge value={product.score.total} />
            <Text size="xs" c="dimmed" ta="center">
              {Math.round(product.score.confidence * 100)}% ·{" "}
              {product.score.confidence >= 1 ? "completo" : "parcial"}
            </Text>
          </Stack>
        )}
      </Group>
    </Card>
  );
}

function SubstituteRow({ sub }: { sub: Substitute }) {
  const cheaper = sub.delta_price < 0;
  return (
    <Card withBorder padding="sm" radius="md">
      <Group justify="space-between" wrap="nowrap" align="flex-start" gap="sm">
        <Group wrap="nowrap" gap="sm" style={{ minWidth: 0, flex: 1 }}>
          <ProductThumb url={sub.product.image_url} alt={sub.product.name} size={40} />
          <div style={{ minWidth: 0 }}>
            <Group gap="xs" wrap="wrap">
              <Text fw={600} size="sm" lineClamp={2}>
                {sub.product.name}
              </Text>
              <ExampleDataBadge product={sub.product} />
            </Group>
            <Text size="xs" c="dimmed">
              {sub.product.brand ?? "Sin marca"} · {formatCLP(sub.product.price_clp)}
            </Text>
            <Group gap="xs" mt={4} wrap="wrap">
              <Badge size="xs" variant="light" color="teal">
                {sub.label}
              </Badge>
              <Text size="xs" c={cheaper ? "teal" : "red"}>
                {cheaper ? "−" : "+"}
                {formatCLP(Math.abs(sub.delta_price))}
              </Text>
              <Text size="xs" c="dimmed">
                +{sub.delta_total.toFixed(1)} pts
              </Text>
            </Group>
          </div>
        </Group>
        {sub.product.score && <ScoreBadge value={sub.product.score.total} />}
      </Group>
    </Card>
  );
}

export function ProductsPage() {
  const [categories, setCategories] = useState<Category[]>([]);
  const [query, setQuery] = useState("");
  const [debouncedQuery] = useDebouncedValue(query, 300);
  const [category, setCategory] = useState<string | null>(null);
  const [products, setProducts] = useState<Product[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [selected, setSelected] = useState<Product | null>(null);
  const [substitutes, setSubstitutes] = useState<Substitute[]>([]);
  const [subsLoading, setSubsLoading] = useState(false);

  useEffect(() => {
    getCategories().then(setCategories).catch(() => {});
  }, []);

  useEffect(() => {
    setLoading(true);
    setError(null);
    searchProducts(debouncedQuery, category)
      .then(setProducts)
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  }, [debouncedQuery, category]);

  function openProduct(product: Product) {
    setSelected(product);
    setSubsLoading(true);
    setSubstitutes([]);
    getSubstitutes(product.id)
      .then(setSubstitutes)
      .catch(() => setSubstitutes([]))
      .finally(() => setSubsLoading(false));
  }

  const categoryOptions = categories.map((c) => ({
    value: c.slug,
    label: `${c.name} (${c.product_count})`,
  }));

  return (
    <Stack gap="md" w="100%">
      <Group align="flex-end" grow preventGrowOverflow={false}>
        <TextInput
          label="Buscar"
          placeholder="nombre o marca"
          value={query}
          onChange={(e) => setQuery(e.currentTarget.value)}
          style={{ flex: 1, minWidth: 160 }}
        />
        <Select
          label="Categoría"
          placeholder="Todas"
          data={categoryOptions}
          value={category}
          onChange={setCategory}
          clearable
          searchable
          style={{ flex: "0 0 240px", width: 240 }}
        />
      </Group>

      {error && (
        <Alert color="red">
          {error}
        </Alert>
      )}

      {loading ? (
        <Group justify="center" py="xl">
          <Loader />
        </Group>
      ) : products.length === 0 ? (
        <Text c="dimmed" ta="center" py="xl">
          Sin resultados.
        </Text>
      ) : (
        <Stack gap="sm">
          {products.map((p) => (
            <ProductCard key={p.id} product={p} onClick={() => openProduct(p)} />
          ))}
        </Stack>
      )}

      <Drawer
        opened={selected !== null}
        onClose={() => setSelected(null)}
        position="right"
        size="md"
        title="Detalle del producto"
        padding="md"
      >
        {selected && (
          <Stack gap="md">
            <Group align="flex-start" wrap="nowrap" gap="md">
              <ProductThumb url={selected.image_url} alt={selected.name} size={88} />
              <div style={{ minWidth: 0 }}>
                <Group gap="xs" wrap="wrap" mb={4}>
                  <Text fw={700} size="lg" style={{ lineHeight: 1.3 }}>
                    {selected.name}
                  </Text>
                  <ExampleDataBadge product={selected} />
                </Group>
                <Text c="dimmed" size="sm">
                  {selected.brand ?? "Sin marca"}
                </Text>
                <Text size="xl" fw={700} mt={6}>
                  {formatCLP(selected.price_clp)}
                </Text>
                {selected.price_is_synthetic && (
                  <Text size="xs" c="dimmed">
                    Precio de ejemplo (sintético).
                  </Text>
                )}
              </div>
            </Group>

            {selected.score ? (
              <Card withBorder padding="md" radius="md" bg="gray.0">
                <Group justify="space-between" mb="sm">
                  <Text fw={600}>Desglose del score</Text>
                  <ScoreBadge value={selected.score.total} />
                </Group>
                <ScoreBreakdown score={selected.score} />
              </Card>
            ) : (
              <Text size="sm" c="dimmed">
                Sin score disponible.
              </Text>
            )}

            <div>
              <Divider label="Sustitutos sugeridos" labelPosition="left" mb="sm" />
              {subsLoading ? (
                <Group justify="center" py="md">
                  <Loader size="sm" />
                </Group>
              ) : substitutes.length === 0 ? (
                <Text size="sm" c="dimmed">
                  No hay sustitutos mejores en esta categoría.
                </Text>
              ) : (
                <Stack gap="xs">
                  {substitutes.map((s) => (
                    <SubstituteRow key={s.product.id} sub={s} />
                  ))}
                </Stack>
              )}
            </div>
          </Stack>
        )}
      </Drawer>
    </Stack>
  );
}
