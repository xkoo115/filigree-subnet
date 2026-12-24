import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        obsidian: {
          950: "#090B10",
          900: "#0D1018",
          800: "#111520",
          700: "#181E2E",
        },
        cyanforge: "#00E5FF",
        emeraldforge: "#10B981",
        crimsonforge: "#FF3B5C",
        amberforge: "#F59E0B",
      },
      fontFamily: {
        sans: ["var(--font-space-grotesk)", "system-ui", "sans-serif"],
        mono: ["var(--font-jetbrains-mono)", "ui-monospace", "monospace"],
      },
    },
  },
  plugins: [],
};
export default config;
