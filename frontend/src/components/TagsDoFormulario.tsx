import { Check, Plus, X } from "lucide-react";
import { useState } from "react";
import type { Profile } from "../lib/api";
import { tema, coresDeTag } from "../lib/temaClocap";
import { Etiqueta } from "./LinhaDaHome";
import { ModalDoPainel } from "./ModalDoPainel";

type Props = {
  nomePerfil?: string;
  tags: Profile["tags"];
  disponiveis: Profile["tags"];
  atualizar: (tags: Profile["tags"]) => void;
};

export function TagsDoFormulario({ nomePerfil, tags, disponiveis, atualizar }: Props) {
  const [rascunho, selecionar] = useState<Profile["tags"]>();
  const [nome, setNome] = useState("");
  const [cor, setCor] = useState<string>(coresDeTag[0][1]);
  const opcoes = Array.from(new Map([...disponiveis, ...tags].map(t => [t.tag, t])).values());

  function fechar() {
    selecionar(undefined);
    setNome("");
    setCor(coresDeTag[0][1]);
  }
  function salvar() {
    if (!rascunho) return;
    const nomeLimpo = nome.trim();
    const existente = opcoes.find(t => t.tag.toLocaleLowerCase("pt-BR") === nomeLimpo.toLocaleLowerCase("pt-BR"));
    const nova = existente ?? { tag: nomeLimpo, color: cor };
    atualizar(nomeLimpo && !rascunho.some(t => t.tag === nova.tag) ? [...rascunho, nova] : rascunho);
    fechar();
  }
  return <div className="col-span-full">
    <div className="flex flex-wrap items-center gap-2 border-t border-border pt-4">
      <span className="mr-auto text-sm font-medium">Tags</span>
      {!tags.length && <span className="text-[13px] text-[#717885]">Sem tags</span>}
      {tags.map(item => <button type="button" key={item.tag} aria-label={"Remover tag " + item.tag}
        onClick={() => atualizar(tags.filter(t => t.tag !== item.tag))} className="flex items-center gap-1">
        <Etiqueta {...item} /><X size={13} />
      </button>)}
      <button type="button" aria-label="Adicionar tag" aria-haspopup="dialog" className="rounded-lg p-1 hover:bg-[#f6f7fa]" onClick={() => selecionar(tags)}>
        <Plus size={17} />
      </button>
    </div>
    {rascunho && <ModalDoPainel title={nomePerfil ? "Tags de " + nomePerfil : "Tags do novo perfil"} onClose={fechar}>
      <div className="corpo-modal campos-modal">
        {!!opcoes.length && <div className="flex flex-wrap gap-2">
          {opcoes.map(item => {
            const ativa = rascunho.some(t => t.tag === item.tag);
            return <button type="button" key={item.tag} aria-label={item.tag} aria-pressed={ativa}
              onClick={() => selecionar(ativa ? rascunho.filter(t => t.tag !== item.tag) : [...rascunho, item])}
              className="flex items-center gap-1.5 rounded-[9px] border border-border p-1.5 aria-pressed:border-[#0672ea]">
              <Etiqueta {...item} />{ativa && <Check size={14} color="#0672ea" />}
            </button>;
          })}
        </div>}
        <label><span className="label">Nova tag</span>
          <input className="input" placeholder="Nome da tag" maxLength={60} value={nome}
            onChange={e => setNome(e.target.value)} onKeyDown={e => {
              if (e.key === "Enter" && !e.nativeEvent.isComposing) { e.preventDefault(); salvar(); }
            }} />
        </label>
        <div role="group" aria-label="Cor da tag" className="flex flex-wrap gap-3">
          {coresDeTag.map(([rotulo, valor]) => <button key={valor} type="button" aria-label={rotulo} aria-pressed={cor === valor}
            className="grid size-7 place-items-center rounded-full text-white ring-offset-2 aria-pressed:ring-2 aria-pressed:ring-[#0672ea]"
            style={{ backgroundColor: valor }} onClick={() => setCor(valor)}>{cor === valor && <Check size={15} />}</button>)}
        </div>
      </div>
      <footer className="rodape-modal">
        <button type="button" className={tema.botaoSecundario} onClick={fechar}>Cancelar</button>
        <button type="button" className={tema.botaoPrimario} onClick={salvar}>Salvar</button>
      </footer>
    </ModalDoPainel>}
  </div>;
}
