import { useChartWidth, truncate } from "@/hooks/useChartWidth";

interface Group {
  label: string;
  values: number[];
}

/** Guruhlangan ustunlar — masalan hudud kesimida «topshirilgan / tasdiqlangan». */
export function GroupedBarChart({
  groups,
  series,
  height = 260,
}: {
  groups: Group[];
  series: { label: string; color: string }[];
  height?: number;
}) {
  const { ref, width } = useChartWidth();
  if (!groups.length) return <div ref={ref} />;

  const padding = { top: 16, right: 12, bottom: 56, left: 38 };
  const innerW = Math.max(width - padding.left - padding.right, 40);
  const innerH = height - padding.top - padding.bottom;
  const max = Math.max(...groups.flatMap((group) => group.values), 1);

  const slot = innerW / groups.length;
  const barWidth = Math.min(16, Math.max((slot - 10) / series.length, 4));

  return (
    <div ref={ref} className="w-full">
      <svg width={width} height={height} role="img" aria-label="Taqqoslash">
        {[0, 0.5, 1].map((ratio) => {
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

        {groups.map((group, groupIndex) => {
          const groupX = padding.left + groupIndex * slot;
          const totalWidth = barWidth * series.length + 2 * (series.length - 1);
          const startX = groupX + (slot - totalWidth) / 2;

          return (
            <g key={group.label}>
              {group.values.map((value, index) => {
                const barHeight = (value / max) * innerH;
                const x = startX + index * (barWidth + 2);
                return (
                  <rect
                    key={index}
                    x={x}
                    y={padding.top + innerH - barHeight}
                    width={barWidth}
                    height={Math.max(barHeight, 1)}
                    rx="3"
                    fill={series[index].color}
                  >
                    <title>{`${group.label} · ${series[index].label}: ${value}`}</title>
                  </rect>
                );
              })}
              <text
                x={groupX + slot / 2}
                y={padding.top + innerH + 14}
                fontSize="11"
                fill="rgb(var(--text-muted))"
                textAnchor="end"
                transform={`rotate(-40 ${groupX + slot / 2} ${padding.top + innerH + 14})`}
              >
                {truncate(group.label, 18)}
              </text>
            </g>
          );
        })}
      </svg>

      <ul className="mt-1 flex flex-wrap gap-4">
        {series.map((item) => (
          <li key={item.label} className="flex items-center gap-1.5 text-xs text-[rgb(var(--text-muted))]">
            <span className="h-2.5 w-2.5 rounded-full" style={{ background: item.color }} aria-hidden />
            {item.label}
          </li>
        ))}
      </ul>
    </div>
  );
}
