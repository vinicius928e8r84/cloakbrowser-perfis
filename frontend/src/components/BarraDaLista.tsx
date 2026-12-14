import { useEffect, useId, useRef, useState } from "react";
import { AcoesDaSelecao, type AcoesDePerfis } from "./AcoesDaSelecao";
import { BotaoTags, FiltrosDaLista, type Filtros } from "./FiltrosDaLista";
import { TagsEmLote } from "./TagsEmLote";
import { LayoutGrid, List as ListIcon, Search, X } from "lucide-react";
import { ProfileWarmupDialog } from "./ProfileWarmupDialog";
import type { Profile } from "../lib/api";
import { tema } from "../lib/temaClocap";


interface Props extends Filtros {
  acoes: AcoesDePerfis;
  grade: boolean;
  emGrupo: boolean;
  setGrade: (valor: boolean) => void;
  salvarTags: React.ComponentProps<typeof TagsEmLote>["salvar"];
  aba: "todos" | "abertos" | "fechados";
  onAba: (aba: "todos" | "abertos" | "fechados") => void;
  query: string;
  onQuery: (valor: string) => void;
  onPagina: (pagina: number) => void;
  onNovaTag?: () => void;
  trash: boolean;
  mensagem: string;
  selecionados: number;
  batch: boolean;
  setBatch: (valor: boolean) => void;
  selectedProfiles: Profile[];
  podeEditarSelecao?: boolean;
  podeMoverSelecao?: boolean;
  iniciarLote?: import("../lib/loteApi").IniciarLote;
  onLoteIniciado: () => void;
}

export function BarraDaLista({
  acoes, aba, onAba, query, onQuery, onPagina, emGrupo, grade, setGrade, salvarTags, tags, tagFilter, onTagFilter,
  onNovaTag, trash, mensagem, selecionados, batch, setBatch, selectedProfiles,
  iniciarLote, onLoteIniciado, podeEditarSelecao = true, podeMoverSelecao = true,
}: Props) {
  const busca = useRef<HTMLInputElement>(null);
  useEffect(() => {
    function focar(event: KeyboardEvent) {
      if (!(event.metaKey || event.ctrlKey) || event.key.toLowerCase() !== "f" ||
          !busca.current?.offsetWidth || document.querySelector('dialog[open]')) return;
      event.preventDefault();
      busca.current.focus();
      busca.current.select();
    }
    document.addEventListener("keydown", focar);
    return () => document.removeEventListener("keydown", focar);
  }, []);
  const [aberto, abrir] = useState(true);
  const id = useId();
  const botao = useRef<HTMLButtonElement>(null);
  function filtrar(tag: string | null) {
    onTagFilter(tag);
    abrir(false);
    botao.current?.focus();
  }
  function trocarAba(valor: "todos" | "abertos" | "fechados") {
    onAba(valor);
    onPagina(1);
  }

  return (
    <div className="space-y-3">
      <div onKeyDown={event => {
        if (aberto && event.key === "Escape") {
          abrir(false);
          botao.current?.focus();
        }
      }}>
          <div className="flex flex-wrap items-center gap-3">
            {!trash && <div role="tablist" aria-label="Situação dos perfis" className="flex items-center gap-1 rounded-[10px] bg-[#eff1f5] p-[3px]">
              {([["todos", "Todos"], ["abertos", "Abertos"], ["fechados", "Fechados"]] as const).map(([valor, rotulo]) => (
                <button
                  key={valor}
                  type="button"
                  role="tab"
                  aria-selected={aba === valor}
                  className={`h-8 rounded-[8px] px-4 text-[13px] font-medium transition-colors ${aba === valor ? tema.abaAtiva : tema.abaInativa}`}
                  onClick={() => { trocarAba(valor); }}
                >
                  {rotulo}
                </button>
              ))}
            </div>}

            <label className="ml-auto flex h-[38px] w-[252px] max-sm:w-full items-center gap-2 rounded-[10px] border border-[#e4e7ed] bg-white px-3 text-[#818895] focus-within:border-[#0672ea]">
              <Search size={17} aria-hidden="true" />
              <input
                ref={busca} type="search"
                aria-label="Pesquisar perfis"
                placeholder="Buscar perfis"
                className="h-full min-w-0 w-full bg-transparent text-[13px] text-[#191d26] outline-none placeholder:text-[#818895]"
                value={query}
                onChange={(event) => { onQuery(event.target.value); onPagina(1); }}
              />
              <kbd className="atalho-busca">⌘ F</kbd>
            </label>

            <BotaoTags id={id} ref={botao} aberto={aberto} alternar={() => abrir(!aberto)}
              ativa={tags.find(item => item.tag === tagFilter)} limpar={() => filtrar(null)} />

            {!emGrupo && !trash && <div className="flex items-center gap-1 rounded-[10px] bg-[#eff1f5] p-[3px]">
              <button type="button" className={`grid size-8 place-items-center rounded-[8px] ${!grade ? tema.abaAtiva : tema.abaInativa}`} aria-label="Visualização em lista" aria-pressed={!grade} onClick={() => setGrade(false)}>
                <ListIcon size={16} aria-hidden="true" />
              </button>
              <button type="button" className={`grid size-8 place-items-center rounded-[8px] ${grade ? tema.abaAtiva : tema.abaInativa}`} aria-label="Visualização em grade" aria-pressed={grade} onClick={() => setGrade(true)}>
                <LayoutGrid size={16} aria-hidden="true" />
              </button>
            </div>}
          </div>

          <FiltrosDaLista id={id} aberto={aberto} tags={tags} tagFilter={tagFilter}
            onTagFilter={filtrar} nova={trash ? undefined : onNovaTag} />
      </div>
          {selecionados > 0 && (
            <div className="perfil-lote flex flex-wrap items-center gap-3 rounded-[12px] border border-[#e4e7ed] bg-[#f6f7fa] px-4 py-2 text-[13px] text-[#303643]">
              <button type="button" aria-label="Limpar seleção" className="p-1" onClick={onLoteIniciado}><X size={15} /></button>
              <span>{selecionados} {selecionados === 1 ? "selecionado" : "selecionados"}</span>
              {podeEditarSelecao && <>
                <AcoesDaSelecao perfis={selectedProfiles} acoes={acoes} lixeira={trash} concluir={onLoteIniciado} podeMover={podeMoverSelecao} />
                {!trash && <TagsEmLote perfis={selectedProfiles} tags={tags} salvar={salvarTags} concluir={onLoteIniciado} />}
                <ProfileWarmupDialog batch={batch} setBatch={setBatch} hidden={trash} selectedProfiles={selectedProfiles} iniciar={iniciarLote}
                  onStarted={onLoteIniciado} />
              </>}
            </div>
          )}

          {mensagem && <p role="status" className="text-[13px] text-[#ad5b04]">{mensagem}</p>}
    </div>
  );
}
