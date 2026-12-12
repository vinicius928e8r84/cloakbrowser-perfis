import { createPortal } from "react-dom";
import { useState } from "react";
import { Archive, ArchiveRestore, ArrowLeftRight, ClipboardPlus, Copy, Flame, FolderInput, MapPin, MoreHorizontal, Pencil, Play, RotateCcw, Square, Tag } from "lucide-react";
import { EstadoNaLista } from "./EstadoNaLista";
import type { ItemDoLote } from "../lib/loteApi";
import { api, type Profile, type ProxyTestResult } from "../lib/api";

const relative = new Intl.RelativeTimeFormat("pt-BR", { numeric: "auto" });

function idade(date: string) {
  const seconds = (new Date(date).getTime() - Date.now()) / 1000;
  if (!Number.isFinite(seconds)) return "Data indisponível";
  for (const [unit, scale] of [["year", 31536000], ["month", 2592000], ["day", 86400], ["hour", 3600], ["minute", 60]] as const) {
    if (Math.abs(seconds) >= scale) return relative.format(Math.trunc(seconds / scale), unit);
  }
  return "agora";
}

function proxyAddress(raw: string) {
  try {
    const url = new URL(raw.includes("://") ? raw : `http://${raw}`);
    return { host: url.hostname, scheme: url.protocol.slice(0, -1).toUpperCase() };
  } catch {
    return { host: "Proxy configurada", scheme: "" };
  }
}

export function estiloDaEtiqueta(color: string | null) {
  const accent = color && /^#[0-9a-f]{6}$/i.test(color) ? color : "#8da5c4";
  return { color: "#fff", backgroundColor: `${accent}70`, borderColor: "#ffffff24" };
}

export function Etiqueta({ tag, color, insideChip = false }: { tag: string; color: string | null; insideChip?: boolean }) {
  return <span className={`inline-flex text-xs ${insideChip ? "" : "rounded-full border px-2.5 py-1"}`}
    style={insideChip ? undefined : estiloDaEtiqueta(color)}>{tag}</span>;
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
  onReset: () => Promise<void>;
  onArchive: () => Promise<void>;
  onRestore: () => Promise<void>;
  onWarmup: () => Promise<void>;
  onMove: () => void;
}

export function LinhaDaHome({ profile, directIp, itemDoLote, checked, onCheck, onEdit, onDescription, onRename, onView, onToggleRun, onTags, onDuplicate, onReset, onArchive, onRestore, onWarmup, onMove }: Props) {
  const [nameDraft, setNameDraft] = useState<string | null>(null);
  const [renaming, setRenaming] = useState(false);
  const [runningAction, setRunningAction] = useState(false);
  const [proxyCheck, setProxyCheck] = useState<{ proxy: string | null; result: ProxyTestResult }>();
  const [testing, setTesting] = useState(false);
  const [menu, setMenu] = useState<{ top: number; right: number } | null>(null);
  const originIp = profile.creator_ip || directIp;
  const config = profile.proxy ? proxyAddress(profile.proxy) : null;
  const result = proxyCheck?.proxy === profile.proxy ? proxyCheck?.result : undefined;
  const location = [result?.country, result?.city, result?.region].filter(Boolean).join(" · ");
  const proxyStatus = testing ? "Testando…" : result ? result.ok ? (config ? "Proxy conectada" : "Conexão direta ativa") : "Falha na conexão" : "";
  const proxyColor = testing || !result ? "text-teal-300" : result.ok ? "text-green-400" : "text-red-400";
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

  return (
    <tr className="border-t border-slate-800/90 align-middle hover:bg-slate-800/30">
      <td className="px-4 py-4"><input type="checkbox" aria-label={`Selecionar ${profile.name}`} checked={checked} onChange={onCheck} /></td>
      <td className="py-4 pr-4">
        <div className="flex items-center gap-3">
          {!archived && <button type="button" className="btn-secondary text-teal-300" disabled={locked || runningAction} aria-label={`${running ? "Parar" : "Abrir"} ${profile.name}`} onClick={() => void toggleRun()}>{running ? <Square size={16} /> : <Play size={16} />}</button>}
          <div>
            {nameDraft !== null ? (
              <input
                aria-label="Nome do perfil"
                className="input max-w-full py-0.5 text-sm font-semibold"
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
                className="text-left font-semibold text-slate-100 enabled:hover:text-teal-300">{profile.name}</button>
            )}
            <div className="text-xs text-slate-400">{idade(profile.created_at)}{locked ? " · Em uso em outro Mac" : ""}</div>
            {running && <button type="button" className="text-xs text-teal-300 hover:underline" onClick={onView}>Ver sessão</button>}
            {itemDoLote && <EstadoNaLista item={itemDoLote} />}
          </div>
        </div>
      </td>
      <td className="px-4 py-4">
        <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
          <span className={`shrink-0 rounded px-1.5 py-0.5 text-[11px] font-semibold tracking-wide ${config ? "bg-teal-950 text-teal-200" : "bg-rose-950 text-rose-200"}`}>
            {config ? config.scheme || "PROXY" : "DIRECT"}
          </span>
          <span className="break-all font-mono text-sm text-slate-100"
            title={config ? undefined : profile.creator_ip ? "IP na criação do perfil" : "IP deste computador"}>
            {config ? result?.ip || config.host : originIp || "IP indisponível"}
          </span>
        </div>
        {config && <div className="mt-1 flex items-center gap-1.5 text-xs text-slate-400">
          <MapPin size={13} className="shrink-0" aria-hidden="true" />
          {location || "Localização não verificada"}
        </div>}
      </td>
      <td className="px-4 py-4">
        <button type="button" className={`grid size-8 place-items-center rounded-full hover:bg-slate-700/60 ${proxyColor}`}
            aria-label={`Testar ${config ? "proxy" : "conexão direta"} de ${profile.name}`} aria-busy={testing} title={proxyStatus || (config ? "Testar proxy" : "Testar conexão direta")}
            disabled={testing} onClick={() => void testProxy()}>
            <span className={`grid size-6 place-items-center rounded-full border-2 border-current ${testing ? "motion-safe:animate-spin" : ""}`}>
              <ArrowLeftRight size={13} aria-hidden="true" />
            </span>
        </button>
        <span role="status" className="sr-only">{proxyStatus}</span>
      </td>
      <td className="px-4 py-4">
        <button type="button" disabled={locked || archived} className="flex flex-wrap items-center gap-1.5 text-left text-xs text-slate-400 hover:text-teal-200" onClick={onTags} aria-label={`Editar tags de ${profile.name}`}>
          {profile.tags.length ? profile.tags.slice(0, 2).map((tag) => <Etiqueta key={tag.tag} {...tag} />) : <><Tag size={14} /> Adicionar tags</>}
        </button>
      </td>
      <td className="px-4 py-4">
        <button type="button" aria-label={`Abrir descrição de ${profile.name}`} onClick={onDescription}
          className="w-full rounded-md border border-transparent bg-slate-800/60 px-2.5 py-1.5 text-left text-sm text-slate-300 hover:border-slate-600 hover:bg-slate-800">
          <span className="line-clamp-2 whitespace-pre-wrap break-words">{profile.notes?.trim() || "Adicionar descrição"}</span>
        </button>
      </td>
      <td className="w-14 py-4 pr-4">
        {archived ? <button className="btn-secondary" onClick={() => void onRestore()} aria-label="Restaurar perfil"><ArchiveRestore size={16} /></button> : (
          <div className="relative">
            <button type="button" className="btn-secondary" aria-expanded={Boolean(menu)} aria-label={`Opções de ${profile.name}`} onClick={(event) => {
              const box = event.currentTarget.getBoundingClientRect();
              setMenu(menu ? null : { top: Math.max(4, Math.min(box.bottom + 4, window.innerHeight - 274)), right: window.innerWidth - box.right });
            }} onKeyDown={(event) => { if (event.key === "Escape") setMenu(null); }}><MoreHorizontal size={16} /></button>
            {menu && createPortal(
              <div className="fixed inset-0 z-30" onClick={() => setMenu(null)} onKeyDown={(event) => { if (event.key === "Escape") setMenu(null); }}>
              <div style={menu} className="fixed grid max-h-[90vh] w-44 gap-1 overflow-auto rounded-lg border border-slate-600 bg-[#202b3b] p-1 text-left text-sm shadow-xl" onClick={(event) => event.stopPropagation()}>
                {[
                  { title: "Editar perfil", icon: Pencil, action: onEdit, disabled: false },
                  { title: "Aquecimento", icon: Flame, action: onWarmup, disabled: locked || running },
                  { title: "Nova tarefa", icon: ClipboardPlus, action: null },
                  { title: "Duplicar", icon: Copy, action: onDuplicate, disabled: locked },
                  { title: "Resetar", icon: RotateCcw, action: onReset, disabled: locked || running },
                  { title: "Mover para grupo", icon: FolderInput, action: onMove, disabled: false },
                  { title: "Arquivar", icon: Archive, action: onArchive, disabled: locked },
                ].map(({ title, icon: Icon, action, disabled }) => <button type="button" key={title} disabled={disabled || !action} className="flex items-center gap-2 rounded px-2 py-1.5 text-left hover:bg-slate-700 disabled:opacity-40" onClick={() => { setMenu(null); void action?.(); }}><Icon size={14} className="shrink-0" aria-hidden="true" />{title}</button>)}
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
