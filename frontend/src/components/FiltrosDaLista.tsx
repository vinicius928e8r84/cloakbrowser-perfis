import { ChevronDown, Plus, Tag } from "lucide-react";
import type { Ref } from "react";
import type { Profile } from "../lib/api";
import { estiloDaEtiqueta } from "./LinhaDaHome";

export type Filtros = {
  tags: Profile["tags"];
  filtrosDeTag: string[];
  onAlternarTag: (tag: string) => void;
};

interface Painel {
  aberto: boolean;
  id: string;
}

export function BotaoTags({ aberto, id, ref, filtrando, alternar }: Painel & {
  ref: Ref<HTMLButtonElement>;
  filtrando: boolean;
  alternar: () => void;
}) {
  return <div className="controle-tags" data-ativo={aberto || filtrando}>
    <button type="button" ref={ref} aria-controls={id} aria-expanded={aberto} onClick={alternar}>
      <Tag size={16} aria-hidden="true" /> Tags
      <ChevronDown size={14} aria-hidden="true" />
    </button>
  </div>;
}

export function FiltrosDaLista({ aberto, id, tags, filtrosDeTag, onAlternarTag, nova }: Painel & Filtros & {
  nova?: () => void;
}) {
  return <div id={id} className="faixa-tags" inert={!aberto} aria-hidden={!aberto}>
    <div className="overflow-hidden">
      <div data-expansao={aberto ? "" : undefined} role="group" aria-label="Filtrar perfis por tag" className="flex flex-wrap items-center gap-2 pt-3">
        {nova && <button type="button" className="nova-tag" aria-haspopup="dialog" onClick={nova}>
          <Plus size={15} aria-hidden="true" /> Nova tag
        </button>}
        {tags.map(({ tag, color }) => {
          const ativa = filtrosDeTag.includes(tag);
          return <button key={tag} type="button" aria-pressed={ativa} title={tag}
            onClick={() => onAlternarTag(tag)} style={estiloDaEtiqueta(color ?? tag)}>
            <span className="truncate">{tag}</span>
          </button>;
        })}
        {!tags.length && !nova && <span className="text-[13px] text-[#717885]">Nenhuma tag disponível.</span>}
      </div>
    </div>
  </div>;
}
