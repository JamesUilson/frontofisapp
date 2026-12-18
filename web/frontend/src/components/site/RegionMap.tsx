/**
 * Interaktiv xarita — O'zbekiston hududlari.
 *
 * Asosiy manba: `/static/maps/uzbekistan.svg` (har bir shaklda `data-code="01"`
 * atributi bo'lishi kerak). Fayl mavjud bo'lmasa, `data/uzbekistanRegions.ts`
 * dagi soddalashtirilgan shakllarga qaytiladi — shu tariqa sayt hech qachon
 * bo'sh joy ko'rsatmaydi.
 */
import { useEffect, useMemo, useRef, useState } from "react";

import { REGION_SHAPES, UZ_BOUNDS } from "@/data/uzbekistanRegions";
import { cn } from "@/lib/utils";
import type { RegionMapItem } from "@/types/api";

interface Shape {
  code: string;
  title: string | null;
  d: string;
}

/** Boshqa hudud ichidagi kichik hududlar — alohida belgi bilan ko'rsatiladi */
const ENCLAVES = ["01"];

const FALLBACK_WIDTH = 1000;
const FALLBACK_HEIGHT = 520;

const FILL = {
  empty: "#dfe7f1",
  emptyHover: "#c9d7e8",
  has: "#9db9dc",
  hasHover: "#5d8fc8",
  active: "#004387",
};

function project([lon, lat]: [number, number]): [number, number] {
  const { minLon, maxLon, minLat, maxLat } = UZ_BOUNDS;
  return [
    ((lon - minLon) / (maxLon - minLon)) * FALLBACK_WIDTH,
    ((maxLat - lat) / (maxLat - minLat)) * FALLBACK_HEIGHT,
  ];
}

function smoothPath(points: [number, number][]): string {
  const p = points.map(project);
  if (p.length < 3) return "";
  const at = (index: number) => p[(index + p.length) % p.length];

  let d = `M${at(0)[0].toFixed(1)},${at(0)[1].toFixed(1)}`;
  for (let i = 0; i < p.length; i += 1) {
    const [x0, y0] = at(i - 1);
    const [x1, y1] = at(i);
    const [x2, y2] = at(i + 1);
    const [x3, y3] = at(i + 2);
    d += ` C${(x1 + (x2 - x0) / 6).toFixed(1)},${(y1 + (y2 - y0) / 6).toFixed(1)} ${(x2 - (x3 - x1) / 6).toFixed(1)},${(y2 - (y3 - y1) / 6).toFixed(1)} ${x2.toFixed(1)},${y2.toFixed(1)}`;
  }
  return `${d}Z`;
}

/** Rasmiy SVG xaritani yuklab, shakllarga ajratadi. */
function useMapShapes() {
  const [state, setState] = useState<{ viewBox: string; shapes: Shape[] } | null>(null);

  useEffect(() => {
    let cancelled = false;

    fetch("/static/maps/uzbekistan.svg")
      .then((response) => (response.ok ? response.text() : null))
      .then((text) => {
        if (cancelled || !text || !text.includes("data-code")) return;

        const doc = new DOMParser().parseFromString(text, "image/svg+xml");
        const svg = doc.querySelector("svg");
        if (!svg) return;

        const shapes: Shape[] = Array.from(svg.querySelectorAll<SVGPathElement>("path[data-code]")).map(
          (node) => ({
            code: node.getAttribute("data-code") ?? "",
            title: node.getAttribute("data-title"),
            d: node.getAttribute("d") ?? "",
          }),
        );

        if (shapes.length) {
          setState({ viewBox: svg.getAttribute("viewBox") ?? "0 0 793 517", shapes });
        }
      })
      .catch(() => undefined);

    return () => {
      cancelled = true;
    };
  }, []);

  return state;
}

interface Props {
  regions: RegionMapItem[];
  activeCode?: string | null;
  onSelect?: (code: string) => void;
  metric?: "members" | "employees" | "offices";
  showLabels?: boolean;
}

export function RegionMap({ regions, activeCode, onSelect, metric = "members", showLabels = true }: Props) {
  const official = useMapShapes();
  const byCode = useMemo(() => new Map(regions.map((region) => [region.code, region])), [regions]);
  const svgRef = useRef<SVGSVGElement>(null);

  const [hovered, setHovered] = useState<string | null>(null);
  const [tooltip, setTooltip] = useState<{ x: number; y: number } | null>(null);
  const [centers, setCenters] = useState<Record<string, { x: number; y: number; w: number }>>({});

  // Toshkent shahri viloyat ichida joylashgan — u eng oxirida (ustida) chiziladi,
  // aks holda Toshkent viloyati shakli uni yopib qo'yadi
  const shapes: Shape[] = useMemo(() => {
    const list = official
      ? official.shapes
      : REGION_SHAPES.map((shape) => ({ code: shape.code, title: null, d: smoothPath(shape.points) }));
    return [...list].sort((a, b) => Number(ENCLAVES.includes(a.code)) - Number(ENCLAVES.includes(b.code)));
  }, [official]);
  const viewBox = official?.viewBox ?? `0 0 ${FALLBACK_WIDTH} ${FALLBACK_HEIGHT}`;

  // Raqamlarni shakl markaziga joylash uchun o'lchamlarni hisoblaymiz
  useEffect(() => {
    const svg = svgRef.current;
    if (!svg) return;

    const next: Record<string, { x: number; y: number; w: number }> = {};
    svg.querySelectorAll<SVGPathElement>("path[data-code]").forEach((node) => {
      const code = node.getAttribute("data-code") ?? "";
      try {
        const box = node.getBBox();
        next[code] = { x: box.x + box.width / 2, y: box.y + box.height / 2, w: box.width };
      } catch {
        /* getBBox ba'zi brauzerlarda ko'rinmayotgan elementda xato beradi */
      }
    });
    setCenters(next);
  }, [shapes.length, official]);

  const fillOf = (code: string) => {
    const value = byCode.get(code)?.[metric] ?? 0;
    if (code === activeCode) return FILL.active;
    if (value > 0) return hovered === code ? FILL.hasHover : FILL.has;
    return hovered === code ? FILL.emptyHover : FILL.empty;
  };

  const hoveredRegion = hovered ? byCode.get(hovered) : null;
  const hoveredShape = hovered ? shapes.find((shape) => shape.code === hovered) : null;

  return (
    <div
      className="relative w-full"
      onMouseLeave={() => {
        setHovered(null);
        setTooltip(null);
      }}
    >
      <svg
        ref={svgRef}
        viewBox={viewBox}
        className="w-full"
        role="img"
        aria-label="O'zbekiston hududlari xaritasi"
        onMouseMove={(event) => {
          const bounds = event.currentTarget.getBoundingClientRect();
          setTooltip({ x: event.clientX - bounds.left, y: event.clientY - bounds.top });
        }}
      >
        {shapes.map((shape) => (
          <path
            key={shape.code}
            data-code={shape.code}
            d={shape.d}
            fill={fillOf(shape.code)}
            stroke="#ffffff"
            strokeWidth={official ? 0.9 : 2}
            strokeLinejoin="round"
            className="cursor-pointer transition-[fill] duration-200"
            onClick={() => onSelect?.(shape.code)}
            onMouseEnter={() => setHovered(shape.code)}
          />
        ))}

        {/* Kichik hudud (Toshkent shahri) — ko'rinadigan belgi va raqam */}
        {shapes
          .filter((shape) => ENCLAVES.includes(shape.code))
          .map((shape) => {
            const center = centers[shape.code];
            if (!center) return null;
            const value = byCode.get(shape.code)?.[metric] ?? 0;
            const radius = official ? 7 : 11;
            const labelX = center.x - (official ? 22 : 34);
            const labelY = center.y - (official ? 20 : 30);
            return (
              <g
                key={`enclave-${shape.code}`}
                className="cursor-pointer"
                onClick={() => onSelect?.(shape.code)}
                onMouseEnter={() => setHovered(shape.code)}
              >
                <circle cx={center.x} cy={center.y} r={radius + 6} fill="transparent" />
                <circle
                  cx={center.x}
                  cy={center.y}
                  r={radius}
                  fill={fillOf(shape.code) === FILL.empty ? FILL.has : fillOf(shape.code)}
                  stroke={shape.code === activeCode ? "#ffd166" : "#ffffff"}
                  strokeWidth={official ? 2 : 3}
                />
                {showLabels && (
                  <>
                    <line
                      x1={center.x - radius * 0.7}
                      y1={center.y - radius * 0.7}
                      x2={labelX + 6}
                      y2={labelY + 5}
                      stroke="#00305f"
                      strokeWidth={0.8}
                      className="pointer-events-none"
                    />
                    <text
                      x={labelX}
                      y={labelY}
                      textAnchor="middle"
                      dominantBaseline="middle"
                      fontSize={official ? 13 : 15}
                      fontWeight="700"
                      fill="#00305f"
                      className="pointer-events-none select-none"
                    >
                      {value}
                    </text>
                  </>
                )}
              </g>
            );
          })}

        {showLabels &&
          shapes.map((shape) => {
            const center = centers[shape.code];
            const value = byCode.get(shape.code)?.[metric] ?? 0;
            if (!center || center.w < 24 || ENCLAVES.includes(shape.code)) return null;

            return (
              <text
                key={`label-${shape.code}`}
                x={center.x}
                y={center.y}
                textAnchor="middle"
                dominantBaseline="middle"
                fontSize={official ? 13 : 15}
                fontWeight="700"
                fill={shape.code === activeCode ? "#ffffff" : value > 0 ? "#00305f" : "#93a7bd"}
                className="pointer-events-none select-none"
              >
                {value}
              </text>
            );
          })}
      </svg>

      {hoveredRegion && tooltip && (
        <div
          className="pointer-events-none absolute z-10 -translate-x-1/2 -translate-y-[140%] whitespace-nowrap rounded-md bg-ink-900 px-2.5 py-1.5 text-xs font-medium text-white shadow-pop"
          style={{ left: tooltip.x, top: tooltip.y }}
        >
          {hoveredRegion.name ?? hoveredShape?.title}
          <span className="ml-1.5 opacity-70">
            {hoveredRegion[metric] ?? 0}
          </span>
        </div>
      )}
    </div>
  );
}

/** Xarita legendasi. */
export function MapLegend({ labels }: { labels: { none: string; has: string; selected: string } }) {
  return (
    <div className="flex flex-wrap items-center gap-4 text-xs text-[rgb(var(--text-muted))]">
      {[
        { color: FILL.empty, label: labels.none },
        { color: FILL.has, label: labels.has },
        { color: FILL.active, label: labels.selected },
      ].map((item) => (
        <span key={item.label} className="inline-flex items-center gap-1.5">
          <span className="h-3 w-3 rounded-sm border border-white" style={{ background: item.color }} aria-hidden />
          {item.label}
        </span>
      ))}
    </div>
  );
}

/** Ko'rsatkich tanlagich. */
export function MapMetricSwitch({
  metric,
  onChange,
  labels,
}: {
  metric: string;
  onChange: (value: "members" | "employees" | "offices") => void;
  labels: Record<string, string>;
}) {
  return (
    <div className="flex rounded-md border border-[rgb(var(--border))] p-0.5">
      {(["members", "employees", "offices"] as const).map((item) => (
        <button
          key={item}
          type="button"
          onClick={() => onChange(item)}
          className={cn(
            "rounded px-3 py-1.5 text-xs font-medium transition-colors",
            metric === item ? "bg-brand-600 text-white" : "text-[rgb(var(--text-muted))] hover:text-brand-600",
          )}
        >
          {labels[item]}
        </button>
      ))}
    </div>
  );
}
