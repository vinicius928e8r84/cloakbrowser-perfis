import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { versaoDoManager } from "./versao.ts";

export default defineConfig({
  plugins: [react()],
  define: { __VERSAO_DO_MANAGER__: JSON.stringify(versaoDoManager()) },
  server: {
    proxy: {
      "/api": "http://localhost:8080",
    },
  },
});
