import type { Profile } from "./api";

export function exemploDeAbertura(perfil: Profile) {
  if (import.meta.env.VITE_PREVIA_ABERTURA !== "true" || perfil.archived_at || perfil.trava || perfil.status === "running") return;
  if (perfil.name === "Atlas Norte") return "Perfil aberto";
  if (perfil.name === "Atlas Sul") return "Agente abrindo o perfil";
}
