/**
 * Viloyat tumanlari xaritasi va Sektor B jamoalari.
 *
 * Viloyat tanlanganda respublika xaritasi o'rniga shu viloyatning tumanlari
 * chiziladi: jamoasi bor tumanlar to'qroq rangda. Tuman bosilsa — yon panelda
 * uning koordinatorlari, aks holda — viloyatdagi tuman bosh koordinatorlari.
 */
import { ArrowLeft, Building2, Crown, Users } from "lucide-react";
import { useLayoutEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { cn, mediaUrl } from "@/lib/utils";
import type { MapDistrict, MapPerson, RegionDistrictMap } from "@/types/sector";

const FILL = {
  empty: "#dfe7f1",
  emptyHover: "#c9d7e8",
  has: "#9db9dc",
  hasHover: "#5d8fc8",
  active: "#004387",
};

interface MapProps {
  data: RegionDistrictMap;
  selected: string | null;
  onSelect: (key: string | null) => void;
  onBack: () => void;
}

interface Box {
  x: number;
  y: number;
  width: number;
  height: number;
}

export function DistrictMap({ data, selected, onSelect, onBack }: MapProps) {
  const { t } = useTranslation();
  const groupRef = useRef<SVGGElement>(null);
  const [frame, setFrame] = useState<string | null>(null);
  const [boxes, setBoxes] = useState<Record<string, Box>>({});
  const [hovered, setHovered] = useState<string | null>(null);
  const [tooltip, setTooltip] = useState<{ x: number; y: number } | null>(null);

  const shapes = useMemo(() => data.districts.filter((d) => d.path), [data]);
  const hoveredDistrict = hovered ? shapes.find((d) => d.key === hovered) : null;

  // Shakllar egallagan joyga moslab kesish (fayldagi viewBox ancha keng)
  useLayoutEffect(() => {
    const group = groupRef.current;
    if (!group) return;
    try {
      const all = group.getBBox();
      const pad = Math.max(all.width, all.height) * 0.03;
      setFrame(`${all.x - pad} ${all.y - pad} ${all.width + pad * 2} ${all.height + pad * 2}`);
      const next: Record<string, Box> = {};
      group.querySelectorAll<SVGPathElement>("path[data-key]").forEach((node) => {
        const b = node.getBBox();
        next[node.dataset.key ?? ""] = { x: b.x, y: b.y, width: b.width, height: b.height };
      });
      setBoxes(next);
    } catch {
      setFrame(null);
    }
  }, [shapes]);

  const viewBox = frame ?? data.view_box ?? "0 0 919 659";
  const span = Number(viewBox.split(" ")[2]) || 919;
  const fontSize = span * 0.03;

  const fillOf = (district: MapDistrict) => {
    if (district.key === selected) return FILL.active;
    const has = district.members.length > 0;
    if (district.key === hovered) return has ? FILL.hasHover : FILL.emptyHover;
    return has ? FILL.has : FILL.empty;
  };

  return (
    <div>
      <div className="mb-2 flex items-center gap-2">
        <button
          type="button"
          onClick={onBack}
          className="inline-flex items-center gap-1.5 rounded-md border border-[rgb(var(--border))] px-2.5 py-1.5 text-xs font-semibold transition-colors hover:border-brand-600 hover:text-brand-600"
        >
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden />
          {t("districtMap.back")}
        </button>
        <h3 className="min-w-0 flex-1 truncate font-display text-base font-bold">{data.name}</h3>
      </div>

      <div
        className="relative w-full"
        onMouseLeave={() => {
          setHovered(null);
          setTooltip(null);
        }}
      >
        <svg
          viewBox={viewBox}
          className="max-h-[460px] w-full"
          role="img"
          aria-label={t("districtMap.aria", { region: data.name })}
          onMouseMove={(event) => {
            const bounds = event.currentTarget.getBoundingClientRect();
            setTooltip({ x: event.clientX - bounds.left, y: event.clientY - bounds.top });
          }}
        >
          <g ref={groupRef}>
            {shapes.map((district) => (
              <path
                key={district.key}
                data-key={district.key}
                d={district.path ?? ""}
                fill={fillOf(district)}
                stroke="#ffffff"
                strokeWidth={1.2}
                vectorEffect="non-scaling-stroke"
                strokeLinejoin="round"
                className="cursor-pointer transition-[fill] duration-200"
                onClick={() => onSelect(district.key === selected ? null : district.key)}
                onMouseEnter={() => setHovered(district.key)}
              >
                <title>{district.name}</title>
              </path>
            ))}
          </g>
          {shapes.map((district) => {
            const box = boxes[district.key];
            const count = district.members.length;
            if (!box || count === 0 || box.width < span * 0.06 || box.height < span * 0.04) return null;
            return (
              <text
                key={`n-${district.key}`}
                x={box.x + box.width / 2}
                y={box.y + box.height / 2}
                textAnchor="middle"
                dominantBaseline="middle"
                fontSize={fontSize}
                fontWeight="700"
                fill={district.key === selected ? "#ffffff" : "#00305f"}
                className="pointer-events-none select-none"
              >
                {count}
              </text>
            );
          })}
        </svg>

        {hoveredDistrict && tooltip && (
          <div
            className="pointer-events-none absolute z-10 -translate-x-1/2 -translate-y-[140%] whitespace-nowrap rounded-md bg-ink-900 px-2.5 py-1.5 text-xs font-medium text-white shadow-pop"
            style={{ left: tooltip.x, top: tooltip.y }}
          >
            {hoveredDistrict.name}
            <span className="ml-1.5 opacity-70">
              {t("districtMap.people", { count: hoveredDistrict.members.length })}
            </span>
          </div>
        )}
      </div>

      <div className="mt-2 flex flex-wrap items-center gap-4 text-xs text-[rgb(var(--text-muted))]">
        {[
          { color: FILL.has, label: t("districtMap.legendHas") },
          { color: FILL.empty, label: t("districtMap.legendNone") },
          { color: FILL.active, label: t("districtMap.legendSelected") },
        ].map((item) => (
          <span key={item.label} className="inline-flex items-center gap-1.5">
            <span className="h-3 w-3 rounded-sm border border-white" style={{ background: item.color }} aria-hidden />
            {item.label}
          </span>
        ))}
      </div>
    </div>
  );
}

function Avatar({ person, size = "md" }: { person: MapPerson; size?: "sm" | "md" }) {
  const photo = mediaUrl(person.avatar);
  const cls = size === "sm" ? "h-8 w-8 text-[11px]" : "h-10 w-10 text-xs";
  if (photo) return <img src={photo} alt="" loading="lazy" className={cn("shrink-0 rounded-full object-cover", cls)} />;
  const initials = person.full_name
    .split(" ")
    .slice(0, 2)
    .map((word) => word.charAt(0))
    .join("")
    .toUpperCase();
  return (
    <span className={cn("flex shrink-0 items-center justify-center rounded-full bg-brand-50 font-bold text-brand-700", cls)}>
      {initials}
    </span>
  );
}

interface PanelProps {
  data: RegionDistrictMap;
  selected: string | null;
  onSelect: (key: string | null) => void;
}

/** Yon panel: tuman bosh koordinatorlari yoki tanlangan tuman jamoasi. */
export function DistrictPanel({ data, selected, onSelect }: PanelProps) {
  const { t } = useTranslation();
  const district = selected ? data.districts.find((d) => d.key === selected) : null;
  const units = data.districts.filter((d) => d.unit_id !== null);
  const covered = units.filter((d) => d.members.length > 0).length;

  if (district) {
    return (
      <div>
        <button
          type="button"
          onClick={() => onSelect(null)}
          className="mb-3 inline-flex items-center gap-1.5 text-xs font-semibold text-brand-600 hover:underline"
        >
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden />
          {t("districtMap.allChiefs")}
        </button>
        <div className="mb-3 flex items-start gap-2">
          <Building2 className="mt-0.5 h-5 w-5 shrink-0 text-brand-600" aria-hidden />
          <div className="min-w-0">
            <h3 className="font-display text-base font-bold leading-snug">{district.name}</h3>
            <p className="text-xs text-[rgb(var(--text-muted))]">
              {t("districtMap.teamOf", { count: district.members.length })}
            </p>
          </div>
        </div>
        {district.members.length === 0 ? (
          <p className="rounded-md bg-[rgb(var(--surface-muted))] px-3 py-6 text-center text-sm text-[rgb(var(--text-muted))]">
            {t("districtMap.noTeam")}
          </p>
        ) : (
          <ul className="max-h-[440px] space-y-1.5 overflow-y-auto pr-1">
            {district.members.map((person, index) => (
              <li
                key={`${person.full_name}-${index}`}
                className={cn(
                  "flex items-center gap-3 rounded-md px-2.5 py-2",
                  person.is_chief ? "bg-amber-50 ring-1 ring-amber-200" : "bg-[rgb(var(--surface-muted))]",
                )}
              >
                <Avatar person={person} />
                <div className="min-w-0 flex-1">
                  <p className="flex items-center gap-1.5 text-sm font-semibold leading-snug">
                    <span className="truncate">{person.full_name}</span>
                    {person.is_chief && <Crown className="h-3.5 w-3.5 shrink-0 text-amber-500" aria-hidden />}
                  </p>
                  {person.position && (
                    <p className="text-xs leading-snug text-[rgb(var(--text-muted))]">{person.position}</p>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
    );
  }

  return (
    <div>
      <div className="mb-3 flex items-baseline justify-between gap-2">
        <h3 className="font-display text-base font-bold">{t("districtMap.chiefs")}</h3>
        <span className="text-xs text-[rgb(var(--text-muted))]">
          {t("districtMap.coverage", { covered, total: units.length })}
        </span>
      </div>
      <ul className="max-h-[440px] space-y-1 overflow-y-auto pr-1">
        {units.map((row) => (
          <li key={row.key}>
            <button
              type="button"
              onClick={() => onSelect(row.key)}
              className="flex w-full items-center gap-3 rounded-md px-2.5 py-2 text-left transition-colors hover:bg-brand-50/60"
            >
              {row.chief ? (
                <Avatar person={row.chief} size="sm" />
              ) : (
                <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[rgb(var(--surface-muted))] text-[rgb(var(--text-muted))]">
                  <Building2 className="h-4 w-4" aria-hidden />
                </span>
              )}
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-semibold text-brand-700">{row.name}</span>
                <span className="block truncate text-xs text-[rgb(var(--text-muted))]">
                  {row.chief ? row.chief.full_name : row.members.length ? t("districtMap.noChief") : t("districtMap.noTeamShort")}
                </span>
              </span>
              {row.members.length > 0 && (
                <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-brand-50 px-2 py-0.5 text-[11px] font-semibold text-brand-700">
                  <Users className="h-3 w-3" aria-hidden />
                  {row.members.length}
                </span>
              )}
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
