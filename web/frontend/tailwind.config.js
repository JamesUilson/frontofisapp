/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    container: {
      center: true,
      padding: { DEFAULT: "1rem", lg: "2rem" },
      screens: { "2xl": "1320px" },
    },
    extend: {
      colors: {
        brand: {
          50: "#eff6ff",
          100: "#dbeafe",
          200: "#bfdbfe",
          300: "#93c5fd",
          400: "#3b82f6",
          500: "#0a5aa8",
          600: "#004387",
          700: "#00366e",
          800: "#002a55",
          900: "#001d3b",
        },
        gold: {
          400: "#e0c07a",
          500: "#c8a45c",
          600: "#a98844",
        },
        ink: {
          500: "#5b6b7f",
          700: "#2c3e50",
          900: "#16222f",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "Segoe UI", "Roboto", "sans-serif"],
        display: ["Manrope", "Inter", "system-ui", "sans-serif"],
      },
      boxShadow: {
        card: "0 2px 12px rgba(16, 36, 64, 0.08)",
        pop: "0 12px 40px rgba(16, 36, 64, 0.16)",
      },
      keyframes: {
        "fade-up": {
          from: { opacity: "0", transform: "translateY(14px)" },
          to: { opacity: "1", transform: "translateY(0)" },
        },
        "fade-in": { from: { opacity: "0" }, to: { opacity: "1" } },
        marquee: {
          from: { transform: "translateX(0)" },
          to: { transform: "translateX(-50%)" },
        },
        // Sertifikat yuzasidan yugurib o'tadigan yorug'lik
        shine: {
          from: { transform: "translateX(0) skewX(12deg)" },
          to: { transform: "translateX(420%) skewX(12deg)" },
        },
      },
      animation: {
        "fade-up": "fade-up .5s ease-out both",
        "fade-in": "fade-in .4s ease-out both",
        marquee: "marquee 40s linear infinite",
        shine: "shine 1.6s ease-out 1",
      },
    },
  },
  plugins: [],
};
