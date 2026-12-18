import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { attendanceApi, cabinetApi, teamApi, certificateApi } from "@/lib/api";
import { useAuthStore } from "@/store/auth";
import type { ReportPayload } from "@/types/cabinet";

export function useDashboard() {
  return useQuery({ queryKey: ["dashboard"], queryFn: cabinetApi.dashboard, staleTime: 60_000 });
}

export function useReports(params: { status?: string; year?: number; page?: number } = {}) {
  return useQuery({ queryKey: ["reports", params], queryFn: () => cabinetApi.reports(params) });
}

export function useReportStats() {
  return useQuery({ queryKey: ["report-stats"], queryFn: cabinetApi.reportStats });
}

export function useAvailableMonths() {
  return useQuery({ queryKey: ["available-months"], queryFn: cabinetApi.availableMonths });
}

export function useTasks(params: { status?: string; priority?: string; q?: string } = {}) {
  return useQuery({ queryKey: ["tasks", params], queryFn: () => cabinetApi.tasks(params) });
}

export function useTaskStats() {
  return useQuery({ queryKey: ["task-stats"], queryFn: cabinetApi.taskStats });
}

export function useRating(months = 6) {
  return useQuery({ queryKey: ["rating", months], queryFn: () => cabinetApi.rating(months) });
}

/** Respublika koordinatorining o'z bahosi va hududlari holati. */
export function useScorecard(enabled = true) {
  return useQuery({
    queryKey: ["republic-scorecard"],
    queryFn: () => cabinetApi.scorecard(),
    enabled,
  });
}

/** Guvohnoma va sertifikatlar (Telegram botdan). */
export function useBotProfile() {
  const userId = useAuthStore((state) => state.user?.user_id);
  return useQuery({ queryKey: ["bot-profile", userId], queryFn: cabinetApi.botProfile, staleTime: 60_000 });
}

/** Guvohnomaning ikki tomonini yuklab, brauzer uchun havolaga aylantiradi. */
export function useCardImages(enabled: boolean) {
  const userId = useAuthStore((state) => state.user?.user_id);
  return useQuery({
    // Kalitda foydalanuvchi ID si bor — boshqa hisobning rasmi hech qachon qayta ishlatilmaydi
    queryKey: ["card-images", userId],
    enabled: enabled && Boolean(userId),
    staleTime: 5 * 60 * 1000,
    queryFn: async () => {
      const [front, back] = await Promise.all([
        cabinetApi.cardImage("front", userId),
        cabinetApi.cardImage("back", userId),
      ]);
      return { front: URL.createObjectURL(front), back: URL.createObjectURL(back) };
    },
  });
}

export function usePhoto() {
  return useQuery({ queryKey: ["my-photo"], queryFn: cabinetApi.photo });
}

export function useEventCertificates() {
  return useQuery({ queryKey: ["event-certificates"], queryFn: cabinetApi.eventCertificates });
}

export function useCertificateRequests(status?: string) {
  return useQuery({
    queryKey: ["certificate-requests", status ?? "all"],
    queryFn: () => attendanceApi.certificateRequests(status),
  });
}

export function useCertificateTemplates(enabled = true) {
  return useQuery({
    queryKey: ["certificate-templates"],
    queryFn: attendanceApi.templates,
    enabled,
  });
}

/** Mening sertifikatlarim — sayt tadbirlari va botdagilar bir ro'yxatda. */
export function useMyCertificates() {
  return useQuery({ queryKey: ["my-certificates"], queryFn: certificateApi.mine });
}

/** Sertifikatni o'chirish — bazadan butunlay yo'q qiladi. */
export function useDeleteCertificate() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: certificateApi.remove,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["my-certificates"] });
      queryClient.invalidateQueries({ queryKey: ["bot-profile"] });
    },
  });
}

export function useBotOverview(enabled = true) {
  return useQuery({ queryKey: ["bot-overview"], queryFn: attendanceApi.botOverview, enabled });
}

export function useEventParticipants(code: string | undefined) {
  return useQuery({
    queryKey: ["event-participants", code],
    queryFn: () => attendanceApi.participants(code as string),
    enabled: Boolean(code),
  });
}

export function useCertificateActions() {
  const queryClient = useQueryClient();
  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ["certificate-requests"] });
    queryClient.invalidateQueries({ queryKey: ["attendance-events"] });
    queryClient.invalidateQueries({ queryKey: ["event-participants"] });
  };

  return {
    request: useMutation({
      mutationFn: ({ code, comment }: { code: string; comment?: string }) =>
        attendanceApi.requestCertificate(code, comment),
      onSuccess: refresh,
    }),
    upload: useMutation({
      mutationFn: ({ code, file }: { code: string; file: File }) =>
        attendanceApi.uploadTemplate(code, file),
      onSuccess: refresh,
    }),
    issue: useMutation({ mutationFn: attendanceApi.issueCertificates, onSuccess: refresh }),
    decide: useMutation({
      mutationFn: ({
        id,
        approve,
        note,
        templateId,
      }: {
        id: number;
        approve: boolean;
        note?: string;
        templateId?: number;
      }) => attendanceApi.decideRequest(id, approve, note, templateId),
      onSuccess: refresh,
    }),
    addTemplate: useMutation({
      mutationFn: attendanceApi.addTemplate,
      onSuccess: () => {
        queryClient.invalidateQueries({ queryKey: ["certificate-templates"] });
        refresh();
      },
    }),
    removeTemplate: useMutation({
      mutationFn: attendanceApi.deleteTemplate,
      onSuccess: () => queryClient.invalidateQueries({ queryKey: ["certificate-templates"] }),
    }),
    editTemplate: useMutation({
      mutationFn: ({ id, ...payload }: { id: number; name: string; kind: string; description: string | null }) =>
        attendanceApi.updateTemplate(id, payload),
      onSuccess: () => queryClient.invalidateQueries({ queryKey: ["certificate-templates"] }),
    }),
  };
}

export function useNotifications() {
  return useQuery({
    queryKey: ["notifications"],
    queryFn: cabinetApi.notifications,
    refetchInterval: 120_000,
  });
}

/** Hisobot yaratish/yangilash — muvaffaqiyatdan keyin bog'liq keshlar yangilanadi. */
export function useSaveReport(id?: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: ReportPayload) =>
      id ? cabinetApi.updateReport(id, payload) : cabinetApi.createReport(payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["reports"] });
      void queryClient.invalidateQueries({ queryKey: ["report-stats"] });
      void queryClient.invalidateQueries({ queryKey: ["available-months"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });
}

export function useDeleteReport() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => cabinetApi.deleteReport(id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["reports"] });
      void queryClient.invalidateQueries({ queryKey: ["report-stats"] });
      void queryClient.invalidateQueries({ queryKey: ["available-months"] });
    },
  });
}

/** Topshiriq amallari: boshlash, progress, topshirish, qaytarib olish. */
export function useTaskActions() {
  const queryClient = useQueryClient();
  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ["tasks"] });
    void queryClient.invalidateQueries({ queryKey: ["task-stats"] });
    void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
  };

  return {
    start: useMutation({ mutationFn: cabinetApi.startTask, onSuccess: refresh }),
    progress: useMutation({
      mutationFn: ({ taskId, progress }: { taskId: string; progress: number }) =>
        cabinetApi.updateTaskProgress(taskId, progress),
      onSuccess: refresh,
    }),
    submit: useMutation({
      mutationFn: ({ taskId, comment, file_path }: { taskId: string; comment?: string; file_path?: string }) =>
        cabinetApi.submitTask(taskId, { comment, file_path }),
      onSuccess: refresh,
    }),
    cancel: useMutation({ mutationFn: cabinetApi.cancelTask, onSuccess: refresh }),
  };
}

// ---------------------------------------------------- davomat va a'zolar
export function useAttendanceEvents(onlyOpen = false) {
  return useQuery({
    queryKey: ["attendance-events", onlyOpen],
    queryFn: () => attendanceApi.events(onlyOpen),
  });
}

export function useAttendanceRecords(code: string | undefined) {
  return useQuery({
    queryKey: ["attendance-records", code],
    queryFn: () => attendanceApi.records(code as string),
    enabled: Boolean(code),
  });
}

export function useMyAttendance() {
  return useQuery({ queryKey: ["my-attendance"], queryFn: attendanceApi.my });
}

export function useTeam(params: { q?: string; is_active?: boolean } = {}) {
  return useQuery({ queryKey: ["team", params], queryFn: () => teamApi.list(params) });
}

export function useTeamActions() {
  const queryClient = useQueryClient();
  const refresh = () => queryClient.invalidateQueries({ queryKey: ["team"] });

  return {
    create: useMutation({ mutationFn: teamApi.create, onSuccess: refresh }),
    update: useMutation({
      mutationFn: ({ userId, payload }: { userId: string; payload: Record<string, unknown> }) =>
        teamApi.update(userId, payload),
      onSuccess: refresh,
    }),
    resetPassword: useMutation({ mutationFn: teamApi.resetPassword, onSuccess: refresh }),
    block: useMutation({ mutationFn: teamApi.block, onSuccess: refresh }),
  };
}

export function useEventActions() {
  const queryClient = useQueryClient();
  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ["attendance-events"] });
    queryClient.invalidateQueries({ queryKey: ["attendance-records"] });
  };

  return {
    create: useMutation({ mutationFn: attendanceApi.createEvent, onSuccess: refresh }),
    close: useMutation({ mutationFn: attendanceApi.close, onSuccess: refresh }),
    mark: useMutation({
      mutationFn: ({ code, ...payload }: { code: string; user_id: string; status: string; note?: string }) =>
        attendanceApi.mark(code, payload),
      onSuccess: refresh,
    }),
  };
}
