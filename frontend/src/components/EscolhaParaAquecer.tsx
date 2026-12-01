import { Flame } from "lucide-react";
import { useState } from "react";
import type { Profile } from "../lib/api";
import { loteApi } from "../lib/loteApi";

interface EscolhaParaAquecerProps {
  profiles: Profile[];
  escolha: Set<string> | null;
  onEscolha: (escolha: Set<string> | null) => void;
  onIniciar: (ids: string[]) => Promise<void>;
  loteAtivo: boolean;
}

export function EscolhaParaAquecer({ profiles, escolha, onEscolha, onIniciar, loteAtivo }: EscolhaParaAquecerProps) {
  const [confirmando, setConfirmando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [pedindo, setPedindo] = useState(false);

  if (escolha === null) {
    return (
      <button type="button" className="btn-secondary mt-3 flex w-full items-center justify-center gap-1.5" onClick={() => onEscolha(new Set())}>
        <Flame className="h-3.5 w-3.5" />
        <span>Aquecer vários…</span>
      </button>
    );
  }

  const etiquetas = Array.from(new Set(profiles.flatMap((p) => p.tags.map((t) => t.tag)))).sort();
  const juntar = (ids: string[]) => onEscolha(new Set([...escolha, ...ids]));
  const sair = () => {
    setConfirmando(false);
    setErro(null);
    onEscolha(null);
  };

  const marcarFrios = async () => {
    setErro(null);
    try {
      const { perfis } = await loteApi.frios();
      const existentes = new Set(profiles.map((p) => p.id));
      juntar(perfis.filter((id) => existentes.has(id)));
    } catch (e) {
      setErro(e instanceof Error ? e.message : "Não consegui ver quais perfis estão sem aquecer.");
    }
  };

  const comecar = async () => {
    setPedindo(true);
    setErro(null);
    try {
      await onIniciar(profiles.filter((p) => escolha.has(p.id)).map((p) => p.id));
      sair();
    } catch (e) {
      setErro(e instanceof Error ? e.message : "Não consegui começar o lote.");
    } finally {
      setPedindo(false);
    }
  };

  const n = escolha.size;
  return (
    <div className="mt-3 rounded-md border border-border bg-surface-2 p-2 text-xs" aria-label="Escolher perfis para aquecer" role="group">
      {confirmando ? (
        <>
          <p className="mb-2 text-gray-300">
            Vai aquecer {n} {n === 1 ? "perfil" : "perfis"}, um por vez, por trás, com cerca de 10 min cada. Você pode seguir usando o Manager.
            Perfil em uso pelo outro usuário é pulado e tentado de novo no fim; o lote nunca força.
            {loteAtivo && " Entra na fila do lote que já está andando."}
          </p>
          <div className="flex gap-2">
            <button type="button" className="btn-primary" disabled={pedindo} onClick={comecar}>
              Começar
            </button>
            <button type="button" className="btn-secondary" disabled={pedindo} onClick={() => setConfirmando(false)}>
              Voltar
            </button>
          </div>
        </>
      ) : (
        <>
          <p className="mb-2 text-gray-400">Marque os perfis na lista. Perfis com cadeado também podem ser marcados.</p>
          <div className="mb-2 flex flex-wrap gap-1">
            {etiquetas.length > 0 && (
              <select
                aria-label="Marcar por etiqueta"
                className="input w-auto py-0.5 text-xs"
                value=""
                onChange={(e) => juntar(profiles.filter((p) => p.tags.some((t) => t.tag === e.target.value)).map((p) => p.id))}
              >
                <option value="">Por etiqueta…</option>
                {etiquetas.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>
            )}
            <button type="button" className="btn-secondary py-0.5 text-xs" onClick={marcarFrios}>
              Não aquecidos há 7 dias
            </button>
            <button type="button" className="btn-secondary py-0.5 text-xs" onClick={() => onEscolha(new Set())} disabled={n === 0}>
              Limpar
            </button>
          </div>
          <div className="flex gap-2">
            <button type="button" className="btn-primary" disabled={n === 0} onClick={() => setConfirmando(true)}>
              Aquecer {n}
            </button>
            <button type="button" className="btn-secondary" onClick={sair}>
              Cancelar
            </button>
          </div>
        </>
      )}
      {erro && (
        <p role="alert" className="mt-2 text-red-400">
          {erro}
        </p>
      )}
    </div>
  );
}
