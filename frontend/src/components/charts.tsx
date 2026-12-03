import { format } from "date-fns";
import { Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { colorHex } from "@/lib/constants";
import { formatMinutes, parseDay } from "@/lib/dates";
import type { ColorKey, DayPoint } from "@/lib/types";

interface TipProps { active?: boolean; payload?: { value: number; payload: { date?: string; name?: string } }[]; label?: string }

function Tip({ active, payload, label, format: fmt }: TipProps & { format: (value: number) => string }) {
  if (!active || !payload?.length) return null;
  const item = payload[0];
  const title = item.payload.date ? format(parseDay(item.payload.date), "EEE, MMM d") : (item.payload.name ?? label);
  return (
    <div className="rounded-lg border bg-card px-3 py-2 text-xs shadow-md">
      <div className="font-medium">{title}</div>
      <div className="text-muted-foreground">{fmt(item.value)}</div>
    </div>
  );
}

const axis = { fontSize: 11, fill: "var(--muted-foreground)" };

/** Bars per day; works for 7 to 90 days. */
export function DayBars({ data, field, formatValue, height = 200 }: {
  data: DayPoint[];
  field: "study_minutes" | "tasks_completed";
  formatValue: (value: number) => string;
  height?: number;
}) {
  const short = data.length <= 7;
  const rows = data.map((d) => ({ ...d, label: format(parseDay(d.date), short ? "EEE" : "MMM d") }));
  return (
    <div style={{ height }} role="img" aria-label="Bar chart by day">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} margin={{ top: 8, right: 4, left: 4, bottom: 0 }}>
          <CartesianGrid vertical={false} stroke="var(--border)" />
          <XAxis dataKey="label" tickLine={false} axisLine={false} tick={axis} interval={short ? 0 : "preserveStartEnd"} minTickGap={24} />
          <YAxis hide />
          <Tooltip cursor={{ fill: "var(--muted)" }} content={<Tip format={formatValue} />} />
          <Bar dataKey={field} fill="var(--primary)" radius={[4, 4, 0, 0]} maxBarSize={36} isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function SubjectDonut({ data }: { data: { name: string; color: ColorKey; value: number }[] }) {
  return (
    <div className="h-48 w-48 shrink-0" role="img" aria-label="Study time by subject">
      <ResponsiveContainer width="100%" height="100%">
        <PieChart>
          <Pie data={data} dataKey="value" nameKey="name" innerRadius={52} outerRadius={80} paddingAngle={2} stroke="none" isAnimationActive={false}>
            {data.map((d) => <Cell key={d.name} fill={colorHex(d.color)} />)}
          </Pie>
          <Tooltip content={<Tip format={formatMinutes} />} />
        </PieChart>
      </ResponsiveContainer>
    </div>
  );
}
