import {
  Building2,
  CheckCircle2,
  FileText,
  GraduationCap,
  HeartHandshake,
  MapPinned,
  Network,
  Users,
  type LucideIcon,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { Container } from "@/components/ui/Container";
import { cn, formatNumber } from "@/lib/utils";
import type { SiteStat } from "@/types/api";

const ICONS: Record<string, LucideIcon> = {
  building: Building2,
  users: Users,
  heart: HeartHandshake,
  "file-text": FileText,
  "check-circle": CheckCircle2,
  graduation: GraduationCap,
  map: MapPinned,
  network: Network,
};

/** Ekranga kirganda 0 dan qiymatgacha sanaydi. */
function useCountUp(target: number, duration = 1400) {
  const [value, setValue] = useState(0);
  const ref = useRef<HTMLDivElement>(null);
  const started = useRef(false);

  useEffect(() => {
    const node = ref.current;
    if (!node) return;

    const observer = new IntersectionObserver(
      ([entry]) => {
        if (!entry.isIntersecting || started.current) return;
        started.current = true;

        if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
          setValue(target);
          return;
        }
        const start = performance.now();
        const tick = (now: number) => {
          const progress = Math.min((now - start) / duration, 1);
          setValue(Math.round(target * (1 - Math.pow(1 - progress, 3))));
          if (progress < 1) requestAnimationFrame(tick);
        };
        requestAnimationFrame(tick);
      },
      { threshold: 0.4 },
    );

    observer.observe(node);
    return () => observer.disconnect();
  }, [target, duration]);

  return { value, ref };
}

function StatCard({ stat }: { stat: SiteStat }) {
  const numeric = Number(String(stat.value).replace(/\D/g, "")) || 0;
  const { value, ref } = useCountUp(numeric);
  const Icon = ICONS[stat.icon ?? ""] ?? Building2;

  return (
    <div ref={ref} className="flex items-center gap-3 bg-brand-700 px-3 py-5 text-white sm:gap-4 sm:px-4 sm:py-6">
      <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-lg bg-white/10 text-gold-400">
        <Icon className="h-6 w-6" aria-hidden />
      </span>
      <span>
        <span className="block font-display text-2xl font-extrabold leading-none sm:text-3xl">
          {formatNumber(value)}
          {stat.suffix}
        </span>
        <span className="mt-1 block text-xs text-white/70 sm:text-sm">{stat.label}</span>
      </span>
    </div>
  );
}

export function StatsBand({ stats }: { stats: SiteStat[] }) {
  if (!stats.length) return null;

  return (
    <section className="bg-brand-700">
      <Container>
        <div
          className={cn(
            "grid grid-cols-2 gap-px bg-white/10 sm:grid-cols-3",
            stats.length >= 6 ? "xl:grid-cols-6" : "lg:grid-cols-5",
          )}
        >
          {stats.map((stat) => (
            <StatCard key={stat.key} stat={stat} />
          ))}
        </div>
      </Container>
    </section>
  );
}
