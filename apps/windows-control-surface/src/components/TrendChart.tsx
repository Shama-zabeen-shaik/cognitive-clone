import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

export interface TrendLine {
  key: string;
  color: string;
  label: string;
}

export function TrendChart({
  data,
  lines,
  xKey = "time",
  height = 260,
  yDomain,
}: {
  data: Array<Record<string, unknown>>;
  lines: TrendLine[];
  xKey?: string;
  height?: number;
  yDomain?: [number, number];
}) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={data} margin={{ top: 10, right: 18, bottom: 0, left: -12 }}>
        <CartesianGrid vertical={false} stroke="var(--border-soft)" />
        <XAxis dataKey={xKey} tick={{ fontSize: 10, fill: "var(--text-faint)" }} axisLine={false} tickLine={false} minTickGap={32} />
        <YAxis tick={{ fontSize: 10, fill: "var(--text-faint)" }} axisLine={false} tickLine={false} domain={yDomain ?? ["auto", "auto"]} />
        <Tooltip contentStyle={{ background: "var(--ink)", color: "var(--ivory)", border: "1px solid rgba(255,255,255,.12)", borderRadius: 14, fontSize: 12, boxShadow: "0 18px 50px rgba(0,0,0,.24)" }} />
        <Legend iconType="circle" iconSize={7} wrapperStyle={{ fontSize: 11, color: "var(--text-muted)", paddingTop: 12 }} />
        {lines.map((l) => (
          <Line key={l.key} type="monotone" dataKey={l.key} name={l.label} stroke={l.color} dot={false} strokeWidth={2.5} isAnimationActive={false} />
        ))}
      </LineChart>
    </ResponsiveContainer>
  );
}
