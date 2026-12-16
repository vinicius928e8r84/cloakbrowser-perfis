import { Check, Pencil, Trash2 } from "lucide-react";
import { useState, type FormEvent } from "react";
import type { Profile } from "../lib/api";
import { readGroups, saveGroups, tagsDoLocal, type LocalGroups } from "../lib/localGroups";
import { tema, coresDeTag } from "../lib/temaClocap";
import { Etiqueta } from "./LinhaDaHome";
import { ModalDoPainel } from "./ModalDoPainel";
import { useConfirmacao } from "./useConfirmacao";

type Tag = Profile["tags"][number];


interface Props {
  perfil?: Profile;
  grupo: string;
  pasta: string | null;
  local: LocalGroups;
  salvar: (id: string, dados: Pick<Profile, "tags">) => Promise<Profile | undefined>;
  onClose: () => void;
  onAlterar: (anterior: string, proxima: string | null) => void;
}

export function ProfileTagDialog({ perfil, grupo, pasta, local, salvar, onClose, onAlterar }: Props) {
  const destinoGrupo = perfil ? local.membership[perfil.id] ?? "" : grupo;
  const destinoPasta = perfil ? local.subdivisionMembership[perfil.id] ?? null : pasta;
  const [selecionadas, selecionar] = useState(perfil?.tags ?? []);
  const [editando, editar] = useState<Tag>();
  const [nome, setNome] = useState("");
  const [cor, setCor] = useState("#0672ea");
  const [erro, setErro] = useState("");
  const [ocupado, setOcupado] = useState(false);
  const { confirmar, dialogo } = useConfirmacao();
  const disponiveis = [...tagsDoLocal(local, destinoGrupo, destinoPasta), ...(perfil?.tags ?? [])];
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
      setErro("Já existe uma tag com esse nome aqui.");
      return;
    }
    if (perfil?.trava) {
      setErro("Feche os perfis em uso antes de alterar as tags.");
      return;
    }
    if (excluir && (!editando || !await confirmar("Excluir tag?",
      "Remover “" + editando.tag + "” da lista de tags?", "Excluir"))) return;

    setErro("");
    setOcupado(true);
    const nova = { tag, color: cor };
    try {
      if (perfil) {
        const novas = tag ? [...selecionadas, nova] : selecionadas;
        if (!await salvar(perfil.id, { tags: novas })) { setErro("Não foi possível salvar as tags."); return; }
      } else {
        const dados = readGroups();
        const outras = tagsDoLocal(dados, grupo, pasta).filter(t => t.tag !== editando?.tag);
        const atualizadas = excluir ? outras : [...outras, nova];
        if (grupo && pasta) {
          const grupos = dados.tagsPastas ??= {};
          grupos[grupo] = { ...grupos[grupo], [pasta]: atualizadas };
        } else {
          dados.tagsPerfis = atualizadas;
        }
        await saveGroups(dados);
        if (editando && (excluir || editando.tag !== tag)) onAlterar(editando.tag, null);
      }
      onClose();
    } catch {
      setErro("Não foi possível salvar a tag. Tente novamente.");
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
        {!perfil && <p className="text-sm">{pasta ? grupo + " / " + pasta : "Perfis"}</p>}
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
