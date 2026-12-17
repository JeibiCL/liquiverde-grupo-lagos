import { Badge } from "@mantine/core";

export function scoreColor(value: number): string {
  if (value >= 66) return "teal";
  if (value >= 40) return "yellow";
  return "red";
}

export function ScoreBadge({ value }: { value: number }) {
  return (
    <Badge color={scoreColor(value)} size="lg" variant="filled">
      {Math.round(value)}
    </Badge>
  );
}
