import { X } from "lucide-react";
import { useState } from "react";
import { porcentagemDoLote, type EstadoDoLote, type ItemDoLote } from "../lib/loteApi";
import { EstadoNaLista } from "./EstadoNaLista";

interface PainelDoLoteProps {
  estado: EstadoDoLote;
  onFechar: () => void;
  onPararDepois: () => Promise<void>;
  onPararAgora: () => Promise<void>;
  onAquecerDeNovo: (ids: string[]) => Promise<void>;
  onEditarProxy: (id: string) => void;
  onDispensar: () => void;
}

const SEM_RESULTADO = ["nao_contou", "pulado", "erro", "pausado"];

function andamentoDe(item: ItemDoLote): string | null {
  const a = item.andamento;
  if (!a) return null;
  if (a.fase === "abrindo") return "abrindo o perfil";
  if (a.fase === "enviando") return "fechando e guardando";
  return `site ${Math.min(a.site, a.de)} de ${a.de}`;
}

export function PainelDoLote({
  estado,
  onFechar,
  onPararDepois,
  onPararAgora,
  onAquecerDeNovo,
  onEditarProxy,
  onDispensar,
}: PainelDoLoteProps) {
  const [aviso, setAviso] = useState<string | null>(null);
  const total = estado.total ?? estado.itens.length;
  const semResultado = estado.itens.filter((i) => SEM_RESULTADO.includes(i.estado));

  const tentar = async (acao: () => Promise<void>) => {
    setAviso(null);
    try {
      await acao();
    } catch (erro) {
      setAviso(erro instanceof Error ? erro.message : "Não consegui fazer isso agora.");
    }
  };

  return (
    <div
      role="dialog"
      aria-label="Lote de aquecimento"
      className="absolute right-4 top-12 z-30 flex max-h-[70vh] w-[28rem] max-w-[calc(100%-2rem)] flex-col rounded-lg border border-border bg-surface-1 shadow-xl"
    >
      <div className="flex items-center justify-between gap-2 border-b border-border px-4 py-3">
        <div className="min-w-0">
          <h2 className="text-sm font-semibold">Lote de aquecimento</h2>
          <p className="text-xs text-gray-400">
            {estado.feitos ?? 0} de {total} feitos
          </p>
        </div>
        <button type="button" aria-label="Fechar o painel" onClick={onFechar} className="text-gray-500 hover:text-gray-300">
          <X className="h-4 w-4" />
        </button>
      </div>

      <div className="px-4 pt-3">
        <div className="h-1.5 overflow-hidden rounded-full bg-surface-4">
          <div className="h-full bg-accent" style={{ width: `${porcentagemDoLote(estado)}%` }} />
        </div>
        {estado.ativo && (
          <div className="mt-3 flex flex-wrap items-center gap-2">
            {estado.parar_depois || estado.parar_agora ? (
              <span className="text-xs text-amber-300">
                {estado.parar_agora ? "Parando agora…" : "Vai parar depois deste perfil."}
              </span>
            ) : (
              <button type="button" className="btn-secondary" onClick={() => tentar(onPararDepois)}>
                Parar depois deste
              </button>
            )}
            {!estado.parar_agora && (
              <button type="button" className="btn-danger" onClick={() => tentar(onPararAgora)}>
                Parar agora
              </button>
            )}
          </div>
        )}
        {!estado.ativo && estado.resumo && <p className="mt-3 text-sm text-gray-200">{estado.resumo}</p>}
        {!estado.ativo &&
          (estado.avisos ?? []).map((aviso) => (
            <details key={aviso.tipo + aviso.titulo} className="mt-2 text-xs text-gray-300">
              <summary className="cursor-pointer">
                {aviso.titulo} ({aviso.perfis.length} {aviso.perfis.length === 1 ? "perfil" : "perfis"})
              </summary>
              <ul className="mt-1 list-disc pl-5 text-gray-400">
                {aviso.perfis.map((perfil) => (
                  <li key={perfil.perfil_id}>{perfil.nome}</li>
                ))}
              </ul>
            </details>
          ))}
        {!estado.ativo && semResultado.length > 0 && (
          <button
            type="button"
            className="btn-primary mt-3"
            onClick={() => tentar(() => onAquecerDeNovo(semResultado.map((i) => i.perfil_id)))}
          >
            Aquecer de novo os que não contaram
          </button>
        )}
        {aviso && (
          <p role="alert" className="mt-2 text-xs text-red-400">
            {aviso}
          </p>
        )}
      </div>

      <ul className="mt-3 flex-1 overflow-y-auto border-t border-border">
        {estado.itens.map((item) => (
          <li key={item.perfil_id} className="border-b border-border px-4 py-2 last:border-b-0">
            <div className="flex items-center gap-2">
              <span className="min-w-0 truncate text-sm">{item.nome}</span>
              <EstadoNaLista item={item} />
            </div>
            {andamentoDe(item) && <p className="text-xs text-gray-400">{andamentoDe(item)}</p>}
            {item.mensagem && <p className="mt-0.5 text-xs text-gray-400">{item.mensagem}</p>}
            {(item.estado === "pulado" || item.estado === "erro" || item.estado === "nao_contou") && (
              <div className="mt-1.5 flex gap-2">
                {item.motivo === "proxy" && (
                  <button type="button" className="btn-secondary" onClick={() => onEditarProxy(item.perfil_id)}>
                    Editar proxy
                  </button>
                )}
                <button
                  type="button"
                  className="btn-secondary"
                  aria-label={`Aquecer de novo ${item.nome}`}
                  onClick={() => tentar(() => onAquecerDeNovo([item.perfil_id]))}
                >
                  Aquecer de novo
                </button>
              </div>
            )}
          </li>
        ))}
      </ul>

      {!estado.ativo && (
        <div className="border-t border-border px-4 py-2 text-right">
          <button
            type="button"
            className="text-xs text-gray-400 underline hover:text-gray-200"
            onClick={() => {
              onDispensar();
              onFechar();
            }}
          >
            Tirar o resumo do topo
          </button>
        </div>
      )}
    </div>
  );
}
