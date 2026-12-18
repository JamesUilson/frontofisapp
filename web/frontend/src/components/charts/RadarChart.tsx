/** Radar diagramma — joriy davrni oldingisi bilan solishtirish. */
interface Axis {
  label: string;
  current: number;
  previous: number;
}

export function RadarChart({ axes, size = 260 }: { axes: Axis[]; size?: number }) {
  if (axes.length < 3) return null;

  const center = size / 2;
  const radius = center - 42;
  const step = (Math.PI * 2) / axes.length;

  const pointAt = (index: number, ratio: number) => {
    const angle = index * step - Math.PI / 2;
    return {
      x: center + Math.cos(angle) * radius * Math.max(0.02, Math.min(ratio, 1)),
      y: center + Math.sin(angle) * radius * Math.max(0.02, Math.min(ratio, 1)),
    };
  };

  const polygon = (key: "current" | "previous") =>
    axes
      .map((axis, index) => {
        const point = pointAt(index, axis[key] / 100);
        return `${point.x.toFixed(1)},${point.y.toFixed(1)}`;
      })
      .join(" ");

  return (
    <div className="flex justify-center">
      <svg width={size} height={size} role="img" aria-label="Samaradorlik radari">
        {[0.25, 0.5, 0.75, 1].map((ratio) => (
          <polygon
            key={ratio}
            points={axes
              .map((_, index) => {
                const point = pointAt(index, ratio);
                return `${point.x.toFixed(1)},${point.y.toFixed(1)}`;
              })
              .join(" ")}
            fill="none"
            stroke="rgb(var(--border))"
          />
        ))}

        {axes.map((_, index) => {
          const point = pointAt(index, 1);
          return <line key={index} x1={center} y1={center} x2={point.x} y2={point.y} stroke="rgb(var(--border))" />;
        })}

        <polygon points={polygon("previous")} fill="#7f77dd" fillOpacity="0.18" stroke="#7f77dd" strokeWidth="2" />
        <polygon points={polygon("current")} fill="#1d9e75" fillOpacity="0.22" stroke="#1d9e75" strokeWidth="2" />

        {axes.map((axis, index) => {
          const angle = index * step - Math.PI / 2;
          const x = center + Math.cos(angle) * (radius + 18);
          const y = center + Math.sin(angle) * (radius + 18);
          const anchor = Math.abs(Math.cos(angle)) < 0.3 ? "middle" : Math.cos(angle) > 0 ? "start" : "end";
          return (
            <text key={axis.label} x={x} y={y + 4} fontSize="11" textAnchor={anchor} fill="rgb(var(--text-muted))">
              {axis.label}
            </text>
          );
        })}
      </svg>
    </div>
  );
}
