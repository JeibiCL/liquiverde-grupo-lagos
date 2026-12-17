import { Badge, Group, Progress, Stack, Text } from "@mantine/core";

import type { Score } from "../api";
import { ConfidenceLabel } from "./ConfidenceLabel";
import { scoreColor, scorePalette } from "./ScoreBadge";

function Row({
  label,
  value,
  note,
}: {
  label: string;
  value: number | null;
  note?: string;
}) {
  const palette = value === null ? null : scorePalette(value);
  return (
    <div>
      <Group justify="space-between" mb={2}>
        <Group gap="xs">
          <Text size="sm" c="var(--lv-text)">
            {label}
          </Text>
          {note && (
            <Badge
              size="xs"
              variant="light"
              style={{
                backgroundColor: "var(--lv-yellow-soft)",
                color: "var(--lv-text-muted)",
              }}
            >
              {note}
            </Badge>
          )}
        </Group>
        <Text size="sm" fw={700} c="var(--lv-text)">
          {value === null ? "s/d" : Math.round(value)}
        </Text>
      </Group>
      <Progress
        value={value ?? 0}
        color={value === null ? "gray" : scoreColor(value)}
        size="sm"
        radius="xl"
        styles={
          palette
            ? {
                section: { backgroundColor: palette.bg },
                root: { backgroundColor: "var(--lv-border)" },
              }
            : { root: { backgroundColor: "var(--lv-border)" } }
        }
      />
    </div>
  );
}

export function ScoreBreakdown({ score }: { score: Score }) {
  const complete = score.confidence >= 1;
  return (
    <Stack gap="sm">
      <Row label="Económico" value={score.economic} />
      <Row
        label="Ambiental"
        value={score.environmental}
        note={score.environmental_estimated ? "estimado" : undefined}
      />
      <Row label="Social" value={score.social} />
      <Group gap="xs" align="center">
        <ConfidenceLabel confidence={score.confidence} size="sm" />
        <Badge
          size="xs"
          variant="light"
          style={{
            backgroundColor: complete ? "var(--lv-green-soft)" : "var(--lv-yellow-soft)",
            color: "var(--lv-text)",
            fontWeight: 700,
          }}
        >
          {complete ? "dato completo" : "dato parcial"}
        </Badge>
      </Group>
    </Stack>
  );
}
