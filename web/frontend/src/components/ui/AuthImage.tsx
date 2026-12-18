import { ImageOff } from "lucide-react";
import { useEffect, useState } from "react";

import { http } from "@/lib/api";
import { cn } from "@/lib/utils";

interface Props {
  /** API manzili: `/api/v1/...` yoki `/...` ko'rinishida */
  src: string;
  alt: string;
  className?: string;
}

/**
 * Avtorizatsiya talab qiladigan rasmni ko'rsatadi.
 *
 * Oddiy `<img>` tegi so'rovga kirish kalitini qo'shmaydi — shu sababli
 * himoyalangan rasmlar 401 bilan qaytadi. Bu komponent rasmni kalit bilan
 * yuklab olib, brauzer uchun vaqtinchalik havolaga aylantiradi.
 */
export function AuthImage({ src, alt, className }: Props) {
  const [url, setUrl] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let objectUrl: string | null = null;
    let active = true;
    setUrl(null);
    setFailed(false);

    http
      .get<Blob>(src.replace(/^\/api\/v1/, ""), { responseType: "blob" })
      .then((response) => {
        if (!active) return;
        objectUrl = URL.createObjectURL(response.data);
        setUrl(objectUrl);
      })
      .catch(() => {
        if (active) setFailed(true);
      });

    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [src]);

  if (failed) {
    return (
      <span
        className={cn(
          "flex items-center justify-center bg-[rgb(var(--surface-muted))] text-[rgb(var(--text-muted))]",
          className,
        )}
      >
        <ImageOff className="h-6 w-6" aria-hidden />
      </span>
    );
  }

  if (!url) {
    return <span className={cn("block animate-pulse bg-[rgb(var(--surface-muted))]", className)} />;
  }

  return <img src={url} alt={alt} className={className} />;
}
