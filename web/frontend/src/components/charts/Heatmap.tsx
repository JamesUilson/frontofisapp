/** Faollik issiqlik xaritasi: hafta kuni × soat. */
import { useTranslation } from "react-i18next";

interface Cell {
  day: number;
  hour: number;
  value: number;
}

const DAYS = ["Du", "Se", "Cho", "Pay", "Ju", "Sha", "Yak"];

export function Heatmap({ cells }: { cells: Cell[] }) {
  const { t } = useTranslation();
  const map = new Map(cells.map((cell) => [`${cell.day}-${cell.hour}`, cell.value]));
  const max = Math.max(...cells.map((cell) => cell.value), 1);

  return (
    <div className="overflow-x-auto">
      <div className="min-w-[560px]">
        <div className="mb-1.5 flex pl-10">
          {Array.from({ length: 24 }).map((_, hour) => (
            <span key={hour} className="flex-1 text-center text-[11px] text-[rgb(var(--text-muted))]">
              {hour % 3 === 0 ? `${hour}h` : ""}
            </span>
          ))}
        </div>

        {DAYS.map((day, dayIndex) => (
          <div key={day} className="mb-1 flex items-center gap-2">
            <span className="w-8 shrink-0 text-[11px] text-[rgb(var(--text-muted))]">{day}</span>
            <div className="flex flex-1 gap-[3px]">
              {Array.from({ length: 24 }).map((_, hour) => {
                const value = map.get(`${dayIndex}-${hour}`) ?? 0;
                const intensity = value / max;
                return (
                  <span
                    key={hour}
                    title={`${day} ${hour}:00 — ${value}`}
                    className="h-5 flex-1 rounded-[4px] transition-transform hover:scale-110"
                    style={{
                      background:
                        value === 0
                          ? "rgb(var(--surface-muted))"
                          : `color-mix(in srgb, #5dcaa5 ${100 - intensity * 100}%, #7f77dd ${intensity * 100}%)`,
                      opacity: value === 0 ? 1 : 0.35 + intensity * 0.65,
                    }}
                  />
                );
              })}
            </div>
          </div>
        ))}

        <div className="mt-3 flex items-center justify-end gap-2 text-[11px] uppercase tracking-wide text-[rgb(var(--text-muted))]">
          {t("admin.analytics.less")}
          <span
            className="h-2.5 w-28 rounded-full"
            style={{ background: "linear-gradient(90deg, #d8f3e9, #5dcaa5, #7f77dd)" }}
            aria-hidden
          />
          {t("admin.analytics.more")}
        </div>
      </div>
    </div>
  );
}
