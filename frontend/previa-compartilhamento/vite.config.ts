import { fileURLToPath } from "node:url";
import { mergeConfig } from "vite";
import base from "../vite.config.ts";

const componente = fileURLToPath(new URL("./Compartilhamento.tsx", import.meta.url));

export default mergeConfig(base, {
  plugins: [
    {
      name: "previa-compartilhamento",
      enforce: "pre",
      resolveId(id: string, importer?: string) {
        if (id === "./Compartilhamento" && importer?.endsWith("/components/SettingsPanel.tsx")) {
          return componente;
        }
      },
    },
  ],
  build: { outDir: "../.plans/web-compartilhamento", emptyOutDir: false },
});
