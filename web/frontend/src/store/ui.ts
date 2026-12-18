/** Interfeys sozlamalari: shrift o'lchami, rang sxemasi (a11y). */
import { create } from "zustand";
import { persist } from "zustand/middleware";

export type FontScale = "normal" | "large" | "xlarge";
export type ThemeMode = "normal" | "contrast" | "sepia";

const SCALE_VALUES: Record<FontScale, string> = {
  normal: "1",
  large: "1.15",
  xlarge: "1.3",
};

interface UiState {
  fontScale: FontScale;
  theme: ThemeMode;
  setFontScale: (scale: FontScale) => void;
  setTheme: (theme: ThemeMode) => void;
  reset: () => void;
  apply: () => void;
}

export const useUiStore = create<UiState>()(
  persist(
    (set, get) => ({
      fontScale: "normal",
      theme: "normal",
      setFontScale: (fontScale) => {
        set({ fontScale });
        get().apply();
      },
      setTheme: (theme) => {
        set({ theme });
        get().apply();
      },
      reset: () => {
        set({ fontScale: "normal", theme: "normal" });
        get().apply();
      },
      apply: () => {
        const { fontScale, theme } = get();
        const root = document.documentElement;
        root.style.setProperty("--font-scale", SCALE_VALUES[fontScale]);
        root.dataset.theme = theme;
      },
    }),
    {
      name: "fo_ui_settings",
      onRehydrateStorage: () => (state) => state?.apply(),
    },
  ),
);
