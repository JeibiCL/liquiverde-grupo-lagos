import { Badge, Group, Progress, Stack, Text } from "@mantine/core";

import type { Score } from "../api";
import { scoreColor } from "./ScoreBadge";

function Row({
  label,
  value,
  note,
}: {
  label: string;
  value: number | null;
  note?: string;
}) {
  return (
    <div>
      <Group justify="space-between" mb={2}>
        <Group gap="xs">
          <Text size="sm">{label}</Text>
          {note && (
            <Badge size="xs" color="gray" variant="light">
              {note}
            </Badge>
          )}
        </Group>
        <Text size="sm" fw={600}>
          {value === null ? "s/d" : Math.round(value)}
        </Text>
      </Group>
      <Progress
        value={value ?? 0}
        color={value === null ? "gray" : scoreColor(value)}
        size="sm"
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
      <Group gap="xs">
        <Text size="xs" c="dimmed">
          Confianza: {Math.round(score.confidence * 100)}%
        </Text>
        <Badge size="xs" variant="light" color={complete ? "teal" : "gray"}>
          {complete ? "dato completo" : "dato parcial"}
        </Badge>
      </Group>
    </Stack>
  );
}
