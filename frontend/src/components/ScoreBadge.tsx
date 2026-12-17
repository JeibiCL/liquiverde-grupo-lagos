import { Badge } from "@mantine/core";

/** Colores pastel del score; el texto siempre oscuro para contraste. */
export function scorePalette(value: number): { bg: string; fg: string } {
  if (value >= 66) return { bg: "var(--lv-green-soft)", fg: "var(--lv-text)" };
  if (value >= 40) return { bg: "var(--lv-yellow-soft)", fg: "var(--lv-text)" };
  return { bg: "var(--lv-terracotta)", fg: "var(--lv-text)" };
}

/** Nombre de color Mantine para Progress (escala registrada en theme). */
export function scoreColor(value: number): string {
  if (value >= 66) return "lvGreen";
  if (value >= 40) return "lvYellow";
  return "orange"; // terracota aproximado en Progress
}

export function ScoreBadge({ value }: { value: number }) {
  const { bg, fg } = scorePalette(value);
  return (
    <Badge
      size="lg"
      variant="filled"
      style={{
        backgroundColor: bg,
        color: fg,
        fontWeight: 800,
        border: "1px solid var(--lv-border)",
      }}
    >
      {Math.round(value)}
    </Badge>
  );
}
