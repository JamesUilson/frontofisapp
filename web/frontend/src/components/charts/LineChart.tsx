import { useId } from "react";

import { useChartWidth } from "@/hooks/useChartWidth";
import type { TrendPoint } from "@/types/cabinet";

interface Props {
  data: TrendPoint[];
  height?: number;
  max?: number;
  suffix?: string;
}

/** Chiziqli grafik — konteyner kengligida, shriftlar 11px. */
export function LineChart({ data, height = 200, max, suffix = "" }: Props) {
  const gradientId = useId();
  const { ref, width } = useChartWidth();

  if (!data.length) return <div ref={ref} />;

  const padding = { top: 14, right: 12, bottom: 26, left: 34 };
  const innerW = Math.max(width - padding.left - padding.right, 40);
  const innerH = height - padding.top - padding.bottom;

  const maxValue = Math.max(max ?? 0, ...data.map((d) => d.value), 1);
  const stepX = data.length > 1 ? innerW / (data.length - 1) : 0;

  const points = data.map((point, index) => ({
    x: padding.left + index * stepX,
    y: padding.top + innerH - (point.value / maxValue) * innerH,
    ...point,
  }));

  const line = points.map((p, i) => `${i === 0 ? "M" : "L"}${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
  const area = `${line} L${points[points.length - 1].x.toFixed(1)},${padding.top + innerH} L${points[0].x.toFixed(1)},${padding.top + innerH} Z`;
  const ticks = [0, 0.5, 1].map((ratio) => ({
    y: padding.top + innerH - ratio * innerH,
    label: Math.round(maxValue * ratio),
  }));

  return (
    <div ref={ref} className="w-full">
      <svg width={width} height={height} role="img" aria-label="Grafik">
        <defs>
          <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="rgb(var(--brand))" stopOpacity="0.22" />
            <stop offset="100%" stopColor="rgb(var(--brand))" stopOpacity="0" />
          </linearGradient>
        </defs>

        {ticks.map((tick) => (
          <g key={tick.label}>
            <line
              x1={padding.left}
              x2={width - padding.right}
              y1={tick.y}
              y2={tick.y}
              stroke="rgb(var(--border))"
              strokeDasharray="3 3"
            />
            <text x={2} y={tick.y + 4} fontSize="11" fill="rgb(var(--text-muted))">
              {tick.label}
            </text>
          </g>
        ))}

        <path d={area} fill={`url(#${gradientId})`} />
        <path d={line} fill="none" stroke="rgb(var(--brand))" strokeWidth="2" strokeLinejoin="round" />

        {points.map((point) => (
          <g key={point.label}>
            <circle cx={point.x} cy={point.y} r="3.5" fill="rgb(var(--surface))" stroke="rgb(var(--brand))" strokeWidth="2">
              <title>{`${point.label}: ${point.value}${suffix}`}</title>
            </circle>
            <text x={point.x} y={height - 7} fontSize="11" textAnchor="middle" fill="rgb(var(--text-muted))">
              {point.label}
            </text>
          </g>
        ))}
      </svg>
    </div>
  );
}
