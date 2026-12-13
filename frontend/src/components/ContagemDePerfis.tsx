import { UsersRound } from "lucide-react";
import type { Profile } from "../lib/api";
import { type LocalGroups } from "../lib/localGroups";

type Total = { abertos: number; total: number };
export function contarPerfis(perfis: Profile[], pastas: Pick<LocalGroups, "membership" | "subdivisionMembership">, lixeira = false) {
  const todos = { abertos: 0, total: 0 };
  const contagens = new Map<string, Map<string | null, Total>>();
  for (const perfil of perfis) {
    if (Boolean(perfil.archived_at) !== lixeira) continue;
    const aberto = Number(perfil.status === "running");
    const grupo = pastas.membership[perfil.id];
    if (!grupo) continue;
    todos.total++;
    todos.abertos += aberto;
    const mapa = contagens.get(grupo) ?? new Map<string | null, Total>();
    contagens.set(grupo, mapa);
    const sub = pastas.subdivisionMembership[perfil.id];
    for (const chave of sub ? [null, sub] : [null]) {
      const atual = mapa.get(chave) ?? { abertos: 0, total: 0 };
      atual.total++;
      atual.abertos += aberto;
      mapa.set(chave, atual);
    }
  }
  return { todos, pasta: (grupo: string, sub: string | null = null) => contagens.get(grupo)?.get(sub) };
}

export function ContagemDePerfis({ valor }: { valor?: Total }) {
  const { abertos, total } = valor ?? { abertos: 0, total: 0 };
  const descricao = `${abertos} abertos de ${total} perfis`;
  return <span title={descricao} className="ml-auto inline-flex shrink-0 items-center gap-2 whitespace-nowrap text-sm font-normal tabular-nums">
    <UsersRound size={15} aria-hidden="true"/><span aria-hidden="true">{abertos} / {total}</span><span className="sr-only">{descricao}</span>
  </span>;
}
