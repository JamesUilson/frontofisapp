import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Heart } from "lucide-react";
import { useTranslation } from "react-i18next";

import { likeApi } from "@/lib/analytics";
import { cn } from "@/lib/utils";

interface Props {
  type: "news" | "media";
  id: number;
  initialLikes?: number;
  className?: string;
}

export function LikeButton({ type, id, initialLikes = 0, className }: Props) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();

  const { data } = useQuery({
    queryKey: ["like", type, id],
    queryFn: () => likeApi.state(type, id),
    initialData: { likes: initialLikes, liked: false },
    staleTime: 30_000,
  });

  const toggle = useMutation({
    mutationFn: () => likeApi.toggle(type, id),
    onSuccess: (result) => queryClient.setQueryData(["like", type, id], result),
  });

  return (
    <button
      type="button"
      onClick={() => toggle.mutate()}
      disabled={toggle.isPending}
      title={t("site.like.hint")}
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-sm font-medium transition-colors",
        data.liked
          ? "border-red-200 bg-red-50 text-red-600"
          : "border-[rgb(var(--border))] text-[rgb(var(--text-muted))] hover:border-red-200 hover:text-red-600",
        className,
      )}
      aria-pressed={data.liked}
    >
      <Heart className={cn("h-4 w-4 transition-transform", data.liked && "fill-current scale-110")} aria-hidden />
      {data.likes}
    </button>
  );
}
