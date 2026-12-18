import { campos } from "./ColunasDosPerfis";
import { exemploDeAbertura } from "../lib/exemploDeAbertura";
import { CompartilharPerfil } from "./CompartilharPerfil";
import { usePlano } from "../lib/planoDaConta";
import { MenuDeAcoes } from "./MenuDeAcoes";
import { SaudeDaConexao } from "./SaudeDaConexao";
import { useSaudeConexao } from "../hooks/useSaudeConexao";
import { alertaDeRede, amostraAtual, type TestePontual } from "../lib/saudeConexao";
import { ConexaoNaLista } from "./ConexaoNaLista";
import { createPortal } from "react-dom";
import { useEffect, useRef, useState } from "react";
import { Trash2, Share2, Pin, PinOff, ArchiveRestore, AlignLeft, ArrowLeftRight, ClipboardPlus, Copy, Flame, FolderInput, Pencil, Bot, Play, Power, RotateCcw, Tag } from "lucide-react";
import { ProcessoNaLista } from "./ProcessoNaLista";
import type { ItemDoLote } from "../lib/loteApi";
import { api, type Profile, type ProxyTestResult } from "../lib/api";
import { ModalDoPainel } from "./ModalDoPainel";
import { tema, coresDaEtiqueta, estiloDoSelo } from "../lib/temaClocap";


function proxyAddress(raw: string) {
  const scheme = raw.includes("://") ? raw.split("://")[0]?.toUpperCase() : "HTTP";
  return { scheme: scheme && ["HTTP", "HTTPS", "SOCKS5"].includes(scheme) ? scheme : "Proxy" };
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
  colunas?: typeof campos;
  profile: Profile;
  directIp: string | null;
  itemDoLote?: ItemDoLote;
  abrirLoja?: () => void;
  abrirLote?: () => void;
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
  podeUsar?: boolean;
  podeMover?: boolean;
  podeCriarTarefa?: boolean;
  pessoal?: boolean;
  fixado?: boolean;
  onFixar?: () => void;
}

export function LinhaDaHome({ colunas = campos, profile, directIp, itemDoLote, abrirLoja, abrirLote, checked, onCheck, onEdit, onDescription, onRename, onView, onToggleRun, onTags, onDuplicate, onNewTask, onReset, onArchive, onPurge, onRestore, onWarmup, onMove, pessoal, fixado = false, onFixar, podeEditar = true, podeUsar = true, podeMover = true, podeCriarTarefa = true }: Props) {
  const essencial = usePlano().plano === "essencial";
  const [compartilhando, compartilhar] = useState(false);
  const [nameDraft, setNameDraft] = useState<string | null>(null);
  const [renaming, setRenaming] = useState(false);
  const [runningAction, setRunningAction] = useState(false);
  const [proxyCheck, setProxyCheck] = useState<{ proxy: string | null; result: TestePontual }>();
  const [testing, setTesting] = useState(false);
  const [conexao, setConexao] = useState(false);
  const [erroNome, setErroNome] = useState("");
  const monitor = useSaudeConexao(profile, conexao);
  const alerta = alertaDeRede(monitor.dados);
  const consulta = useRef<AbortController | null>(null);
  const config = profile.proxy ? proxyAddress(profile.proxy) : null;
  const result = proxyCheck?.proxy === profile.proxy ? proxyCheck?.result : undefined;
  const archived = Boolean(profile.archived_at);
  const locked = Boolean(profile.trava);
  const exemplo = exemploDeAbertura(profile);
  const running = profile.status === "running" || exemplo === "Perfil aberto";
  const automatico = (running && profile.em_automacao) || exemplo === "Agente abrindo o perfil";

  async function testProxy(mostrar = true) {
    const proxy = profile.proxy;
    if (mostrar) setConexao(true);
    consulta.current?.abort();
    const controle = new AbortController();
    consulta.current = controle;
    setTesting(true);
    try {
      let resultado: ProxyTestResult;
      if (proxy) resultado = await api.testProxy(proxy, controle.signal);
      else {
        const { ip } = await api.directIp();
        resultado = { ok: Boolean(ip), ip };
      }
      if (!controle.signal.aborted) setProxyCheck({ proxy, result: { ...resultado, quando: Date.now() } });
    } catch {
      if (!controle.signal.aborted) setProxyCheck({ proxy, result: { ok: false, quando: Date.now() } });
    } finally {
      if (!controle.signal.aborted) setTesting(false);
    }
  }

  useEffect(() => {
    if (monitor.dados?.ativo) { setTesting(false); return () => consulta.current?.abort(); }
    void testProxy(false);
    const timer = window.setInterval(() => { void testProxy(false); }, 60000);
    return () => { window.clearInterval(timer); consulta.current?.abort(); };
  }, [profile.id, profile.proxy, profile.last_opened_at, Boolean(monitor.dados?.ativo)]);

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

  const amostra = amostraAtual(monitor.dados, result);
  const ip = (amostra ? amostra.ip : result?.ip || (!result && !config ? directIp : null)) || "IP indisponível";

  return (
    <tr data-arquivado={archived || undefined} className="border-t border-(--ui-borda) align-middle">
      <td>
        <input type="checkbox" aria-label={`Selecionar ${profile.name}`} checked={checked} onChange={onCheck}
          className="size-4 rounded-[5px] border-[#d3d8e0] text-[#0672ea]" />
      </td>
      {!archived && <td>
            <button
              type="button"
              disabled={!podeUsar || locked || runningAction || Boolean(exemplo)}
              aria-label={exemplo ? exemplo + " · " + profile.name : `${automatico ? "Ver janela de" : running ? "Parar" : "Abrir"} ${profile.name}${automatico ? " (em automação)" : ""}`}
              title={!podeUsar ? "Acesso somente para visualizar" : exemplo ? exemplo + " (demonstração)" : automatico ? "Ver janela da automação" : running ? "Fechar perfil" : "Abrir perfil"}
              onClick={() => void toggleRun()}
              className="acionar-perfil" data-ativo={running || automatico || undefined} data-automacao={automatico || undefined} data-exemplo={exemplo ? "" : undefined}
            >
              {automatico ? <Bot size={19} aria-hidden="true" /> : running ? <Power size={17} aria-hidden="true" /> : <Play fill="currentColor" size={15} aria-hidden="true" />}
            </button>
      </td>}
      {colunas.map(c => {
        switch (c) {
          case "perfil": return <td key={c} className="identidade-perfil">
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <button type="button" disabled={renaming} onClick={archived || !podeEditar ? onView : onEdit}
                title={profile.name} className="block max-w-full truncate text-left text-sm font-semibold text-[#191d26] enabled:hover:text-[#0672ea]">
                {profile.name}
              </button>
            </div>
            {(exemplo || running) ? <span className="block text-[12px] text-(--ui-auxiliar)">{exemplo ?? (profile.modo_agente === 'aguardando' ? 'Aguardando você' : profile.modo_agente === 'manual' ? 'Controle temporário' : automatico ? 'Em automação' : 'Perfil aberto')}</span> : <time dateTime={profile.last_opened_at || undefined} title={profile.last_opened_at ? new Date(profile.last_opened_at).toLocaleString("pt-BR") : "Sem abertura registrada"}
              className="block text-[12px] text-[#717885]">
              {profile.last_opened_at ? new Date(profile.last_opened_at).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" }) : "Sem abertura registrada"}
              {locked ? " · Em uso em outro Mac" : ""}
            </time>}
          </div>
          </td>;
          case "conexao": return <td key={c}>
        <ConexaoNaLista perfil={profile} pais={result?.country} ip={ip} testando={testing}
          ok={amostra ? Boolean(amostra.ip) : result?.ok} alerta={alerta} abrir={() => void testProxy()} />
          </td>;
          case "tag": return <td key={c}>
        <button type="button" disabled={locked || archived || !podeEditar} className="flex flex-wrap items-center gap-1.5 text-left disabled:opacity-60"
          onClick={onTags} aria-label={`Editar tags de ${profile.name}`}>
          {profile.tags.length ? profile.tags.slice(0, 2).map((tag) => <Etiqueta key={tag.tag} {...tag} />) : (
            <span className="inline-flex items-center gap-1 text-[12px] text-[#818895]"><Tag size={13} aria-hidden="true" /> Adicionar tags</span>
          )}
        </button>
          </td>;
          case "descricao": return <td key={c}>
        {profile.archived_at ? <time dateTime={profile.archived_at}>
          {new Date(profile.archived_at).toLocaleDateString("pt-BR", { day: "numeric", month: "short" })}
        </time> : <button type="button" disabled={!podeEditar} aria-label={`Abrir descrição de ${profile.name}`} onClick={onDescription}
          data-vazia={!profile.notes?.trim() || undefined} className="descricao-na-lista w-full text-left text-[13px]" title={profile.notes || undefined}>
          <span className="line-clamp-2">{profile.notes?.trim() || "Adicionar descrição"}</span>
        </button>}
          </td>;
          case "processo": return <td key={c}><ProcessoNaLista id={profile.id} nome={profile.name} lote={itemDoLote}
            automacao={!!automatico} loja={podeEditar && !essencial ? abrirLoja : undefined} abrirLote={abrirLote}
            janela={podeUsar && !locked && !exemplo ? toggleRun : undefined} aquecer={podeEditar && !locked ? onWarmup : undefined} /></td>;
          case "fixar": return <td key={c}>
            <button type="button" className={`${tema.botaoIcone} pino-do-perfil`} aria-pressed={fixado}
              aria-label={`${fixado ? "Desafixar" : "Fixar"} ${profile.name}`} title={fixado ? "Desafixar perfil" : "Fixar perfil"}
              onClick={onFixar}>
              {fixado ? <PinOff size={16} /> : <Pin size={16} />}
            </button>
          </td>;
        }
      })}
      {conexao && createPortal(<SaudeDaConexao nome={profile.name} tipo={config ? config.scheme || "Proxy" : "Direta"}
          monitor={monitor} resultado={result} testando={testing} testar={() => void testProxy()}
          editar={podeEditar} fechar={() => setConexao(false)} />, document.body)}
      <td className="acoes-do-perfil">
        {archived ? podeEditar && <div className="flex items-center justify-end gap-1">
          <button type="button" className={tema.botaoIcone} onClick={() => void onRestore()} aria-label="Restaurar perfil" title="Restaurar perfil">
            <ArchiveRestore size={16} aria-hidden="true" /><span>Restaurar</span>
          </button>
          <button type="button" className={tema.botaoIcone + " acao-excluir"} aria-label={`Apagar ${profile.name} permanentemente`}
            title="Apagar permanentemente" onClick={() => void onPurge?.()}><Trash2 size={16} aria-hidden="true" /></button>
        </div> : (
          <div className="relative flex items-center justify-end gap-1">
            <MenuDeAcoes rotulo={`Opções de ${profile.name}`} itens={[
              { title: "Editar perfil", icon: Pencil, action: onEdit, disabled: !podeEditar },
              { title: "Descrição", icon: AlignLeft, action: onDescription, disabled: !podeEditar },
              { title: "Editar tags", icon: Tag, action: onTags, disabled: locked || !podeEditar },
              { title: "Testar conexão", separador: true, icon: ArrowLeftRight, action: () => testProxy(), disabled: testing },
              { title: "Aquecimento", icon: Flame, action: onWarmup, disabled: locked || running || !podeEditar },
              { title: "Nova tarefa", separador: true, icon: ClipboardPlus, action: onNewTask, disabled: locked || !podeCriarTarefa },
              ...(pessoal && podeEditar ? [{ title: "Compartilhar perfil", icon: Share2, action: () => compartilhar(true), disabled: false }] : []),
              { title: "Duplicar", icon: Copy, action: onDuplicate, disabled: locked || !podeEditar || essencial },
              { title: "Mover para grupo", icon: FolderInput, action: onMove, disabled: !podeMover },
              { title: "Redefinir sessão", separador: true, icon: RotateCcw, action: onReset, disabled: locked || running || !podeEditar },
              { title: "Mover para a lixeira", perigo: true, icon: Trash2, action: onArchive, disabled: locked || !podeEditar },
            ]} />
            {compartilhando && createPortal(<CompartilharPerfil id={profile.id} nome={profile.name} fechar={() => compartilhar(false)} />, document.body)}
            {nameDraft !== null && createPortal(<ModalDoPainel title="Renomear perfil" tamanho="compacto" onClose={() => { if (!renaming) setNameDraft(null); }}>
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
