import { readFileSync } from "node:fs";

export function versaoDoManager(usarAmbiente = true): string {
  const doAmbiente = usarAmbiente ? process.env.CB_VERSION?.trim().replace(/^v/, "") : "";
  if (doAmbiente) return doAmbiente;
  const pacote = JSON.parse(
    readFileSync(new URL("./package.json", import.meta.url), "utf-8"),
  ) as { version: string };
  return pacote.version;
}
