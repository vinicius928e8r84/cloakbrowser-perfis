import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
import { versaoDoManager } from "./versao.ts";

export default defineConfig({
  plugins: [react()],
  define: { __VERSAO_DO_MANAGER__: JSON.stringify(versaoDoManager(false)) },
  test: {
    environment: "jsdom",
    globals: true,
  },
});
