/** One line over a number axis, with level and position marks. The facts it shows are also given in words. */
import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { decimal } from "../lib/format";

interface Props {
  x: number[];
  y: number[];
  summary: string;
  xLabel: string;
  level?: { value: number; label: string };
  marks?: { x: number; label?: string }[];
}

export function SeriesChart({ x, y, summary, xLabel, level, marks = [] }: Props) {
  const data = x.map((at, i) => ({ at, value: y[i] }));
  return (
    <figure>
      {/* Numbers run left to right in every language. */}
      <div dir="ltr" className="h-64 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 16, right: 8, bottom: 0, left: 0 }} accessibilityLayer>
            <CartesianGrid stroke="var(--line)" vertical={false} />
            <XAxis dataKey="at" type="number" domain={["dataMin", "dataMax"]} tickFormatter={(v: number) => decimal(v, 0)} stroke="var(--ink-soft)" fontSize={12} />
            <YAxis width={44} tickFormatter={(v: number) => decimal(v, 3)} stroke="var(--ink-soft)" fontSize={12} />
            <Tooltip
              formatter={(v) => [decimal(Number(v), 4), ""]}
              labelFormatter={(v) => `${xLabel}: ${decimal(Number(v), 1)}`}
              separator=""
              itemStyle={{ color: "var(--ink)" }}
              contentStyle={{ background: "var(--surface)", borderColor: "var(--line)", borderRadius: 8 }}
            />
            {marks.map((mark) => (
              <ReferenceLine
                key={mark.x}
                x={mark.x}
                stroke="var(--series-mark)"
                strokeDasharray="4 4"
                strokeWidth={mark.label ? 2 : 1}
                label={mark.label ? { value: mark.label, fill: "var(--ink)", fontSize: 12, position: "top" } : undefined}
              />
            ))}
            {level && <ReferenceLine y={level.value} stroke="var(--series-mark)" strokeDasharray="4 4" ifOverflow="extendDomain" />}
            <Line dataKey="value" stroke="var(--series-line)" strokeWidth={2} dot={false} isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <figcaption className="mt-2 text-sm text-ink-soft">
        {summary}
        {level && <span className="block">{level.label}</span>}
      </figcaption>
    </figure>
  );
}
