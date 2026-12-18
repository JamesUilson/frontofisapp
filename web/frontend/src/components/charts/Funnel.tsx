/** Voronka — hisobot bosqichlari bo'yicha yo'qotishlarni ko'rsatadi. */
interface Step {
  label: string;
  value: number;
}

export function Funnel({ steps }: { steps: Step[] }) {
  const max = Math.max(...steps.map((step) => step.value), 1);

  return (
    <ul className="space-y-2">
      {steps.map((step, index) => {
        const width = Math.max((step.value / max) * 100, 6);
        const previous = index > 0 ? steps[index - 1].value : step.value;
        const drop = previous ? Math.round((1 - step.value / previous) * 100) : 0;

        return (
          <li key={step.label} className="flex items-center gap-3">
            <span className="w-40 shrink-0 text-sm text-[rgb(var(--text-muted))]">{step.label}</span>
            <span className="flex-1">
              <span
                className="flex h-8 items-center justify-end rounded-md bg-brand-600 px-2 text-xs font-bold text-white transition-all"
                style={{ width: `${width}%`, opacity: 1 - index * 0.15 }}
              >
                {step.value}
              </span>
            </span>
            <span className="w-14 shrink-0 text-right text-xs text-[rgb(var(--text-muted))]">
              {index > 0 && drop > 0 ? `−${drop}%` : ""}
            </span>
          </li>
        );
      })}
    </ul>
  );
}
