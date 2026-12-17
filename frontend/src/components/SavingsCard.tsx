import { Card, Group, Stack, Text, Title } from "@mantine/core";

import type { Basket } from "../api";
import { formatCLP } from "../api";
import { ExampleDataBadge } from "./ExampleDataBadge";
import { ProductThumb } from "./ProductThumb";

export function SavingsCard({
  title,
  basket,
  highlight,
}: {
  title: string;
  basket: Basket;
  highlight?: boolean;
}) {
  const savePositive = basket.savings.amount >= 0;
  const co2Positive = basket.impact.reduction_kg >= 0;

  return (
    <Card
      withBorder
      padding="md"
      radius="md"
      h="100%"
      style={highlight ? { borderColor: "var(--mantine-color-teal-5)" } : undefined}
    >
      <Stack gap="sm">
        <Group justify="space-between" align="flex-start">
          <Title order={4}>{title}</Title>
          <Text fw={700} size="lg">
            {formatCLP(basket.total_cost)}
          </Text>
        </Group>

        <Text size="sm" c="dimmed">
          Sostenibilidad promedio:{" "}
          <Text span fw={600} c="dark">
            {basket.sustainability_avg}
          </Text>
        </Text>

        <Group grow>
          <div>
            <Text size="xs" c="dimmed">
              Ahorro vs. mediana
            </Text>
            <Text fw={700} c={savePositive ? "teal" : "red"}>
              {savePositive ? "" : "−"}
              {formatCLP(Math.abs(basket.savings.amount))} ({basket.savings.pct}%)
            </Text>
          </div>
          <div>
            <Text size="xs" c="dimmed">
              CO₂ evitado
            </Text>
            <Text fw={700} c={co2Positive ? "teal" : "red"}>
              {basket.impact.reduction_kg} kg ({basket.impact.pct}%)
            </Text>
          </div>
        </Group>

        <Stack gap="xs">
          {basket.items.map((it) => (
            <Group
              key={`${it.category}-${it.product.id}`}
              justify="space-between"
              wrap="nowrap"
              gap="xs"
              align="flex-start"
            >
              <Group wrap="nowrap" gap="xs" style={{ minWidth: 0, flex: 1 }}>
                <ProductThumb url={it.product.image_url} alt={it.product.name} size={36} />
                <div style={{ minWidth: 0 }}>
                  <Group gap={4} wrap="wrap">
                    <Text size="sm" lineClamp={2}>
                      {it.quantity}× {it.product.name}
                    </Text>
                    <ExampleDataBadge product={it.product} />
                  </Group>
                  <Text size="xs" c="dimmed">
                    sust. {it.sustainability}
                  </Text>
                </div>
              </Group>
              <Text size="sm" c="dimmed" style={{ flexShrink: 0 }}>
                {formatCLP(it.subtotal)}
              </Text>
            </Group>
          ))}
        </Stack>
      </Stack>
    </Card>
  );
}
