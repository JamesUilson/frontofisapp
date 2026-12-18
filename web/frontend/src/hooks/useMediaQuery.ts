import { useEffect, useState } from "react";

/** CSS media so'rovi mos kelishini kuzatadi (masalan, telefon ekrani). */
export function useMediaQuery(query: string): boolean {
  const get = () => typeof window !== "undefined" && Boolean(window.matchMedia?.(query).matches);
  const [matches, setMatches] = useState(get);
  useEffect(() => {
    const media = window.matchMedia?.(query);
    if (!media) return;
    const update = () => setMatches(media.matches);
    update();
    media.addEventListener?.("change", update);
    return () => media.removeEventListener?.("change", update);
  }, [query]);
  return matches;
}

/** Telefon (640px dan tor) */
export const useIsMobile = () => useMediaQuery("(max-width: 639px)");
