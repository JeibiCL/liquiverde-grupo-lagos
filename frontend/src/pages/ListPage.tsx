import {
  ActionIcon,
  Alert,
  Button,
  Card,
  Group,
  Loader,
  NumberInput,
  Select,
  SimpleGrid,
  Stack,
  Text,
  Title,
} from "@mantine/core";
import { useEffect, useMemo, useState } from "react";

import {
  Category,
  OptimizeResponse,
  formatCLP,
  getCategories,
  optimizeList,
} from "../api";
import { ParetoChart } from "../components/ParetoChart";
import { SavingsCard } from "../components/SavingsCard";

type Row = { key: string; category: string | null; quantity: number };

function newRow(): Row {
  return { key: crypto.randomUUID(), category: null, quantity: 1 };
}

export function ListPage() {
  const [categories, setCategories] = useState<Category[]>([]);
  const [rows, setRows] = useState<Row[]>([newRow(), newRow()]);
  const [budget, setBudget] = useState<number | string>(25000);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<OptimizeResponse | null>(null);

  useEffect(() => {
    getCategories().then(setCategories).catch(() => {});
  }, []);

  const categoryOptions = useMemo(
    () =>
      categories.map((c) => ({
        value: c.slug,
        label: `${c.name} (${c.product_count})`,
        disabled: c.product_count === 0,
      })),
    [categories]
  );

  function updateRow(key: string, patch: Partial<Row>) {
    setRows((prev) => prev.map((r) => (r.key === key ? { ...r, ...patch } : r)));
  }

  function removeRow(key: string) {
    setRows((prev) => (prev.length <= 1 ? prev : prev.filter((r) => r.key !== key)));
  }

  async function onOptimize() {
    setError(null);
    setResult(null);

    const items = rows
      .filter((r) => r.category && r.quantity >= 1)
      .map((r) => ({ category: r.category as string, quantity: Number(r.quantity) }));

    if (items.length === 0) {
      setError("Agrega al menos una categoría con cantidad.");
      return;
    }
    const budgetN = Number(budget);
    if (!Number.isFinite(budgetN) || budgetN <= 0) {
      setError("El presupuesto debe ser mayor que 0.");
      return;
    }

    setLoading(true);
    try {
      const data = await optimizeList({ budget: budgetN, items });
      setResult(data);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Error al optimizar");
    } finally {
      setLoading(false);
    }
  }

  return (
    <Stack gap="lg" w="100%">
      <Card withBorder padding="md" radius="md">
        <Stack gap="md">
          <Title order={4}>Armar lista</Title>

          {rows.map((row) => (
            <Group key={row.key} align="flex-end" wrap="nowrap" gap="sm">
              <Select
                label="Categoría"
                placeholder="Elegir"
                data={categoryOptions}
                value={row.category}
                onChange={(v) => updateRow(row.key, { category: v })}
                searchable
                clearable
                style={{ flex: 1, minWidth: 0 }}
              />
              <NumberInput
                label="Cant."
                min={1}
                max={99}
                value={row.quantity}
                onChange={(v) => updateRow(row.key, { quantity: Number(v) || 1 })}
                style={{ width: 90 }}
              />
              <ActionIcon
                variant="subtle"
                color="gray"
                size="lg"
                mb={4}
                onClick={() => removeRow(row.key)}
                aria-label="Quitar ítem"
                disabled={rows.length <= 1}
              >
                ✕
              </ActionIcon>
            </Group>
          ))}

          <Group>
            <Button variant="light" onClick={() => setRows((prev) => [...prev, newRow()])}>
              + Agregar ítem
            </Button>
          </Group>

          <Group align="flex-end" grow preventGrowOverflow={false}>
            <NumberInput
              label="Presupuesto (CLP)"
              min={1000}
              step={500}
              thousandSeparator="."
              decimalSeparator=","
              value={budget}
              onChange={setBudget}
              style={{ flex: 1, minWidth: 180 }}
            />
            <Button onClick={onOptimize} loading={loading} style={{ flex: "0 0 auto" }}>
              Optimizar
            </Button>
          </Group>
        </Stack>
      </Card>

      {error && <Alert color="red">{error}</Alert>}

      {loading && (
        <Group justify="center" py="md">
          <Loader />
        </Group>
      )}

      {result && (
        <Stack gap="lg" w="100%">
          <div>
            <Title order={4} mb="xs">
              Resultado
            </Title>
            <Text size="sm" c="dimmed">
              Compará la canasta más barata con la recomendada (máxima sostenibilidad dentro del
              presupuesto {formatCLP(Number(budget))}).
            </Text>
          </div>

          <SimpleGrid cols={{ base: 1, sm: 2 }} spacing="md">
            <SavingsCard title="Más barata" basket={result.cheapest} accent="yellow" />
            <SavingsCard title="Recomendada" basket={result.recommended} accent="green" />
          </SimpleGrid>

          <Card withBorder padding="md" radius="md">
            <Title order={5} mb="sm">
              Frente de Pareto (costo vs. sostenibilidad)
            </Title>
            <ParetoChart
              frontier={result.frontier}
              budget={Number(budget)}
              recommendedCost={result.recommended.total_cost}
              cheapestCost={result.cheapest.total_cost}
            />
          </Card>
        </Stack>
      )}
    </Stack>
  );
}
