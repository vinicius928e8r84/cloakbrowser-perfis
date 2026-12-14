import { Check, ChevronDown, Plus, Tag, X } from "lucide-react";
import type { Ref } from "react";
import type { Profile } from "../lib/api";
import { estiloDaEtiqueta } from "./LinhaDaHome";

export type Filtros = {
  tags: Profile["tags"];
  tagFilter: string | null;
  onTagFilter: (tag: string | null) => void;
};

interface Painel {
  aberto: boolean;
  id: string;
}

export function BotaoTags({ aberto, id, ref, ativa, alternar, limpar }: Painel & {
  ref: Ref<HTMLButtonElement>;
  ativa?: Profile["tags"][number];
  alternar: () => void;
  limpar: () => void;
}) {
  return <div className="controle-tags" data-ativo={aberto || !!ativa}>
    <button type="button" ref={ref} aria-controls={id} aria-expanded={aberto} onClick={alternar}>
      <Tag size={16} aria-hidden="true" /> Tags
      <ChevronDown size={14} aria-hidden="true" />
    </button>
    {ativa && <button type="button" className="tag-ativa" style={estiloDaEtiqueta(ativa.color ?? ativa.tag)}
      aria-label={"Remover filtro de tag " + ativa.tag} title={"Remover filtro de tag " + ativa.tag} onClick={limpar}>
      <span className="truncate">{ativa.tag}</span><X size={13} aria-hidden="true" />
    </button>}
  </div>;
}

export function FiltrosDaLista({ aberto, id, tags, tagFilter, onTagFilter, nova }: Painel & Filtros & {
  nova?: () => void;
}) {
  return <div id={id} className="faixa-tags" inert={!aberto} aria-hidden={!aberto}>
    <div className="overflow-hidden">
      <div role="group" aria-label="Filtrar perfis por tag" className="flex flex-wrap items-center gap-2 pt-3">
        {nova && <button type="button" className="nova-tag" aria-haspopup="dialog" onClick={nova}>
          <Plus size={15} aria-hidden="true" /> Nova tag
        </button>}
        {tags.map(({ tag, color }) => {
          const ativa = tagFilter === tag;
          return <button key={tag} type="button" aria-pressed={ativa} title={tag}
            onClick={() => onTagFilter(ativa ? null : tag)} style={estiloDaEtiqueta(color ?? tag)}>
            {ativa && <Check size={14} aria-hidden="true" />}
            <span className="truncate">{tag}</span>
          </button>;
        })}
        {!tags.length && !nova && <span className="text-[13px] text-[#717885]">Nenhuma tag disponível.</span>}
      </div>
    </div>
  </div>;
}
