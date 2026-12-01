import { Lock } from "lucide-react";
import type { Profile } from "../lib/api";
import { textoDaTrava, textoDoSelo } from "../lib/catalogoApi";

export const NOME_REPETIDO = "Nome repetido, renomeie um";
export const AGUARDANDO_ENVIO = "Aguardando envio";

export function EstadoNaLista({ profile }: { profile: Profile }) {
  if (!profile.trava && !profile.novo && !profile.nome_repetido && !profile.aguardando_envio) return null;
  return (
    <div className="mt-1 ml-4 flex flex-col gap-0.5 text-[11px]">
      {profile.trava && (
        <span className="flex items-center gap-1 text-amber-400" title={textoDaTrava(profile.trava)}>
          <Lock className="h-3 w-3 shrink-0" aria-hidden="true" />
          <span className="truncate">{textoDaTrava(profile.trava)}</span>
        </span>
      )}
      {profile.novo && (
        <span className="w-fit max-w-full truncate rounded-full bg-accent/20 px-1.5 py-0.5 text-accent">
          {textoDoSelo(profile.criado_em_mac)}
        </span>
      )}
      {profile.aguardando_envio && <span className="text-amber-400">{AGUARDANDO_ENVIO}</span>}
      {profile.nome_repetido && <span className="text-red-400">{NOME_REPETIDO}</span>}
    </div>
  );
}

export function EmUso() {
  return (
    <button disabled className="btn-secondary opacity-60 cursor-not-allowed flex items-center gap-1.5">
      <Lock className="h-3.5 w-3.5" aria-hidden="true" />
      <span>Em uso</span>
    </button>
  );
}

export function AvisoSoLeitura({ profile }: { profile: Profile }) {
  return (
    <div className="space-y-1">
      {profile.trava && (
        <div role="status" className="mx-4 mt-3 rounded border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs text-amber-400">
          {textoDaTrava(profile.trava)}. Só leitura: espere {profile.trava.mac} soltar o perfil para mudar.
        </div>
      )}
      {profile.nome_repetido && (
        <div role="status" className="mx-4 mt-3 rounded border border-red-500/30 bg-red-500/10 px-3 py-2 text-xs text-red-400">
          {NOME_REPETIDO}.
        </div>
      )}
      {profile.criado_em_mac && (
        <div className="mx-4 mt-3 text-xs text-gray-500">Criado em {profile.criado_em_mac}</div>
      )}
    </div>
  );
}
