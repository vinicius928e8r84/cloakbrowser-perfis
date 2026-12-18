import { ModalDoPainel } from "./ModalDoPainel";
import { useEffect, useRef, useState } from "react";
import { porcentagemDoLote, type EstadoDoLote, type ItemDoLote } from "../lib/loteApi";
import { EstadoNaLista } from "./EstadoNaLista";

interface PainelDoLoteProps {
  estado: EstadoDoLote;
  destacar?: string;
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
  estado, destacar,
  onFechar,
  onPararDepois,
  onPararAgora,
  onAquecerDeNovo,
  onEditarProxy,
  onDispensar,
}: PainelDoLoteProps) {
  const [aviso, setAviso] = useState<string | null>(null);
  const alvo = useRef<HTMLLIElement>(null);
  useEffect(() => { alvo.current?.scrollIntoView?.({ block: "center" }); }, [destacar]);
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
    <ModalDoPainel title="Lote de aquecimento" tamanho="amplo" onClose={onFechar}>
      <div className="corpo-modal grid">
        <div className="space-y-2">
          <p className="text-sm text-[#717885]">{estado.feitos ?? 0} de {total} feitos</p>
          <div className="h-1.5 overflow-hidden rounded-full bg-surface-4">
            <div className="h-full bg-accent" style={{ width: `${porcentagemDoLote(estado)}%` }} />
          </div>
        </div>
        {estado.ativo && (estado.parar_depois || estado.parar_agora) && (
          <p role="status" className="text-xs text-amber-300">
            {estado.parar_agora ? "Parando agora…" : "Vai parar depois deste perfil."}
          </p>
        )}
        {!estado.ativo && estado.resumo && <p className="text-sm text-gray-200">{estado.resumo}</p>}
        {!estado.ativo &&
          (estado.avisos ?? []).map((aviso) => (
            <details key={aviso.tipo + aviso.titulo} className="ui-expansivel ui-discreta text-xs text-gray-300">
              <summary>
                {aviso.titulo} ({aviso.perfis.length} {aviso.perfis.length === 1 ? "perfil" : "perfis"})
              </summary>
              <ul className="mt-1 list-disc pl-5 text-gray-400">
                {aviso.perfis.map((perfil) => (
                  <li key={perfil.perfil_id}>{perfil.nome}</li>
                ))}
              </ul>
            </details>
          ))}
        {aviso && (
          <p role="alert" className="text-xs text-red-400">
            {aviso}
          </p>
        )}
        <ul className="min-w-0 divide-y divide-border">
          {estado.itens.map((item) => (
            <li key={item.perfil_id} ref={item.perfil_id === destacar ? alvo : undefined}
              aria-current={item.perfil_id === destacar || undefined} className="linha-de-resultado min-w-0 py-2 aria-current:bg-blue-500/15">
              <div className="flex items-center gap-2">
                <span className="min-w-0 truncate text-sm">{item.nome}</span>
                <EstadoNaLista item={item} />
              </div>
              {andamentoDe(item) && <p className="text-xs text-gray-400">{andamentoDe(item)}</p>}
              {item.mensagem && <p className="mt-0.5 text-xs text-gray-400">{item.mensagem}</p>}
              {(item.estado === "pulado" || item.estado === "erro" || item.estado === "nao_contou") && (
                <div className="mt-1.5 flex flex-wrap gap-2">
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
      </div>
      {estado.ativo ? !estado.parar_agora && (
        <footer className="rodape-modal">
          {!estado.parar_depois && (
            <button type="button" className="btn-secondary" onClick={() => tentar(onPararDepois)}>
              Parar depois deste
            </button>
          )}
          <button type="button" className="btn-danger" onClick={() => tentar(onPararAgora)}>
            Parar agora
          </button>
        </footer>
      ) : (
        <footer className="rodape-modal">
          <button type="button" className="btn-secondary" onClick={() => { onDispensar(); onFechar(); }}>
            Tirar o resumo do topo
          </button>
          {semResultado.length > 0 && (
            <button type="button" className="btn-primary"
              onClick={() => tentar(() => onAquecerDeNovo(semResultado.map((i) => i.perfil_id)))}>
              Aquecer de novo os que não contaram
            </button>
          )}
        </footer>
      )}
    </ModalDoPainel>
  );
}
