import { Card, Group, Stack, Text, Title } from "@mantine/core";

import type { Basket } from "../api";
import { formatCLP } from "../api";
import { ExampleDataBadge } from "./ExampleDataBadge";
import { ProductThumb } from "./ProductThumb";

export function SavingsCard({
  title,
  basket,
  accent = "neutral",
}: {
  title: string;
  basket: Basket;
  /** Estilo visual: recomendada (verde) o más barata (amarillo). */
  accent?: "green" | "yellow" | "neutral";
}) {
  const savePositive = basket.savings.amount >= 0;
  const co2Positive = basket.impact.reduction_kg >= 0;

  const accentStyle =
    accent === "green"
      ? {
          borderColor: "var(--lv-green)",
          background: "linear-gradient(180deg, var(--lv-green-soft) 0%, var(--lv-card) 42%)",
        }
      : accent === "yellow"
        ? {
            borderColor: "var(--lv-yellow)",
            background: "linear-gradient(180deg, var(--lv-yellow-soft) 0%, var(--lv-card) 42%)",
          }
        : undefined;

  return (
    <Card withBorder padding="md" radius="lg" h="100%" style={accentStyle}>
      <Stack gap="sm">
        <Group justify="space-between" align="flex-start">
          <Title order={4} c="var(--lv-text)">
            {title}
          </Title>
          <Text fw={800} size="lg" c="var(--lv-text)">
            {formatCLP(basket.total_cost)}
          </Text>
        </Group>

        <Text size="sm" c="dimmed">
          Sostenibilidad promedio:{" "}
          <Text span fw={700} c="var(--lv-text)">
            {basket.sustainability_avg}
          </Text>
        </Text>

        <Group grow>
          <div>
            <Text size="xs" c="dimmed">
              Ahorro vs. mediana
            </Text>
            <Text fw={800} style={{ color: savePositive ? "#568A68" : "#A65D4E" }}>
              {savePositive ? "" : "−"}
              {formatCLP(Math.abs(basket.savings.amount))} ({basket.savings.pct}%)
            </Text>
          </div>
          <div>
            <Text size="xs" c="dimmed">
              CO₂ evitado
            </Text>
            <Text fw={800} style={{ color: co2Positive ? "#568A68" : "#A65D4E" }}>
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
                <ProductThumb url={it.product.image_url} alt={it.product.name} size={48} />
                <div style={{ minWidth: 0 }}>
                  <Group gap={4} wrap="wrap">
                    <Text size="sm" lineClamp={2} c="var(--lv-text)">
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
