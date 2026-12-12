import { SlidersHorizontal, X } from "lucide-react";
import { useState } from "react";
import type { Profile } from "../lib/api";
import { tema } from "../lib/temaClocap";
import { ModalDoPainel } from "./ModalDoPainel";

export type Filtros = {
  pais: string;
  paises: string[];
  setPais: (valor: string) => void;
  tags: Profile["tags"];
  tagFilter: string | null;
  onTagFilter: (tag: string | null) => void;
};

export function FiltrosDaLista({ pais, paises, setPais, tags, tagFilter, onTagFilter }: Filtros) {
  const [aberto, setAberto] = useState(false);
  const total = Number(!!pais) + Number(!!tagFilter);
  return <>
    <button type="button" className={tema.botaoSecundario} aria-haspopup="dialog" onClick={() => setAberto(true)}>
      <SlidersHorizontal size={16} aria-hidden="true" /> Filtros {total || ""}
    </button>
    {aberto && <ModalDoPainel title="Filtrar perfis" onClose={() => setAberto(false)}>
      <form className="grid gap-4 p-[22px]" onSubmit={event => {
        event.preventDefault();
        const dados = new FormData(event.currentTarget);
        setPais(String(dados.get("pais") ?? ""));
        onTagFilter(String(dados.get("tag") ?? "") || null);
        setAberto(false);
      }}>
        <label className={tema.rotulo}>Localização
          <select name="pais" className="input mt-1" defaultValue={pais} aria-describedby="origem-do-pais">
            <option value="">Todos os países</option>
            {paises.map(valor => <option key={valor}>{valor}</option>)}
          </select>
        </label>
        <p id="origem-do-pais" className="-mt-2 text-xs text-[#68707e]">Região definida no idioma do perfil.</p>
        <label className={tema.rotulo}>Tag
          <select name="tag" className="input mt-1" defaultValue={tagFilter ?? ""}>
            <option value="">Todas as tags</option>
            {tags.map(item => <option key={item.tag}>{item.tag}</option>)}
          </select>
        </label>
        <div className="flex flex-wrap justify-end gap-2 border-t border-border pt-4">
          <button className={tema.botaoSecundario} type="button" onClick={() => setAberto(false)}>Cancelar</button>
          <button className={tema.botaoPrimario} type="submit">Aplicar filtros</button>
        </div>
      </form>
    </ModalDoPainel>}
  </>;
}

export function FiltrosAtivos({ pais, tagFilter, setPais, onTagFilter }: Filtros) {
  if (!pais && !tagFilter) return null;
  const estilo = "flex items-center gap-1 rounded-lg bg-[#eaf3ff] px-2 py-1 text-[13px] text-[#0665cd]";
  return <div className="flex flex-wrap items-center gap-2" aria-label="Filtros ativos">
    {pais && <button type="button" className={estilo} aria-label={"Remover localização " + pais} onClick={() => setPais("")}>{pais} <X size={14} /></button>}
    {tagFilter && <button type="button" className={estilo} aria-label={"Remover filtro de tag " + tagFilter} onClick={() => onTagFilter(null)}>{tagFilter} <X size={14} /></button>}
    <button type="button" onClick={() => { setPais(""); onTagFilter(null); }} className="text-[13px] text-[#0672ea]">Limpar filtros</button>
  </div>;
}
