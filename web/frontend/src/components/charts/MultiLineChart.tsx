import { useState } from "react";

import { useChartWidth } from "@/hooks/useChartWidth";
import { cn } from "@/lib/utils";

interface Series {
  key: string;
  label: string;
  color: string;
  values: number[];
}

/** Bir nechta ko'rsatkichni solishtiruvchi maydonli grafik (tooltip bilan). */
export function MultiLineChart({
  labels,
  series,
  height = 260,
}: {
  labels: string[];
  series: Series[];
  height?: number;
}) {
  const { ref, width } = useChartWidth();
  const [hover, setHover] = useState<number | null>(null);

  if (!labels.length) return <div ref={ref} />;

  const padding = { top: 16, right: 14, bottom: 30, left: 38 };
  const innerW = Math.max(width - padding.left - padding.right, 40);
  const innerH = height - padding.top - padding.bottom;
  const max = Math.max(...series.flatMap((item) => item.values), 1);
  const step = labels.length > 1 ? innerW / (labels.length - 1) : 0;

  const xOf = (index: number) => padding.left + index * step;
  const yOf = (value: number) => padding.top + innerH - (value / max) * innerH;

  return (
    <div ref={ref} className="relative w-full">
      <svg
        width={width}
        height={height}
        role="img"
        aria-label="Dinamika"
        onMouseLeave={() => setHover(null)}
        onMouseMove={(event) => {
          const bounds = event.currentTarget.getBoundingClientRect();
          const x = event.clientX - bounds.left - padding.left;
          const index = Math.round(x / (step || 1));
          setHover(index >= 0 && index < labels.length ? index : null);
        }}
      >
        {[0, 0.25, 0.5, 0.75, 1].map((ratio) => {
          const y = padding.top + innerH - ratio * innerH;
          return (
            <g key={ratio}>
              <line x1={padding.left} x2={width - padding.right} y1={y} y2={y} stroke="rgb(var(--border))" strokeDasharray="3 3" />
              <text x={2} y={y + 4} fontSize="11" fill="rgb(var(--text-muted))">
                {Math.round(max * ratio)}
              </text>
            </g>
          );
        })}

        {series.map((item) => {
          const line = item.values
            .map((value, index) => `${index === 0 ? "M" : "L"}${xOf(index).toFixed(1)},${yOf(value).toFixed(1)}`)
            .join(" ");
          const area = `${line} L${xOf(item.values.length - 1).toFixed(1)},${padding.top + innerH} L${xOf(0).toFixed(1)},${padding.top + innerH} Z`;
          return (
            <g key={item.key}>
              <path d={area} fill={item.color} opacity="0.08" />
              <path d={line} fill="none" stroke={item.color} strokeWidth="2.2" strokeLinejoin="round" strokeLinecap="round" />
              {item.values.map((value, index) => (
                <circle
                  key={index}
                  cx={xOf(index)}
                  cy={yOf(value)}
                  r={hover === index ? 4.5 : 3}
                  fill="rgb(var(--surface))"
                  stroke={item.color}
                  strokeWidth="2"
                />
              ))}
            </g>
          );
        })}

        {hover !== null && (
          <line
            x1={xOf(hover)}
            x2={xOf(hover)}
            y1={padding.top}
            y2={padding.top + innerH}
            stroke="rgb(var(--border))"
            strokeWidth="1.5"
          />
        )}

        {labels.map((label, index) => (
          <text key={label} x={xOf(index)} y={height - 9} fontSize="11" textAnchor="middle" fill="rgb(var(--text-muted))">
            {label}
          </text>
        ))}
      </svg>

      {hover !== null && (
        <div
          className="pointer-events-none absolute z-10 min-w-[130px] rounded-lg border border-[rgb(var(--border))] bg-[rgb(var(--surface))] p-2.5 shadow-pop"
          style={{
            left: Math.min(Math.max(xOf(hover) - 65, 0), Math.max(width - 140, 0)),
            top: 8,
          }}
        >
          <p className="mb-1.5 text-xs font-bold">{labels[hover]}</p>
          {series.map((item) => (
            <p key={item.key} className="flex items-center justify-between gap-3 text-xs">
              <span className="flex items-center gap-1.5 text-[rgb(var(--text-muted))]">
                <span className="h-2 w-2 rounded-full" style={{ background: item.color }} aria-hidden />
                {item.label}
              </span>
              <span className="font-semibold">{item.values[hover]}</span>
            </p>
          ))}
        </div>
      )}

      <ul className="mt-2 flex flex-wrap gap-4">
        {series.map((item) => (
          <li key={item.key} className={cn("flex items-center gap-1.5 text-xs text-[rgb(var(--text-muted))]")}>
            <span className="h-2.5 w-2.5 rounded-full" style={{ background: item.color }} aria-hidden />
            {item.label}
          </li>
        ))}
      </ul>
    </div>
  );
}
