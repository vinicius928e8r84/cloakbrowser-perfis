import { createPortal } from "react-dom";
import { useEffect, useRef, useState } from "react";
import { Archive, ArchiveRestore, ArrowLeftRight, ClipboardPlus, Copy, Flame, FolderInput, MapPin, MoreHorizontal, Pencil, Play, Power, RotateCcw, Tag } from "lucide-react";
import { EstadoNaLista } from "./EstadoNaLista";
import type { ItemDoLote } from "../lib/loteApi";
import { api, type Profile, type ProxyTestResult } from "../lib/api";
import { coresDaEtiqueta, situacaoDoPerfil, ultimoUso } from "../lib/temaClocap";


function proxyAddress(raw: string) {
  try {
    const url = new URL(raw.includes("://") ? raw : `http://${raw}`);
    return { host: url.hostname, scheme: url.protocol.slice(0, -1).toUpperCase() };
  } catch {
    return { host: "Proxy configurada", scheme: "" };
  }
}

export function estiloDaEtiqueta(valor: string | null | undefined) {
  if (valor && /^#[0-9a-f]{6}$/i.test(valor)) return { color: `color-mix(in srgb, ${valor} 66%, #102030)`, backgroundColor: `${valor}22` };
  const cores = coresDaEtiqueta(valor ?? "");
  return { color: cores.texto, backgroundColor: cores.fundo };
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
  onRename: (name: string) => Promise<void>;
  onView: () => void;
  onToggleRun: () => Promise<void>;
  onTags: () => void;
  onDuplicate: () => void;
  onNewTask: () => void;
  onReset: () => Promise<void>;
  onArchive: () => Promise<void>;
  onRestore: () => Promise<void>;
  onWarmup: () => Promise<void>;
  onMove: () => void;
}

export function LinhaDaHome({ profile, directIp, itemDoLote, checked, onCheck, onEdit, onDescription, onRename, onView, onToggleRun, onTags, onDuplicate, onNewTask, onReset, onArchive, onRestore, onWarmup, onMove }: Props) {
  const [nameDraft, setNameDraft] = useState<string | null>(null);
  const [renaming, setRenaming] = useState(false);
  const [runningAction, setRunningAction] = useState(false);
  const [proxyCheck, setProxyCheck] = useState<{ proxy: string | null; result: ProxyTestResult }>();
  const [testing, setTesting] = useState(false);
  const [menu, setMenu] = useState<{ top: number; right: number; maxHeight: number } | null>(null);
  const gatilho = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!menu) return;
    const botao = gatilho.current;
    const pai = botao?.closest("main");
    const fechar = () => setMenu(null);
    window.addEventListener("resize", fechar);
    return () => {
      window.removeEventListener("resize", fechar);
      if (pai) pai.style.paddingBottom = "";
      if (!document.querySelector("dialog[open]")) botao?.focus({ preventScroll: true });
    };
  }, [menu]);
  function abrirMenu() {
    const botao = gatilho.current;
    if (!botao) return;
    const pai = botao.closest("main");
    const falta = 334 - (window.innerHeight - botao.getBoundingClientRect().bottom);
    if (pai && falta > 0) {
      pai.style.paddingBottom = falta + "px";
      pai.scrollTop += Math.min(falta, Math.max(0, botao.getBoundingClientRect().top - pai.getBoundingClientRect().top - 8));
    }
    const box = botao.getBoundingClientRect();
    setMenu({ top: box.bottom + 5, right: Math.max(6, Math.min(window.innerWidth - box.right, window.innerWidth - 216)),
      maxHeight: Math.max(0, window.innerHeight - box.bottom - 12) });
  }
  const originIp = profile.creator_ip || directIp;
  const config = profile.proxy ? proxyAddress(profile.proxy) : null;
  const result = proxyCheck?.proxy === profile.proxy ? proxyCheck?.result : undefined;
  const location = [result?.country, result?.city, result?.region].filter(Boolean).join(" · ");
  const proxyStatus = testing ? "Testando…" : result ? result.ok ? (config ? "Proxy conectada" : "Conexão direta ativa") : "Falha na conexão" : "";
  const archived = Boolean(profile.archived_at);
  const locked = Boolean(profile.trava);
  const running = profile.status === "running";

  async function testProxy() {
    const proxy = profile.proxy;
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

  async function commitName() {
    const name = nameDraft?.trim();
    setNameDraft(null);
    if (!name || name === profile.name || archived || locked) return;
    setRenaming(true);
    try { await onRename(name); } finally { setRenaming(false); }
  }

  async function toggleRun() {
    setRunningAction(true);
    try { await onToggleRun(); } finally { setRunningAction(false); }
  }

  const situacao = situacaoDoPerfil(profile, itemDoLote);
  const ip = (config ? result?.ip || config.host : originIp) || "IP indisponível";

  return (
    <tr className="border-t border-[#eaecf0] align-middle hover:bg-[#fbfcfe]">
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
              aria-label={`${running ? "Parar" : "Abrir"} ${profile.name}`}
              title={running ? "Fechar perfil" : "Abrir perfil"}
              onClick={() => void toggleRun()}
              className="grid size-9 shrink-0 place-items-center rounded-full transition-colors disabled:opacity-50"
              style={running ? { background: "#ffebeb", color: "#d42b40" } : { background: "#e1f6ec", color: "#108450" }}
            >
              {running ? <Power size={16} aria-hidden="true" /> : <Play fill="currentColor" size={15} aria-hidden="true" />}
            </button>
          )}
          <div className="min-w-0">
            {nameDraft !== null ? (
              <input
                aria-label="Nome do perfil"
                className="w-full max-w-full rounded-[8px] border border-[#0672ea] px-2 py-0.5 text-sm font-semibold text-[#191d26] outline-none"
                autoFocus
                value={nameDraft}
                onFocus={(event) => event.currentTarget.select()}
                onChange={(event) => setNameDraft(event.target.value)}
                onBlur={() => setNameDraft(null)}
                onKeyDown={(event) => {
                  if (event.key === "Escape") setNameDraft(null);
                  if (event.key === "Enter" && !event.nativeEvent.isComposing) {
                    event.preventDefault();
                    void commitName();
                  }
                }}
              />
            ) : (
              <button type="button" disabled={archived || locked || renaming} onClick={() => setNameDraft(profile.name)}
                className="block max-w-full truncate text-left text-sm font-semibold text-[#191d26] enabled:hover:text-[#0672ea]">
                {profile.name}
              </button>
            )}
            <button type="button" aria-label={`Abrir descrição de ${profile.name}`} onClick={onDescription}
              className="block max-w-full truncate text-left text-[12px] text-[#717885] hover:text-[#0672ea]">
              {profile.notes?.trim() || "Adicionar descrição"}
              {locked ? " · Em uso em outro Mac" : ""}
            </button>
            <div className="mt-0.5 flex items-center gap-2">
              {running && <button type="button" className="text-[12px] text-[#0672ea] hover:underline" onClick={onView}>Ver sessão</button>}
              {itemDoLote && <EstadoNaLista item={itemDoLote} />}
            </div>
          </div>
        </div>
      </td>
      <td className="py-4 pr-4">
        <div className="flex items-start gap-2">
          <button type="button"
            className="mt-0.5 grid size-6 shrink-0 place-items-center rounded-[6px] text-[#717885] hover:bg-[#eff1f5]"
            aria-label={`Testar ${config ? "proxy" : "conexão direta"} de ${profile.name}`}
            aria-busy={testing} disabled={testing} onClick={() => void testProxy()}
            title={proxyStatus || (config ? "Testar proxy" : "Testar conexão direta")}>
            <ArrowLeftRight size={14} aria-hidden="true" className={testing ? "motion-safe:animate-spin" : undefined} />
          </button>
          <div className="min-w-0">
            <p className="truncate text-[13px] font-medium text-[#191d26]" title={ip}>{ip}</p>
            <p className="flex items-center gap-1 text-[12px] text-[#717885]">
              {config ? <MapPin size={12} aria-hidden="true" /> : null}
              {config ? location || config.scheme || "Proxy" : "Conexão direta"}
            </p>
          </div>
        </div>
        <span role="status" className="sr-only">{proxyStatus}</span>
      </td>
      <td className="py-4 pr-4">
        <button type="button" disabled={locked || archived} className="flex flex-wrap items-center gap-1.5 text-left disabled:opacity-60"
          onClick={onTags} aria-label={`Editar tags de ${profile.name}`}>
          {profile.tags.length ? profile.tags.slice(0, 2).map((tag) => <Etiqueta key={tag.tag} {...tag} />) : (
            <span className="inline-flex items-center gap-1 text-[12px] text-[#818895]"><Tag size={13} aria-hidden="true" /> Adicionar tags</span>
          )}
        </button>
      </td>
      <td className="py-4 pr-4">
        <span className="flex items-center gap-1.5 text-[13px] font-medium" style={{ color: situacao.corDoTexto }}>
          <span className="size-[7px] rounded-full" style={{ backgroundColor: situacao.corDoPonto }} aria-hidden="true" />
          {situacao.rotulo}
        </span>
      </td>
      <td className="py-4 pr-4 text-[13px] text-[#717885]">{ultimoUso(profile.updated_at)}</td>
      <td className="w-14 py-4 pr-4">
        {archived ? <button className="grid size-8 place-items-center rounded-[8px] text-[#414856] hover:bg-[#eff1f5]" onClick={() => void onRestore()} aria-label="Restaurar perfil"><ArchiveRestore size={18} aria-hidden="true" /></button> : (
          <div className="relative">
            <button type="button" className="grid size-8 place-items-center rounded-[8px] text-[#414856] hover:bg-[#eff1f5]" aria-expanded={Boolean(menu)} aria-label={`Opções de ${profile.name}`} ref={gatilho} onClick={abrirMenu} onKeyDown={(event) => { if (event.key === "Escape") setMenu(null); }}><MoreHorizontal size={18} aria-hidden="true" /></button>
            {menu && createPortal(
              <div className="fixed inset-0 z-30" onClick={() => setMenu(null)} onKeyDown={(event) => { if (event.key === "Escape") setMenu(null); }}>
              <div style={menu} className="fixed grid max-h-[90vh] w-52 gap-0.5 overflow-auto rounded-[12px] border border-[#e4e7ed] bg-white p-1 text-left text-[13px] shadow-[0_12px_32px_rgba(16,24,40,0.14)]" onClick={(event) => event.stopPropagation()}>
                {[
                  { title: "Editar perfil", icon: Pencil, action: onEdit, disabled: false },
                  { title: "Editar tags", icon: Tag, action: onTags, disabled: locked },
                  { title: "Aquecimento", icon: Flame, action: onWarmup, disabled: locked || running },
                  { title: "Nova tarefa", icon: ClipboardPlus, action: onNewTask, disabled: locked },
                  { title: "Duplicar", icon: Copy, action: onDuplicate, disabled: locked },
                  { title: "Resetar", icon: RotateCcw, action: onReset, disabled: locked || running },
                  { title: "Mover para grupo", icon: FolderInput, action: onMove, disabled: false },
                  { title: "Arquivar", icon: Archive, action: onArchive, disabled: locked },
                ].map(({ title, icon: Icon, action, disabled }) => <button type="button" key={title} autoFocus={title === "Editar perfil"} disabled={disabled || !action} className="flex items-center gap-2 rounded-[8px] px-2.5 py-2 text-left text-[#303643] hover:bg-[#f6f7fa] disabled:opacity-40" onClick={() => { setMenu(null); void action?.(); }}><Icon size={14} className="shrink-0" aria-hidden="true" />{title}</button>)}
              </div>
              </div>,
              document.body,
            )}
          </div>
        )}
      </td>
    </tr>
  );
}
