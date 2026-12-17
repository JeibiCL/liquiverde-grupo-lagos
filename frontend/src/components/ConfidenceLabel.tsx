import { Text, Tooltip } from "@mantine/core";

const TOOLTIP =
  "Porcentaje de dimensiones del score con dato real: precio (económico), Eco-Score sin estimación (ambiental) y Nutri-Score (social). 100% = dato completo; menos = dato parcial.";

export function ConfidenceLabel({
  confidence,
  size = "xs",
}: {
  confidence: number;
  size?: "xs" | "sm";
}) {
  const pct = Math.round(confidence * 100);
  return (
    <Tooltip label={TOOLTIP} multiline w={260} withArrow position="bottom">
      <Text
        size={size}
        c="dimmed"
        ta="center"
        style={{ cursor: "help", borderBottom: "1px dotted var(--lv-text-muted)" }}
      >
        Confianza {pct}%
      </Text>
    </Tooltip>
  );
}
