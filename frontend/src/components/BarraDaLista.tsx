import { AcoesDaSelecao, type AcoesDePerfis } from "./AcoesDaSelecao";
import { FiltrosAtivos, FiltrosDaLista, type Filtros } from "./FiltrosDaLista";
import { TagsEmLote } from "./TagsEmLote";
import { useState } from "react";
import { LayoutGrid, List as ListIcon, Plus, Search, Tag, X } from "lucide-react";
import { Etiqueta, estiloDaEtiqueta } from "./LinhaDaHome";
import { ProfileWarmupDialog } from "./ProfileWarmupDialog";
import type { Profile } from "../lib/api";
import { tema } from "../lib/temaClocap";


interface Props extends Filtros {
  acoes: AcoesDePerfis;
  grade: boolean;
  setGrade: (valor: boolean) => void;
  salvarTags: React.ComponentProps<typeof TagsEmLote>["salvar"];
  todosGrupos: boolean;
  aba: "todos" | "abertos" | "fechados";
  onAba: (aba: "todos" | "abertos" | "fechados") => void;
  query: string;
  onQuery: (valor: string) => void;
  onPagina: (pagina: number) => void;
  onNovaTag: () => void;
  onApagarTag: (tag: string) => void;
  busy: boolean;
  trash: boolean;
  mensagem: string;
  selecionados: number;
  batch: boolean;
  setBatch: (valor: boolean) => void;
  selectedProfiles: Profile[];
  iniciarLote?: (ids: string[]) => Promise<void>;
  onLoteIniciado: () => void;
}

export function BarraDaLista({
  acoes, aba, onAba, query, onQuery, onPagina, grade, setGrade, pais, paises, setPais, salvarTags, todosGrupos, tags, tagFilter, onTagFilter,
  onNovaTag, onApagarTag, busy, trash, mensagem, selecionados, batch, setBatch, selectedProfiles,
  iniciarLote, onLoteIniciado,
}: Props) {
  const [gerenciar, setGerenciar] = useState(false);
  const filtros = { pais, paises, setPais, tags, tagFilter, onTagFilter };
  function trocarAba(valor: "todos" | "abertos" | "fechados") {
    onAba(valor);
    onPagina(1);
  }

  return (
    <div className="space-y-3">
          <div className="flex flex-wrap items-center gap-3">
            <div role="tablist" aria-label="Situação dos perfis" className="flex items-center gap-1 rounded-[10px] bg-[#eff1f5] p-[3px]">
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
            </div>

            <label className="ml-auto flex h-[38px] w-[252px] max-sm:w-full items-center gap-2 rounded-[10px] border border-[#e4e7ed] bg-white px-3 text-[#818895] focus-within:border-[#0672ea]">
              <Search size={17} aria-hidden="true" />
              <input
                type="search"
                aria-label="Pesquisar perfis"
                placeholder="Buscar perfis"
                className="h-full min-w-0 w-full bg-transparent text-[13px] text-[#191d26] outline-none placeholder:text-[#818895]"
                value={query}
                onChange={(event) => { onQuery(event.target.value); onPagina(1); }}
              />
            </label>

            <FiltrosDaLista {...filtros} />
            {!trash && <button className={tema.botaoIcone + " max-sm:ml-auto"} aria-label="Gerenciar tags"
              title="Gerenciar tags" aria-expanded={gerenciar} onClick={() => setGerenciar(!gerenciar)}>
              <Tag size={16} aria-hidden="true" />
            </button>}

            <div className="flex items-center gap-1 rounded-[10px] bg-[#eff1f5] p-[3px]">
              <button type="button" className={`grid size-8 place-items-center rounded-[8px] ${!grade ? tema.abaAtiva : tema.abaInativa}`} aria-label="Visualização em lista" aria-pressed={!grade} onClick={() => setGrade(false)}>
                <ListIcon size={16} aria-hidden="true" />
              </button>
              <button type="button" className={`grid size-8 place-items-center rounded-[8px] ${grade ? tema.abaAtiva : tema.abaInativa}`} aria-label="Visualização em grade" aria-pressed={grade} onClick={() => setGrade(true)}>
                <LayoutGrid size={16} aria-hidden="true" />
              </button>
            </div>
          </div>

          <FiltrosAtivos {...filtros} />
          {!trash && gerenciar && (
            <div className="flex flex-wrap items-center gap-1.5" aria-label="Tags do grupo">
              <button type="button" className="flex h-[30px] items-center gap-1.5 rounded-[8px] border border-[#0672ea] px-2.5 text-[12px] font-semibold text-[#0672ea] hover:bg-[#eaf3ff]" onClick={() => onNovaTag()}>
                <Plus size={14} aria-hidden="true" /> Adicionar tag
              </button>
              {tags.map((label) => (
                <div key={label.tag} style={estiloDaEtiqueta(label.color)} className={`group inline-flex items-center rounded-[6px] ${tagFilter === label.tag ? "ring-2 ring-[#0672ea]" : ""}`}>
                  <button type="button" aria-pressed={tagFilter === label.tag} className="flex items-center py-1 pl-2 pr-1 text-[12px] font-medium" onClick={() => { onTagFilter(tagFilter === label.tag ? null : label.tag); onPagina(1); }}>
                    <Etiqueta {...label} insideChip />
                  </button>
                  {!todosGrupos && <button type="button" disabled={busy} className="grid size-[18px] place-items-center rounded-full opacity-0 group-hover:opacity-100 focus-visible:opacity-100" aria-label={`Apagar tag ${label.tag}`} onClick={() => void onApagarTag(label.tag)}>
                    <X size={12} aria-hidden="true" />
                  </button>}
                </div>
              ))}
            </div>
          )}

          {selecionados > 0 && (
            <div className="flex flex-wrap items-center gap-3 rounded-[12px] border border-[#e4e7ed] bg-[#f6f7fa] px-4 py-2 text-[13px] text-[#303643]">
              <span>{selecionados} {selecionados === 1 ? "selecionado" : "selecionados"}</span>
              <AcoesDaSelecao perfis={selectedProfiles} acoes={acoes} lixeira={trash} concluir={onLoteIniciado} />
              {!trash && <TagsEmLote perfis={selectedProfiles} tags={tags} salvar={salvarTags} concluir={onLoteIniciado} />}
              <button type="button" className="text-[#0665cd]" onClick={onLoteIniciado}>Limpar seleção</button>
              <ProfileWarmupDialog batch={batch} setBatch={setBatch} hidden={trash} selectedProfiles={selectedProfiles} iniciar={iniciarLote}
                onStarted={onLoteIniciado} />
            </div>
          )}

          {mensagem && <p role="status" className="text-[13px] text-[#ad5b04]">{mensagem}</p>}
    </div>
  );
}
