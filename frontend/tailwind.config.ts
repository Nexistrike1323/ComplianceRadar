import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "class",
  content: ["./src/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        app: "var(--bg-app)",
        surface: "var(--bg-surface)",
        elevated: "var(--bg-elevated)",
        sidebar: "var(--bg-sidebar)",
        subtle: "var(--border-subtle)",
        strong: "var(--border-strong)",
        ink: {
          primary: "var(--text-primary)",
          secondary: "var(--text-secondary)",
          muted: "var(--text-muted)",
        },
        accent: {
          DEFAULT: "var(--accent-primary)",
          hover: "var(--accent-primary-hover)",
          secondary: "var(--accent-secondary)",
          soft: "var(--accent-soft)",
        },
      },
    },
  },
  plugins: [],
};
export default config;
