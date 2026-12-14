import { Check, Pencil, Trash2 } from "lucide-react";
import { useState, type FormEvent } from "react";
import type { Profile } from "../lib/api";
import { general, readGroups, saveGroups, type LocalGroups } from "../lib/localGroups";
import { tema, coresDeTag } from "../lib/temaClocap";
import { Etiqueta } from "./LinhaDaHome";
import { ModalDoPainel } from "./ModalDoPainel";
import { useConfirmacao } from "./useConfirmacao";

type Tag = Profile["tags"][number];


interface Props {
  perfil?: Profile;
  grupo: string;
  local: LocalGroups;
  ativos: Profile[];
  salvar: (id: string, dados: Pick<Profile, "tags">) => Promise<Profile | undefined>;
  onClose: () => void;
  onAlterar: (anterior: string, proxima: string | null) => void;
}

export function ProfileTagDialog({ perfil, grupo, local, ativos, salvar, onClose, onAlterar }: Props) {
  const [destino, setDestino] = useState(perfil ? local.membership[perfil.id] ?? general : grupo || local.groups[0] || general);
  const [selecionadas, selecionar] = useState(perfil?.tags ?? []);
  const [editando, editar] = useState<Tag>();
  const [nome, setNome] = useState("");
  const [cor, setCor] = useState("#0672ea");
  const [erro, setErro] = useState("");
  const [ocupado, setOcupado] = useState(false);
  const { confirmar, dialogo } = useConfirmacao();
  const integrantes = ativos.filter(p => (local.membership[p.id] ?? general) === destino);
  const disponiveis = perfil && !grupo
    ? [...Object.values(local.tags).flat(), ...ativos.flatMap(p => p.tags)]
    : [...(local.tags[destino] ?? []), ...integrantes.flatMap(p => p.tags)];
  const tags = Array.from(new Map(disponiveis.map(item => [item.tag, item])).values());

  function iniciar(item?: Tag) {
    editar(item);
    setNome(item?.tag ?? "");
    setCor(item?.color ?? "#0672ea");
    setErro("");
  }

  function alternar(item: Tag) {
    if (!perfil) { iniciar(item); return; }
    selecionar(atual => atual.some(t => t.tag === item.tag)
      ? atual.filter(t => t.tag !== item.tag) : [...atual, item]);
  }

  async function aplicar(excluir: boolean) {
    const tag = nome.trim();
    if (ocupado || (!excluir && !tag && !perfil)) return;
    if (!excluir && tag && tags.some(t => t.tag !== editando?.tag &&
      t.tag.toLocaleLowerCase("pt-BR") === tag.toLocaleLowerCase("pt-BR"))) {
      setErro("Já existe uma tag com esse nome neste grupo.");
      return;
    }
    const alvos = editando ? integrantes.filter(p => p.tags.some(t => t.tag === editando.tag)) : [];
    if (perfil?.trava || alvos.some(p => p.trava)) {
      setErro("Feche os perfis em uso antes de alterar as tags.");
      return;
    }
    if (excluir && (!editando || !await confirmar("Excluir tag?",
      "Remover “" + editando.tag + "” dos perfis ativos do grupo " + destino + "?", "Excluir"))) return;

    setErro("");
    setOcupado(true);
    const nova = { tag, color: cor };
    try {
      if (perfil) {
        const novas = tag ? [...selecionadas, nova] : selecionadas;
        if (!await salvar(perfil.id, { tags: novas })) { setErro("Não foi possível salvar as tags."); return; }
      }
      for (const alvo of alvos) {
        const alteradas = alvo.tags.flatMap(t => t.tag !== editando?.tag ? [t] : excluir ? [] : [nova]);
        if (!await salvar(alvo.id, { tags: alteradas })) {
          setErro("Não foi possível concluir. Confira as tags dos perfis antes de tentar de novo.");
          return;
        }
      }
      if (tag || excluir) {
        const dados = readGroups();
        const outras = (dados.tags[destino] ?? []).filter(t => t.tag !== editando?.tag);
        dados.tags[destino] = excluir ? outras : [...outras, nova];
        await saveGroups(dados);
      }
      if (editando) onAlterar(editando.tag, excluir ? null : tag);
      onClose();
    } catch {
      setErro("A alteração pode ter ficado incompleta. Confira as tags deste grupo.");
    } finally { setOcupado(false); }
  }

  function enviar(event: FormEvent) {
    event.preventDefault();
    void aplicar(false);
  }

  const titulo = perfil ? "Tags de " + perfil.name : editando ? "Editar tag" : "Gerenciar tags";
  return <ModalDoPainel title={titulo} onClose={() => { if (!ocupado) onClose(); }}>
    <form onSubmit={enviar}>
      <fieldset disabled={ocupado} className="corpo-modal campos-modal min-w-0">
        {!grupo && !perfil && !editando && <label><span className="label">Grupo</span>
          <select className="input" value={destino} onChange={e => { setDestino(e.target.value); iniciar(); }}>
            {local.groups.map(item => <option key={item}>{item}</option>)}
          </select>
        </label>}
        {!editando && !!tags.length && <div className="flex flex-wrap gap-2">
          {tags.map(item => {
            const ativa = selecionadas.some(t => t.tag === item.tag);
            return <button type="button" key={item.tag} onClick={() => alternar(item)}
              aria-pressed={perfil ? ativa : undefined} aria-label={perfil ? item.tag : "Editar tag " + item.tag}
              className="flex min-w-0 items-center gap-1.5 rounded-[9px] border border-[#e4e7ed] py-1 pl-1 pr-2 text-[#697180] hover:bg-[#f6f7fa] aria-pressed:border-[#0672ea]">
              <Etiqueta {...item} />{perfil ? ativa && <Check size={14} color="#0672ea" /> : <Pencil size={12} />}
            </button>;
          })}
        </div>}
        <label><span className="label">{editando ? "Nome" : "Nova tag"}</span>
          <input className="input" value={nome} maxLength={60} required={!perfil} placeholder="Nome da tag"
            onChange={event => { setNome(event.target.value); setErro(""); }} />
        </label>
        <fieldset className="flex min-w-0 flex-wrap gap-3">
          <legend className="label">Cor</legend>
          {coresDeTag.map(([rotulo, valor]) => <button type="button" aria-label={rotulo} title={rotulo}
            className="grid size-7 place-items-center rounded-full text-white ring-offset-2 aria-pressed:ring-2 aria-pressed:ring-[#0672ea]"
            key={valor} style={{ backgroundColor: valor }} aria-pressed={cor === valor} onClick={() => setCor(valor)}>
            {cor === valor && <Check size={15} />}
          </button>)}
        </fieldset>
        {erro && <p role="alert" className="text-red-700">{erro}</p>}
      </fieldset>
      <footer className="rodape-modal">
        {editando && <button type="button" className={tema.botaoIcone + " mr-auto"} aria-label="Excluir tag"
          disabled={ocupado} onClick={() => void aplicar(true)}><Trash2 size={17} color="#d73541" /></button>}
        <button type="button" className={tema.botaoSecundario} disabled={ocupado} onClick={() => editando ? iniciar() : onClose()}>Cancelar</button>
        <button type="submit" className={tema.botaoPrimario} disabled={ocupado || (!perfil && !nome.trim())}>
          {perfil || editando ? "Salvar" : "Adicionar tag"}
        </button>
      </footer>
    </form>
    {dialogo}
  </ModalDoPainel>;
}
