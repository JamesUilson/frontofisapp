/** PalliaCare uslubidagi KPI kartasi: qiymat, o'zgarish nishoni va maydonli mikro-grafik. */
import { ArrowDownRight, ArrowUpRight } from "lucide-react";

import { useChartWidth } from "@/hooks/useChartWidth";
import { cn } from "@/lib/utils";

interface Props {
  label: string;
  value: string;
  change?: number;
  trend?: number[];
  color?: string;
}

function AreaSpark({ data, color }: { data: number[]; color: string }) {
  const { ref, width } = useChartWidth(200);
  const height = 46;

  if (data.length < 2) return <div ref={ref} className="h-[46px] w-full" />;

  const max = Math.max(...data, 1);
  const min = Math.min(...data, 0);
  const range = max - min || 1;
  const step = width / (data.length - 1);

  const points = data.map((value, index) => ({
    x: index * step,
    y: height - ((value - min) / range) * (height - 8) - 4,
  }));

  const line = points
    .map((point, index) => {
      if (index === 0) return `M${point.x.toFixed(1)},${point.y.toFixed(1)}`;
      const previous = points[index - 1];
      const controlX = (previous.x + point.x) / 2;
      return `C${controlX.toFixed(1)},${previous.y.toFixed(1)} ${controlX.toFixed(1)},${point.y.toFixed(1)} ${point.x.toFixed(1)},${point.y.toFixed(1)}`;
    })
    .join(" ");

  return (
    <div ref={ref} className="w-full">
      <svg width={width} height={height} aria-hidden>
        <path d={`${line} L${width},${height} L0,${height} Z`} fill={color} opacity="0.14" />
        <path d={line} fill="none" stroke={color} strokeWidth="2" strokeLinecap="round" />
      </svg>
    </div>
  );
}

export function KpiCard({ label, value, change, trend, color = "#004387" }: Props) {
  const positive = (change ?? 0) >= 0;

  return (
    <div className="surface overflow-hidden rounded-xl">
      <div className="flex items-start justify-between gap-2 px-4 pt-4">
        <span className="text-[11px] font-semibold uppercase tracking-wide text-[rgb(var(--text-muted))]">
          {label}
        </span>
        {change !== undefined && change !== 0 && (
          <span
            className={cn(
              "inline-flex shrink-0 items-center gap-0.5 rounded-full px-1.5 py-0.5 text-[11px] font-bold",
              positive ? "bg-emerald-50 text-emerald-700" : "bg-red-50 text-red-700",
            )}
          >
            {positive ? <ArrowUpRight className="h-3 w-3" aria-hidden /> : <ArrowDownRight className="h-3 w-3" aria-hidden />}
            {Math.abs(change)}%
          </span>
        )}
      </div>

      <p className="px-4 pb-2 pt-1 font-display text-[28px] font-extrabold leading-none">{value}</p>

      {trend && trend.length > 1 && <AreaSpark data={trend} color={color} />}
    </div>
  );
}
