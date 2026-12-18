import { useChartWidth, truncate } from "@/hooks/useChartWidth";
import type { TrendPoint } from "@/types/cabinet";

/** Ustunli grafik. Yorliqlar sig'masa avtomatik buriladi. */
export function BarChart({ data, height = 200 }: { data: TrendPoint[]; height?: number }) {
  const { ref, width } = useChartWidth();
  if (!data.length) return <div ref={ref} />;

  const padding = { top: 14, right: 12, bottom: 30, left: 34 };
  const innerW = Math.max(width - padding.left - padding.right, 40);
  const innerH = height - padding.top - padding.bottom;
  const maxValue = Math.max(...data.map((d) => d.value), 1);
  const slot = innerW / data.length;
  const barWidth = Math.min(42, Math.max(slot * 0.55, 6));
  const rotate = slot < 46;

  return (
    <div ref={ref} className="w-full">
      <svg width={width} height={rotate ? height + 26 : height} role="img" aria-label="Ustunli grafik">
        {[0, 0.5, 1].map((ratio) => {
          const y = padding.top + innerH - ratio * innerH;
          return (
            <g key={ratio}>
              <line x1={padding.left} x2={width - padding.right} y1={y} y2={y} stroke="rgb(var(--border))" strokeDasharray="3 3" />
              <text x={2} y={y + 4} fontSize="11" fill="rgb(var(--text-muted))">
                {Math.round(maxValue * ratio)}
              </text>
            </g>
          );
        })}

        {data.map((point, index) => {
          const barHeight = (point.value / maxValue) * innerH;
          const x = padding.left + index * slot + (slot - barWidth) / 2;
          const y = padding.top + innerH - barHeight;
          const labelX = x + barWidth / 2;
          return (
            <g key={point.label}>
              <rect x={x} y={y} width={barWidth} height={Math.max(barHeight, 1)} rx="4" fill="rgb(var(--brand))" opacity={0.9}>
                <title>{`${point.label}: ${point.value}`}</title>
              </rect>
              {rotate ? (
                <text
                  x={labelX}
                  y={padding.top + innerH + 12}
                  fontSize="11"
                  fill="rgb(var(--text-muted))"
                  textAnchor="end"
                  transform={`rotate(-45 ${labelX} ${padding.top + innerH + 12})`}
                >
                  {truncate(point.label, 16)}
                </text>
              ) : (
                <text x={labelX} y={height - 9} fontSize="11" textAnchor="middle" fill="rgb(var(--text-muted))">
                  {truncate(point.label, 10)}
                </text>
              )}
            </g>
          );
        })}
      </svg>
    </div>
  );
}
