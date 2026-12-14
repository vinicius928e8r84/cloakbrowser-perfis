import { CompartilharPerfil } from "./CompartilharPerfil";
import { usePlano } from "../lib/planoDaConta";
import { MenuDeAcoes } from "./MenuDeAcoes";
import { ConexaoNaLista } from "./ConexaoNaLista";
import { createPortal } from "react-dom";
import { useEffect, useState } from "react";
import { Trash2, Share2, Pin, PinOff, Archive, ArchiveRestore, AlignLeft, CircleCheck, CircleAlert, Loader2, ArrowLeftRight, ClipboardPlus, Copy, Flame, FolderInput, Pencil, Bot, Play, Power, RotateCcw, Tag } from "lucide-react";
import { EstadoNaLista } from "./EstadoNaLista";
import type { ItemDoLote } from "../lib/loteApi";
import { api, type Profile, type ProxyTestResult } from "../lib/api";
import { ModalDoPainel } from "./ModalDoPainel";
import { tema, coresDaEtiqueta, estiloDoSelo } from "../lib/temaClocap";


function proxyAddress(raw: string) {
  try {
    const url = new URL(raw.includes("://") ? raw : `http://${raw}`);
    return { host: url.hostname, scheme: url.protocol.slice(0, -1).toUpperCase() };
  } catch {
    return { host: "Proxy configurada", scheme: "" };
  }
}

export function estiloDaEtiqueta(valor: string | null | undefined) {
  if (valor && /^#[0-9a-f]{6}$/i.test(valor)) return { color: `light-dark(color-mix(in srgb, ${valor} 66%, #102030), color-mix(in srgb, ${valor} 35%, white))`, backgroundColor: `${valor}22` };
  const cores = coresDaEtiqueta(valor ?? "");
  return estiloDoSelo(cores.fundo, cores.texto);
}

export function Etiqueta({ tag, color = null, insideChip = false }: { tag: string; color?: string | null; insideChip?: boolean }) {
  return <span className={`inline-flex items-center rounded-[6px] px-2 py-0.5 text-[12px] font-medium ${insideChip ? "" : "max-w-full truncate"}`}
    style={estiloDaEtiqueta(color ?? tag)}>{tag}</span>;
}

interface Props {
  profile: Profile;
  directIp: string | null;
  itemDoLote?: ItemDoLote;
  checked: boolean;
  onCheck: () => void;
  onEdit: () => void;
  onDescription: () => void;
  onRename: (name: string) => Promise<boolean>;
  onView: () => void;
  onToggleRun: () => Promise<void>;
  onTags: () => void;
  onDuplicate: () => void;
  onNewTask: () => void;
  onReset: () => Promise<void>;
  onArchive: () => Promise<void>;
  onPurge?: () => Promise<void>;
  onRestore: () => Promise<void>;
  onWarmup: () => Promise<void>;
  onMove: () => void;
  podeEditar?: boolean;
  podeMover?: boolean;
  podeCriarTarefa?: boolean;
  pessoal?: boolean;
  fixado?: boolean;
  onFixar?: () => void;
}

export function LinhaDaHome({ profile, directIp, itemDoLote, checked, onCheck, onEdit, onDescription, onRename, onView, onToggleRun, onTags, onDuplicate, onNewTask, onReset, onArchive, onPurge, onRestore, onWarmup, onMove, pessoal, fixado = false, onFixar, podeEditar = true, podeMover = true, podeCriarTarefa = true }: Props) {
  const essencial = usePlano().plano === "essencial";
  const [compartilhando, compartilhar] = useState(false);
  const [nameDraft, setNameDraft] = useState<string | null>(null);
  const [renaming, setRenaming] = useState(false);
  const [runningAction, setRunningAction] = useState(false);
  const [proxyCheck, setProxyCheck] = useState<{ proxy: string | null; result: ProxyTestResult }>();
  const [testing, setTesting] = useState(false);
  const [conexao, setConexao] = useState(false);
  const [erroNome, setErroNome] = useState("");
  const originIp = profile.creator_ip || directIp;
  const config = profile.proxy ? proxyAddress(profile.proxy) : null;
  const result = proxyCheck?.proxy === profile.proxy ? proxyCheck?.result : undefined;
  const location = [result?.country, result?.city, result?.region].filter(Boolean).join(" · ");
  const proxyStatus = testing ? "Testando…" : result ? result.ok ? (config ? "Proxy conectada" : "Conexão direta ativa") : "Falha na conexão" : "";
  const archived = Boolean(profile.archived_at);
  const locked = Boolean(profile.trava);
  const running = profile.status === "running";
  const automatico = running && profile.em_automacao;

  async function testProxy(mostrar = true) {
    const proxy = profile.proxy;
    if (mostrar) setConexao(true);
    setTesting(true);
    try {
      if (proxy) {
        setProxyCheck({ proxy, result: await api.testProxy(proxy) });
      } else {
        const { ip } = await api.directIp();
        setProxyCheck({ proxy, result: { ok: Boolean(ip), ip } });
      }
    } catch {
      setProxyCheck({ proxy, result: { ok: false } });
    } finally {
      setTesting(false);
    }
  }

  useEffect(() => {
    void testProxy(false);
    const timer = window.setInterval(() => { void testProxy(false); }, 60000);
    return () => window.clearInterval(timer);
  }, [profile.proxy]);

  async function commitName() {
    const name = nameDraft?.trim();
    if (!name || archived || locked || renaming) return;
    if (name === profile.name) { setNameDraft(null); return; }
    setRenaming(true);
    try {
      if (await onRename(name)) setNameDraft(null);
      else setErroNome("Não foi possível salvar o nome. Confira se ele já está em uso.");
    } catch {
      setErroNome("Não foi possível salvar o nome.");
    } finally { setRenaming(false); }
  }

  async function toggleRun() {
    setRunningAction(true);
    try { await onToggleRun(); } finally { setRunningAction(false); }
  }

  const ip = (config ? result?.ip || config.host : originIp) || "IP indisponível";

  return (
    <tr data-arquivado={archived || undefined} className="border-t border-[#eaecf0] align-middle hover:bg-[#fbfcfe]">
      <td className="pl-5 pr-2 py-4">
        <input type="checkbox" aria-label={`Selecionar ${profile.name}`} checked={checked} onChange={onCheck}
          className="size-4 rounded-[5px] border-[#d3d8e0] text-[#0672ea]" />
      </td>
      <td className="py-4 pr-4">
        <div className="flex items-center gap-3">
          {!archived && (
            <button
              type="button"
              disabled={locked || runningAction}
              aria-label={`${automatico ? "Ver janela de" : running ? "Parar" : "Abrir"} ${profile.name}${automatico ? " (em automação)" : ""}`}
              title={automatico ? "Ver janela da automação" : running ? "Fechar perfil" : "Abrir perfil"}
              onClick={() => void toggleRun()}
              className="acionar-perfil grid size-9 shrink-0 place-items-center rounded-full transition-colors disabled:opacity-50"
              style={automatico ? estiloDoSelo("#e3efff", "#185fb9") : running ? estiloDoSelo("#ffebeb", "#df3542") : estiloDoSelo("#e1f6ec", "#058551")}
            >
              {automatico ? <Bot size={19} aria-hidden="true" /> : running ? <Power size={17} aria-hidden="true" /> : <Play fill="currentColor" size={15} aria-hidden="true" />}
            </button>
          )}
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <button type="button" disabled={renaming} onClick={archived || !podeEditar ? onView : onEdit}
                className="block max-w-full truncate text-left text-sm font-semibold text-[#191d26] enabled:hover:text-[#0672ea]">
                {profile.name}
              </button>
            </div>
            <time dateTime={profile.last_opened_at || undefined} title={profile.last_opened_at ? new Date(profile.last_opened_at).toLocaleString("pt-BR") : "Sem abertura registrada"}
              className="block text-[12px] text-[#717885]">
              {profile.last_opened_at ? new Date(profile.last_opened_at).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" }) : "Sem abertura registrada"}
              {locked ? " · Em uso em outro Mac" : ""}
            </time>
            <div className="detalhes-linha">
              {itemDoLote && <EstadoNaLista item={itemDoLote} />}
            </div>
          </div>
        </div>
      </td>
      <td className="py-4 pr-4">
        <ConexaoNaLista perfil={profile} pais={result?.country} ip={ip} testando={testing} ok={result?.ok} abrir={() => void testProxy()} />
        {conexao && createPortal(<ModalDoPainel title="Teste de conexão" onClose={() => setConexao(false)}>
          <div className="corpo-modal">
            <div className="linha-painel">
              <span className="icone-tile" data-cor={testing ? 0 : result?.ok ? 2 : 4}>
                {testing ? <Loader2 size={20} className="animate-spin" /> : result?.ok ? <CircleCheck size={20} /> : <CircleAlert size={20} />}
              </span>
              <span role="status">{proxyStatus}<small>{profile.name}</small></span>
              {!testing && result?.latency_ms != null && <span className="ml-auto">{result.latency_ms} ms</span>}
            </div>
            {location && !testing && <div className="linha-painel justify-between">Localização<span>{location}</span></div>}
            <div className="linha-painel justify-between">Endereço IP<span>{testing ? "…" : result?.ip || "Indisponível"}</span></div>
            <div className="linha-painel justify-between">Tipo de conexão<span>{config ? config.scheme || "Proxy" : "Direta"}</span></div>
          </div>
          <footer className="rodape-modal">
            <button type="button" className={tema.botaoSecundario} disabled={testing} onClick={() => void testProxy()}>Testar de novo</button>
            <button type="button" className={tema.botaoPrimario} onClick={() => setConexao(false)}>Concluir</button>
          </footer>
        </ModalDoPainel>, document.body)}
      </td>
      <td className="py-4 pr-4">
        <button type="button" disabled={locked || archived || !podeEditar} className="flex flex-wrap items-center gap-1.5 text-left disabled:opacity-60"
          onClick={onTags} aria-label={`Editar tags de ${profile.name}`}>
          {profile.tags.length ? profile.tags.slice(0, 2).map((tag) => <Etiqueta key={tag.tag} {...tag} />) : (
            <span className="inline-flex items-center gap-1 text-[12px] text-[#818895]"><Tag size={13} aria-hidden="true" /> Adicionar tags</span>
          )}
        </button>
      </td>
      <td className="py-4 pr-4">
        {profile.archived_at ? <time dateTime={profile.archived_at}>
          {new Date(profile.archived_at).toLocaleDateString("pt-BR", { day: "numeric", month: "short" })}
        </time> : <button type="button" disabled={!podeEditar} aria-label={`Abrir descrição de ${profile.name}`} onClick={onDescription}
          className="descricao-na-lista w-full text-left text-[13px]" title={profile.notes || undefined}>
          <span className="line-clamp-2">{profile.notes?.trim() || "Adicionar descrição"}</span>
        </button>}
      </td>
      <td className="acoes-do-perfil py-4 pr-4">
        {archived ? podeEditar && <div className="flex items-center justify-end gap-1"><button className="grid size-8 place-items-center rounded-[8px] text-[#414856] hover:bg-[#eff1f5]" onClick={() => void onRestore()} aria-label="Restaurar perfil"><ArchiveRestore size={15} aria-hidden="true" /><span className="max-xl:hidden">Restaurar</span></button>
          <button type="button" className="grid size-8 shrink-0 place-items-center rounded-[8px] text-[#bd303a] hover:bg-red-50" aria-label={`Apagar ${profile.name} permanentemente`} title="Apagar permanentemente" onClick={() => void onPurge?.()}><Trash2 size={15} /></button>
        </div> : (
          <div className="relative flex items-center justify-end gap-1">
            <button type="button" className={`${tema.botaoIcone} pino-do-perfil`} aria-pressed={fixado}
              aria-label={`${fixado ? "Desafixar" : "Fixar"} ${profile.name}`} title={fixado ? "Desafixar perfil" : "Fixar perfil"}
              onClick={onFixar}>
              {fixado ? <PinOff size={16} /> : <Pin size={16} />}
            </button>
            <MenuDeAcoes rotulo={`Opções de ${profile.name}`} itens={[
                  { title: "Editar perfil", icon: Pencil, action: onEdit, disabled: !podeEditar },
                  { title: "Descrição", icon: AlignLeft, action: onDescription, disabled: !podeEditar },
                  { title: "Testar conexão", icon: ArrowLeftRight, action: () => testProxy(), disabled: testing },
                  { title: "Editar tags", icon: Tag, action: onTags, disabled: locked || !podeEditar },
                  { title: "Aquecimento", icon: Flame, action: onWarmup, disabled: locked || running || !podeEditar },
                  { title: "Nova tarefa", icon: ClipboardPlus, action: onNewTask, disabled: locked || !podeCriarTarefa },
                  ...(pessoal && podeEditar ? [{ title: "Compartilhar perfil", icon: Share2, action: () => compartilhar(true), disabled: false }] : []),
                  { title: "Duplicar", icon: Copy, action: onDuplicate, disabled: locked || !podeEditar || essencial },
                  { title: "Redefinir sessão", icon: RotateCcw, action: onReset, disabled: locked || running || !podeEditar },
                  { title: "Mover para grupo", icon: FolderInput, action: onMove, disabled: !podeMover },
                  { title: "Mover para a lixeira", icon: Archive, action: onArchive, disabled: locked || !podeEditar },
                ]} />
            {compartilhando && createPortal(<CompartilharPerfil id={profile.id} nome={profile.name} fechar={() => compartilhar(false)} />, document.body)}
            {nameDraft !== null && createPortal(<ModalDoPainel title="Renomear perfil" onClose={() => { if (!renaming) setNameDraft(null); }}>
              <form onSubmit={event => { event.preventDefault(); void commitName(); }}>
                <div className="corpo-modal campos-modal">
                  <label><span className="label">Nome</span>
                    <input className="input" value={nameDraft} required disabled={renaming}
                      onFocus={event => event.target.select()} onChange={event => { setErroNome(""); setNameDraft(event.target.value); }} />
                  </label>
                  {erroNome && <p role="alert" className="text-red-700">{erroNome}</p>}
                </div>
                <footer className="rodape-modal">
                  <button type="button" disabled={renaming} onClick={() => setNameDraft(null)} className={tema.botaoSecundario}>Cancelar</button>
                  <button type="submit" disabled={renaming || !nameDraft.trim()} className={tema.botaoPrimario}>Salvar</button>
                </footer>
              </form>
            </ModalDoPainel>, document.body)}
          </div>
        )}
      </td>
    </tr>
  );
}
