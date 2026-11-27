/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        /* Institutional navy: the primary surface colour for a formal, government-grade look. */
        brand: {
          50: "#eef3f9",
          100: "#d8e3f1",
          200: "#b3c7e0",
          300: "#86a4c9",
          400: "#587fae",
          500: "#3a6194",
          600: "#2a4c7d",
          700: "#213d66",
          800: "#1a3050",
          900: "#13243d",
        },
        /* Muted gold used sparingly for official accent rules and marks. */
        gold: {
          50: "#fdf8ec",
          100: "#f8eecb",
          200: "#f0dc94",
          300: "#e6c65b",
          400: "#d9b038",
          500: "#c49a2f",
          600: "#a67f26",
          700: "#83631e",
        },
      },
      fontFamily: {
        sans: [
          "system-ui",
          "-apple-system",
          "Segoe UI",
          "Roboto",
          "Helvetica Neue",
          "Arial",
          "sans-serif",
        ],
        serif: ["Georgia", "Cambria", "Times New Roman", "Times", "serif"],
        mono: ["ui-monospace", "SFMono-Regular", "Menlo", "Consolas", "monospace"],
      },
    },
  },
  plugins: [],
};
