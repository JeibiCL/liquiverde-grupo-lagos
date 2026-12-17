import {
  Alert,
  Badge,
  Button,
  Card,
  Divider,
  Drawer,
  Group,
  Loader,
  Select,
  SimpleGrid,
  Stack,
  Text,
  TextInput,
} from "@mantine/core";
import { useDebouncedValue } from "@mantine/hooks";
import { FormEvent, useEffect, useState } from "react";

import {
  ApiError,
  Category,
  Product,
  Substitute,
  formatCLP,
  getByBarcode,
  getCategories,
  getSubstitutes,
  searchProducts,
} from "../api";
import { ConfidenceLabel } from "../components/ConfidenceLabel";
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
    <Card
      withBorder
      padding="md"
      radius="lg"
      h="100%"
      onClick={onClick}
      style={{ cursor: "pointer", transition: "box-shadow 0.15s ease, border-color 0.15s ease" }}
      className="lv-product-card"
    >
      <Stack gap="sm" h="100%">
        <Group justify="center">
          <ProductThumb url={product.image_url} alt={product.name} size={120} />
        </Group>
        <div style={{ flex: 1, minWidth: 0 }}>
          <Group gap="xs" wrap="wrap" mb={4}>
            <Text fw={700} lineClamp={2} c="var(--lv-text)">
              {product.name}
            </Text>
            <ExampleDataBadge product={product} />
          </Group>
          <Text size="sm" c="dimmed">
            {product.brand ?? "Sin marca"}
          </Text>
        </div>
        <Group justify="space-between" align="flex-end" wrap="nowrap">
          <Text size="lg" fw={800} c="var(--lv-text)">
            {formatCLP(product.price_clp)}
          </Text>
          {product.score && (
            <Stack gap={2} align="flex-end">
              <ScoreBadge value={product.score.total} />
              <ConfidenceLabel confidence={product.score.confidence} />
            </Stack>
          )}
        </Group>
      </Stack>
    </Card>
  );
}

function SubstituteRow({ sub }: { sub: Substitute }) {
  const cheaper = sub.delta_price < 0;
  return (
    <Card withBorder padding="sm" radius="md">
      <Group justify="space-between" wrap="nowrap" align="flex-start" gap="sm">
        <Group wrap="nowrap" gap="sm" style={{ minWidth: 0, flex: 1 }}>
          <ProductThumb url={sub.product.image_url} alt={sub.product.name} size={56} />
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
            <Badge
              size="xs"
              variant="light"
              style={{
                backgroundColor: "var(--lv-green-soft)",
                color: "var(--lv-text)",
                fontWeight: 700,
              }}
            >
              {sub.label}
            </Badge>
            <Text size="xs" fw={700} style={{ color: cheaper ? "#568A68" : "#A65D4E" }}>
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

  const [barcode, setBarcode] = useState("");
  const [barcodeLoading, setBarcodeLoading] = useState(false);
  const [barcodeError, setBarcodeError] = useState<string | null>(null);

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
    if (product.id == null) {
      setSubsLoading(false);
      return;
    }
    getSubstitutes(product.id)
      .then(setSubstitutes)
      .catch(() => setSubstitutes([]))
      .finally(() => setSubsLoading(false));
  }

  async function onBarcodeSubmit(e: FormEvent) {
    e.preventDefault();
    const code = barcode.trim();
    if (!code) {
      setBarcodeError("Ingresa un código de barras.");
      return;
    }
    setBarcodeError(null);
    setBarcodeLoading(true);
    try {
      const product = await getByBarcode(code);
      openProduct(product);
    } catch (err) {
      const msg =
        err instanceof ApiError
          ? err.message
          : err instanceof Error
            ? err.message
            : "No se pudo consultar el código.";
      setBarcodeError(msg);
    } finally {
      setBarcodeLoading(false);
    }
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

      <form onSubmit={onBarcodeSubmit}>
        <Group align="flex-end" grow preventGrowOverflow={false}>
          <TextInput
            label="Código de barras"
            placeholder="ej. 7801620001234"
            value={barcode}
            onChange={(e) => setBarcode(e.currentTarget.value)}
            style={{ flex: 1, minWidth: 180 }}
          />
          <Button type="submit" loading={barcodeLoading} style={{ flex: "0 0 auto" }}>
            Consultar
          </Button>
        </Group>
      </form>

      {barcodeError && (
        <Alert color="orange" title="Código de barras">
          {barcodeError}
        </Alert>
      )}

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
        <SimpleGrid cols={{ base: 1, sm: 2, md: 3 }} spacing="md">
          {products.map((p) => (
            <ProductCard key={p.id} product={p} onClick={() => openProduct(p)} />
          ))}
        </SimpleGrid>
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
              <ProductThumb url={selected.image_url} alt={selected.name} size={112} />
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
                {selected.price_clp == null && (
                  <Text size="xs" c="dimmed">
                    Consulta en vivo a Open Food Facts: sin precio local (score económico N/A).
                  </Text>
                )}
                {selected.price_clp != null && selected.price_is_synthetic && (
                  <Text size="xs" c="dimmed">
                    Precio de ejemplo (sintético).
                  </Text>
                )}
              </div>
            </Group>

            {selected.score ? (
              <Card
                withBorder
                padding="md"
                radius="lg"
                style={{ background: "var(--lv-green-soft)", borderColor: "var(--lv-border)" }}
              >
                <Group justify="space-between" mb="sm">
                  <Text fw={700} c="var(--lv-text)">
                    Desglose del score
                  </Text>
                  <ScoreBadge value={selected.score.total} />
                </Group>
                <ScoreBreakdown score={selected.score} />
              </Card>
            ) : (
              <Text size="sm" c="dimmed">
                Sin score disponible.
              </Text>
            )}

            {selected.id != null && (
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
                      <SubstituteRow key={s.product.id ?? s.product.barcode} sub={s} />
                    ))}
                  </Stack>
                )}
              </div>
            )}
          </Stack>
        )}
      </Drawer>
    </Stack>
  );
}
