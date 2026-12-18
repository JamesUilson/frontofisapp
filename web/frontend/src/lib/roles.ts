/**
 * Rolga qarab foydalanuvchi qayerga tushishi.
 *
 * Bitta joyda saqlanadi: kirish sahifasi, sayt sarlavhasidagi tugma va
 * himoyalangan marshrutlar — hammasi shu jadvaldan foydalanadi. Shu sababli
 * nazorat organi vakili hech qachon koordinator kabinetiga tushib qolmaydi.
 */
export type AppRole =
  | "member"
  | "user"
  | "admin"
  | "republic"
  | "content"
  | "agency"
  | "debugger"
  | "sector_head"
  | "sector_lead"
  | "sector_chief"
  | "sector_coord"
  | "hr_head"
  | "hr"
  | "curator"
  | "it"
  | string;

/** Kadrlar (HR) va Yoshlar ishlari agentligi mas'ul xodimi. */
export const HR_ROLES = ["hr_head", "hr", "curator"] as const;

export function isHrRole(role: AppRole | null | undefined): boolean {
  return (HR_ROLES as readonly string[]).includes(role ?? "");
}

/** HR paneli (nazorat) ochiladigan rollar. */
export function hasHrPanel(role: AppRole | null | undefined): boolean {
  return role === "hr_head" || role === "hr" || role === "debugger" || role === "republic" || role === "admin";
}

/** Kurator paneli: hududiy mas'ul xodim (va nazorat uchun bosh administrator, respublika HR). */
export function hasCuratorPanel(role: AppRole | null | undefined): boolean {
  return role === "curator" || role === "debugger" || role === "hr_head";
}

/** Sektor xodimlari (A — OTMlar, B — tumanlar). */
export const SECTOR_ROLES = ["sector_head", "sector_lead", "sector_chief", "sector_coord"] as const;

export function isSectorRole(role: AppRole | null | undefined): boolean {
  return (SECTOR_ROLES as readonly string[]).includes(role ?? "");
}

/**
 * Sektor paneli ochiladimi: viloyat muvofiqlashtiruvchisi, sektor bosh
 * koordinatori va «Sektor bosh muvofiqlashtiruvchisi» yo'nalishi berilgan
 * respublika koordinatori.
 */
export function hasSectorPanel(role: AppRole | null | undefined, sector?: string | null): boolean {
  if (role === "republic" || role === "sector_head") return sector === "A" || sector === "B";
  return role === "sector_lead" || role === "sector_chief";
}

/** Respublika koordinatoriga berilgan yo'nalish (Sektor A/B bosh muvofiqlashtiruvchisi). */
export function sectorDirection(role: AppRole | null | undefined, sector?: string | null): "A" | "B" | null {
  return role === "republic" && (sector === "A" || sector === "B") ? sector : null;
}

/** Rol uchun asosiy sahifa. */
export function homeForRole(role: AppRole | null | undefined): string {
  switch (role) {
    case "agency":
      return "/nazorat";
    case "content":
      return "/admin/cms";
    case "hr_head":
    case "hr":
      return "/admin/hr";
    case "curator":
      return "/admin/curator";
    case "it":
      return "/admin/system";
    case "admin":
    case "republic":
    case "debugger":
      return "/admin";
    case "user":
    case "member":
    case "sector_head":
    case "sector_lead":
    case "sector_chief":
    case "sector_coord":
      return "/cabinet";
    default:
      return "/cabinet";
  }
}

/** Sayt sarlavhasidagi tugma yozuvi uchun kalit. */
export function homeLabelKey(role: AppRole | null | undefined): string {
  switch (role) {
    case "agency":
      return "common.supervisorPanel";
    case "admin":
    case "republic":
    case "content":
    case "debugger":
    case "hr_head":
    case "hr":
    case "curator":
    case "it":
      return "common.adminPanel";
    default:
      return "common.cabinet";
  }
}

/** Nazorat organi vakilimi — kabinet bo'limlari unga ko'rsatilmaydi. */
export function isSupervisor(role: AppRole | null | undefined): boolean {
  return role === "agency";
}
