/** Halqasimon diagramma — holatlar taqsimoti uchun. */
interface Slice {
  label: string;
  value: number;
}

const PALETTE = ["#004387", "#0a5aa8", "#4a8fd4", "#c8a45c", "#1d9e75", "#d85a30", "#7f77dd"];

export function DonutChart({ data, size = 168, unit }: { data: Slice[]; size?: number; unit?: string }) {
  const total = data.reduce((sum, item) => sum + item.value, 0);

  if (!total) {
    return (
      <div className="flex h-[168px] items-center justify-center text-sm text-[rgb(var(--text-muted))]">
        —
      </div>
    );
  }

  const radius = size / 2 - 12;
  const circumference = 2 * Math.PI * radius;
  let offset = 0;

  return (
    <div className="flex flex-wrap items-center gap-5">
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} role="img" aria-label="Taqsimot">
        <g transform={`rotate(-90 ${size / 2} ${size / 2})`}>
          {data.map((item, index) => {
            const fraction = item.value / total;
            const dash = fraction * circumference;
            const element = (
              <circle
                key={item.label}
                cx={size / 2}
                cy={size / 2}
                r={radius}
                fill="none"
                stroke={PALETTE[index % PALETTE.length]}
                strokeWidth={18}
                strokeDasharray={`${dash} ${circumference - dash}`}
                strokeDashoffset={-offset}
              >
                <title>{`${item.label}: ${item.value}`}</title>
              </circle>
            );
            offset += dash;
            return element;
          })}
        </g>
        <text
          x="50%"
          y="47%"
          textAnchor="middle"
          className="fill-[rgb(var(--text))] font-display"
          fontSize="22"
          fontWeight="800"
        >
          {total}
        </text>
        <text x="50%" y="60%" textAnchor="middle" fill="rgb(var(--text-muted))" fontSize="10">
          {unit ?? "jami"}
        </text>
      </svg>

      <ul className="min-w-[140px] flex-1 space-y-1.5">
        {data.map((item, index) => (
          <li key={item.label} className="flex items-center gap-2 text-sm">
            <span
              className="h-2.5 w-2.5 shrink-0 rounded-sm"
              style={{ background: PALETTE[index % PALETTE.length] }}
              aria-hidden
            />
            <span className="min-w-0 flex-1 truncate text-[rgb(var(--text-muted))]">{item.label}</span>
            <span className="font-semibold">{item.value}</span>
            <span className="w-10 text-right text-xs text-[rgb(var(--text-muted))]">
              {Math.round((item.value / total) * 100)}%
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
