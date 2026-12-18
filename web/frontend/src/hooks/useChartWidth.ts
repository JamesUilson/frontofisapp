import { useEffect, useRef, useState } from "react";

/**
 * Grafikni konteynerning HAQIQIY piksel kengligida chizish uchun.
 *
 * Muhim: SVG `viewBox` bilan cho'zilganda ichidagi matnlar ham cho'ziladi va
 * shrift o'lchami boshqa interfeysga nisbatan bir necha barobar katta ko'rinadi.
 * Shuning uchun barcha grafiklar o'lchangan kenglikda, shriftlari esa px da
 * qat'iy belgilangan holda chiziladi.
 */
export function useChartWidth(fallback = 640) {
  const ref = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(fallback);

  useEffect(() => {
    const node = ref.current;
    if (!node) return;

    const update = () => setWidth(Math.max(240, Math.round(node.clientWidth)));
    update();

    const observer = new ResizeObserver(update);
    observer.observe(node);
    return () => observer.disconnect();
  }, []);

  return { ref, width };
}

/** Uzun yorliqni belgilangan uzunlikda qisqartirish. */
export function truncate(value: string, max = 14) {
  return value.length > max ? `${value.slice(0, max - 1)}…` : value;
}
