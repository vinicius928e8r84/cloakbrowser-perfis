import type { Config } from "tailwindcss";

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        surface: {
          0: "#ffffff",
          1: "#ffffff",
          2: "#f6f7fa",
          3: "#eff1f5",
          4: "#e2e6ee",
        },
        border: {
          DEFAULT: "#e4e7ed",
          hover: "#d6dae2",
        },
        accent: {
          DEFAULT: "#0672ea",
          hover: "#0561c9",
        },
      },
    },
  },
  plugins: [],
} satisfies Config;
