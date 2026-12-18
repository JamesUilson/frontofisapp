import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { adminApi, errorMessage } from "@/lib/api";

type Entity = "users" | "reports" | "tasks" | "reception" | "news" | "announcements";
type RowId = string | number;

/** Jadvallardagi ommaviy tanlash va amallar uchun umumiy mantiq. */
export function useBulk(entity: Entity, invalidateKeys: string[]) {
  const queryClient = useQueryClient();
  const [selected, setSelected] = useState<RowId[]>([]);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: ({ action, reason }: { action: string; reason?: string | null }) =>
      adminApi.bulk(entity, selected, action, reason),
    onSuccess: (data) => {
      setMessage(data.detail);
      setSelected([]);
      invalidateKeys.forEach((key) => void queryClient.invalidateQueries({ queryKey: [key] }));
      void queryClient.invalidateQueries({ queryKey: ["admin-dashboard"] });
    },
    onError: (err) => setError(errorMessage(err)),
  });

  return {
    selected,
    setSelected,
    clear: () => setSelected([]),
    run: (action: string, reason?: string | null) => {
      setError(null);
      setMessage(null);
      mutation.mutate({ action, reason });
    },
    isPending: mutation.isPending,
    message,
    error,
    dismiss: () => {
      setMessage(null);
      setError(null);
    },
  };
}
