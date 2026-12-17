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

const GREEN = "#8FBF9F";
const YELLOW = "#D4BE55"; // un poco más oscuro que el pastel para contraste en el chart
const MUTED = "#7A8077";
const TEXT = "#2F3B33";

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

  const maxCost = Math.max(...data.map((d) => d.cost), budget);
  const minCost = Math.min(...data.map((d) => d.cost));
  const span = Math.max(maxCost - minCost, 1);
  const recNearRight = (recommendedCost - minCost) / span > 0.7;
  const cheapNearLeft = (cheapestCost - minCost) / span < 0.3;

  return (
    <div style={{ width: "100%", height: 320 }}>
      <ResponsiveContainer>
        <LineChart data={data} margin={{ top: 24, right: 48, left: 16, bottom: 24 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#ECE6D8" />
          <XAxis
            dataKey="cost"
            type="number"
            domain={["dataMin", "dataMax"]}
            tickFormatter={(v: number) => formatCLP(Math.round(v))}
            tick={{ fontSize: 11, fill: MUTED }}
            axisLine={{ stroke: "#ECE6D8" }}
            tickLine={{ stroke: "#ECE6D8" }}
            label={{ value: "Costo", position: "insideBottom", offset: -4, fill: TEXT }}
          />
          <YAxis
            dataKey="sustainability"
            domain={["auto", "auto"]}
            allowDecimals={false}
            tickFormatter={(v: number) => String(Math.round(v))}
            tick={{ fontSize: 11, fill: MUTED }}
            axisLine={{ stroke: "#ECE6D8" }}
            tickLine={{ stroke: "#ECE6D8" }}
            label={{
              value: "Sostenibilidad",
              angle: -90,
              position: "insideLeft",
              fill: TEXT,
            }}
          />
          <Tooltip
            contentStyle={{
              background: "#FFFDF8",
              border: "1px solid #ECE6D8",
              borderRadius: 12,
              color: TEXT,
              fontFamily: "Nunito, system-ui, sans-serif",
            }}
            formatter={(value: number, name: string) =>
              name === "sustainability"
                ? [Math.round(value * 10) / 10, "Sostenibilidad"]
                : [formatCLP(value), "Costo"]
            }
            labelFormatter={(label) => `Costo ${formatCLP(Number(label))}`}
          />
          <Legend wrapperStyle={{ color: TEXT, fontFamily: "Nunito, system-ui, sans-serif" }} />
          <ReferenceLine
            x={budget}
            stroke={MUTED}
            strokeDasharray="4 4"
            label={{ value: "Presupuesto", position: "insideTopLeft", fill: MUTED, fontSize: 12 }}
          />
          <ReferenceLine
            x={cheapestCost}
            stroke={YELLOW}
            strokeWidth={2}
            strokeDasharray="2 2"
            label={{
              value: "Más barata",
              position: cheapNearLeft ? "insideBottomRight" : "insideBottomLeft",
              fill: YELLOW,
              fontSize: 11,
            }}
          />
          <ReferenceLine
            x={recommendedCost}
            stroke={GREEN}
            strokeWidth={2}
            strokeDasharray="2 2"
            label={{
              value: "Recomendada",
              position: recNearRight ? "insideTopLeft" : "insideTopRight",
              fill: GREEN,
              fontSize: 11,
            }}
          />
          <Line
            type="monotone"
            dataKey="sustainability"
            name="Frente de Pareto"
            stroke={GREEN}
            strokeWidth={2.5}
            dot={{ r: 3.5, fill: GREEN, stroke: "#FFFDF8", strokeWidth: 1.5 }}
            activeDot={{ r: 6, fill: GREEN }}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
