import { Text } from "@mantine/core";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import type { FrontierPoint } from "../api";
import { formatCLP } from "../api";

export function ParetoChart({
  frontier,
  budget,
  recommendedCost,
  cheapestCost,
}: {
  frontier: FrontierPoint[];
  budget: number;
  recommendedCost: number;
  cheapestCost: number;
}) {
  if (frontier.length === 0) {
    return (
      <Text c="dimmed" ta="center" py="xl">
        Sin puntos en el frente.
      </Text>
    );
  }

  const data = frontier.map((p) => ({
    cost: p.cost,
    sustainability: p.sustainability_avg,
    within: p.within_budget,
  }));

  // Si la recomendada está cerca del borde derecho, la etiqueta "Recomendada"
  // se corta; usamos posición hacia adentro y más margen derecho.
  const maxCost = Math.max(...data.map((d) => d.cost), budget);
  const minCost = Math.min(...data.map((d) => d.cost));
  const span = Math.max(maxCost - minCost, 1);
  const recNearRight = (recommendedCost - minCost) / span > 0.7;
  const cheapNearLeft = (cheapestCost - minCost) / span < 0.3;

  return (
    <div style={{ width: "100%", height: 320 }}>
      <ResponsiveContainer>
        <LineChart data={data} margin={{ top: 24, right: 48, left: 16, bottom: 24 }}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis
            dataKey="cost"
            type="number"
            domain={["dataMin", "dataMax"]}
            tickFormatter={(v: number) => formatCLP(Math.round(v))}
            tick={{ fontSize: 11 }}
            label={{ value: "Costo", position: "insideBottom", offset: -4 }}
          />
          <YAxis
            dataKey="sustainability"
            domain={["auto", "auto"]}
            allowDecimals={false}
            tickFormatter={(v: number) => String(Math.round(v))}
            tick={{ fontSize: 11 }}
            label={{ value: "Sostenibilidad", angle: -90, position: "insideLeft" }}
          />
          <Tooltip
            formatter={(value: number, name: string) =>
              name === "sustainability"
                ? [Math.round(value * 10) / 10, "Sostenibilidad"]
                : [formatCLP(value), "Costo"]
            }
            labelFormatter={(label) => `Costo ${formatCLP(Number(label))}`}
          />
          <Legend />
          <ReferenceLine
            x={budget}
            stroke="#868e96"
            strokeDasharray="4 4"
            label={{ value: "Presupuesto", position: "insideTopLeft", fill: "#868e96", fontSize: 12 }}
          />
          <ReferenceLine
            x={cheapestCost}
            stroke="#fab005"
            strokeDasharray="2 2"
            label={{
              value: "Más barata",
              position: cheapNearLeft ? "insideBottomRight" : "insideBottomLeft",
              fill: "#fab005",
              fontSize: 11,
            }}
          />
          <ReferenceLine
            x={recommendedCost}
            stroke="#12b886"
            strokeDasharray="2 2"
            label={{
              value: "Recomendada",
              position: recNearRight ? "insideTopLeft" : "insideTopRight",
              fill: "#12b886",
              fontSize: 11,
            }}
          />
          <Line
            type="monotone"
            dataKey="sustainability"
            name="Frente de Pareto"
            stroke="#228be6"
            strokeWidth={2}
            dot={{ r: 3 }}
            activeDot={{ r: 5 }}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
