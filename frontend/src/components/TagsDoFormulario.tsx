import { Plus, X } from "lucide-react";
import { useState } from "react";
import type { Profile } from "../lib/api";
import { Etiqueta } from "./LinhaDaHome";

const cores = ["#6366f1", "#22c55e", "#f59e0b", "#ef4444", "#06b6d4", "#a855f7", "#f97316", "#ec4899"];

type Props = {
  tags: Profile["tags"];
  disponiveis: Profile["tags"];
  atualizar: (tags: Profile["tags"]) => void;
};

export function TagsDoFormulario({ tags, disponiveis, atualizar }: Props) {
  const [aberto, setAberto] = useState(false);
  const [nome, setNome] = useState("");
  const [cor, setCor] = useState("#6366f1");
  function adicionar(tag: string, color: string | null) {
    if (!tag || tags.some(t => t.tag.toLocaleLowerCase() === tag.toLocaleLowerCase())) return;
    atualizar([...tags, { tag, color }]);
    setNome("");
  }
  return <div className="col-span-full space-y-3">
    <div className="flex flex-wrap items-center gap-2">
      <span className="mr-auto text-sm font-medium">Tags</span>
      {tags.map(item => <button type="button" key={item.tag} aria-label={"Remover tag " + item.tag}
        onClick={() => atualizar(tags.filter(t => t.tag !== item.tag))} className="flex items-center gap-1">
        <Etiqueta {...item} /><X size={13} />
      </button>)}
      <button type="button" aria-label="Adicionar tag" aria-expanded={aberto} className="rounded-lg p-1 hover:bg-[#f6f7fa]" onClick={() => setAberto(!aberto)}>
        <Plus size={17} />
      </button>
    </div>
    {aberto && <div className="grid gap-3 rounded-xl border border-border p-3">
      <div className="flex flex-wrap items-center gap-2">
        {disponiveis.filter(item => !tags.some(t => t.tag === item.tag)).map(item =>
          <button type="button" key={item.tag} onClick={() => adicionar(item.tag, item.color)}><Etiqueta {...item} /></button>)}
        {cores.map(c => <button key={c} type="button" aria-label={"Cor " + c} aria-pressed={cor === c}
          className="size-5 rounded-full aria-pressed:ring-2 aria-pressed:ring-blue-500 aria-pressed:ring-offset-2"
          style={{ background: c }} onClick={() => setCor(c)} />)}
      </div>
      <div className="flex gap-2">
        <input className="input flex-1" aria-label="Nova tag" placeholder="Nova tag" maxLength={60} value={nome}
          onChange={e => setNome(e.target.value)} onKeyDown={e => {
            if (e.key === "Enter") { e.preventDefault(); adicionar(nome.trim(), cor); }
          }} />
        <button type="button" disabled={!nome.trim()} className="btn-secondary" onClick={() => adicionar(nome.trim(), cor)}>Adicionar</button>
      </div>
    </div>}
  </div>;
}
