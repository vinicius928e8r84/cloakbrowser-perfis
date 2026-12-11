import { Bell, Check, Timer, Flame, Minus, Play, Plus, Search, Tag, Trash2, X } from "lucide-react";
import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { api, type Profile, type ProfileCreateData } from "../lib/api";
import { estiloDaEtiqueta, Etiqueta, LinhaDaHome } from "./LinhaDaHome";
import type { ItemDoLote } from "../lib/loteApi";
import { UrlsDoAquecimento } from "./UrlsDoAquecimento";
import { DescricaoDoPerfil } from "./DescricaoDoPerfil";
import { ModalDoPainel } from "./ModalDoPainel";
import { SeletorDeGrupos } from "./SeletorDeGrupos";
import { GestaoDeUsuarios } from "./GestaoDeUsuarios";
import { MenuDaHome, type SecaoDaHome } from "./MenuDaHome";
import { MembrosDoGrupo } from "./MembrosDoGrupo";
import { general, groupsChanged, readGroups, saveGroups, type LocalGroups } from "../lib/localGroups";

type Label = Profile["tags"][number];

const tagColors = [
  ["Azul", "#38a9e2"],
  ["Roxo", "#9b79f0"],
  ["Laranja", "#d96a30"],
  ["Verde", "#79b875"],
  ["Amarelo", "#efbd28"],
  ["Turquesa", "#36b9a7"],
  ["Lima", "#c0dd54"],
  ["Rosa", "#ce388c"],
  ["Cinza", "#94a3b8"],
] as const;
const durationNumber = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 2 });

function formatDuration(seconds: number) {
  if (seconds >= 3600) return `${durationNumber.format(seconds / 3600)} h`;
  if (seconds >= 60) return `${durationNumber.format(seconds / 60)} min`;
  return `${seconds} s`;
}

interface Props {
  profiles: Profile[];
  lote: { itens: Record<string, ItemDoLote>; ativo: boolean; iniciar: (ids: string[]) => Promise<void> };
  notification: string | null;
  tools: ReactNode;
  onNew: (afterCreate: (id: string) => void) => void;
  onSettings: () => void;
  onEdit: (id: string) => void;
  onView: (id: string) => void;
  onToggleRun: (profile: Profile) => Promise<void>;
  onWarmup: (id: string) => Promise<void>;
  onArchive: (id: string) => Promise<void>;
  onRestore: (id: string) => Promise<void>;
  onDuplicate: (id: string, includeBrowserState: boolean) => Promise<Profile | undefined>;
  onReset: (id: string) => Promise<void>;
  update: (id: string, data: Partial<ProfileCreateData>) => Promise<Profile | undefined>;
}

export function HomePerfis(props: Props) {
  const [section, setSection] = useState<SecaoDaHome>("Overview");
  const [local, setLocal] = useState(readGroups);
  useEffect(() => {
    const refresh = () => setLocal(readGroups());
    window.addEventListener(groupsChanged, refresh);
    return () => window.removeEventListener(groupsChanged, refresh);
  }, []);
  const [group, setGroup] = useState(general);
  const [subdivision, setSubdivision] = useState<string | null>(null);
  const [directIp, setDirectIp] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [tagFilter, setTagFilter] = useState<string | null>(null);
  const [showTags, setShowTags] = useState(true);
  const [trash, setTrash] = useState(false);
  const [notifications, setNotifications] = useState(false);
  const [batch, setBatch] = useState(false);
  const [startingBatch, setStartingBatch] = useState(false);
  const [batchError, setBatchError] = useState("");
  const [urlTotal, setUrlTotal] = useState(7);
  const [depth, setDepth] = useState(1);
  const [secondsPerUrl, setSecondsPerUrl] = useState(3);
  const [defaultUrls, setDefaultUrls] = useState(true);
  const [availableUrls, setAvailableUrls] = useState<number | null>(null);
  const maxUrls = defaultUrls && availableUrls !== null ? Math.min(999, availableUrls) : 999;
  const shownUrlTotal = Math.min(urlTotal, maxUrls);
  const estimatedSeconds = shownUrlTotal * depth * secondsPerUrl;
  const [checked, setChecked] = useState<string[]>([]);
  const [tagEditor, setTagEditor] = useState<{ profileId?: string } | null>(null);
  const [duplicateId, setDuplicateId] = useState<string | null>(null);
  const [copyBrowserState, setCopyBrowserState] = useState(false);
  const [duplicating, setDuplicating] = useState(false);
  const [descriptionId, setDescriptionId] = useState<string | null>(null);
  const [moving, setMoving] = useState<string | null>(null);
  const [membersGroup, setMembersGroup] = useState<string | null>(null);
  const [groupEditor, setGroupEditor] = useState<"group" | "subdivision" | null>(null);
  const [name, setName] = useState("");
  const [color, setColor] = useState("#36b9a7");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const active = props.profiles.filter((profile) => !profile.archived_at && (local.membership[profile.id] ?? general) === group);
  const archived = props.profiles.filter((profile) => profile.archived_at && (local.membership[profile.id] ?? general) === group);
  const tags = Array.from(new Map([...(local.tags[group] ?? []), ...active.flatMap((profile) => profile.tags)].map((tag) => [tag.tag, tag])).values());
  const search = query.trim().toLocaleLowerCase("pt-BR");
  const visible = (trash ? archived : active).filter((profile) =>
    (!subdivision || local.subdivisionMembership[profile.id] === subdivision) &&
    (!tagFilter || trash || profile.tags.some(({ tag }) => tag === tagFilter)) &&
    [profile.name, profile.notes, ...profile.tags.map(({ tag }) => tag)].some((value) => value?.toLocaleLowerCase("pt-BR").includes(search)),
  );
  const duplicateProfile = props.profiles.find(({ id }) => id === duplicateId);
  const descriptionProfile = props.profiles.find(({ id }) => id === descriptionId);
  const tagProfile = props.profiles.find(({ id }) => id === tagEditor?.profileId);
  const needsDirectIp = visible.some((profile) => !profile.proxy && !profile.creator_ip);
  useEffect(() => {
    if (!needsDirectIp) return;
    let active = true;
    api.directIp().then(({ ip }) => { if (active) setDirectIp(ip); }).catch(() => {});
    return () => { active = false; };
  }, [needsDirectIp]);

  const visibleIds = visible.map(({ id }) => id);
  const selectedProfiles = visible.filter(({ id }) => checked.includes(id));
  const allChecked = visible.length > 0 && visible.every(({ id }) => checked.includes(id));

  async function startBatch() {
    if (!selectedProfiles.length || startingBatch) return;
    setStartingBatch(true);
    setBatchError("");
    try {
      await props.lote.iniciar(selectedProfiles.map(({ id }) => id));
      setChecked([]);
      setBatch(false);
    } catch (error) {
      setBatchError(error instanceof Error ? error.message : "Não consegui iniciar o aquecimento.");
    } finally {
      setStartingBatch(false);
    }
  }

  function changeLocal(change: (previous: LocalGroups) => LocalGroups) {
    const next = change(readGroups());
    try { saveGroups(next); }
    catch { setMessage("Não consegui salvar os grupos neste navegador."); }
  }

  function move(id: string, target: string, section: string | null = null) {
    changeLocal((previous) => ({
      ...previous,
      membership: { ...previous.membership, [id]: target },
      subdivisionMembership: { ...previous.subdivisionMembership, [id]: section },
    }));
    setMoving(null);
  }

  function selectGroup(target: string, section: string | null = null) {
    setGroup(target);
    setSubdivision(section);
    setTagFilter(null);
    setChecked([]);
    setBatch(false);
    setMessage("");
  }

  function openEditor(profileId?: string) {
    setName("");
    setMessage("");
    setTagEditor({ profileId });
  }

  async function toggleTag(label: Label) {
    if (!tagProfile) return true;
    const current = tagProfile.tags;
    const next = current.some(({ tag }) => tag === label.tag) ? current.filter(({ tag }) => tag !== label.tag) : [...current, label];
    return Boolean(await props.update(tagProfile.id, { tags: next }));
  }

  async function createTag(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const tag = name.trim();
    if (!tag || busy) return;
    if (tags.some((item) => item.tag.toLocaleLowerCase("pt-BR") === tag.toLocaleLowerCase("pt-BR"))) {
      setMessage("Já existe uma tag com esse nome neste grupo.");
      return;
    }
    setBusy(true);
    try {
      const label = { tag, color };
      if (!(await toggleTag(label))) {
        setMessage("O perfil não aceitou a nova tag.");
        return;
      }
      changeLocal((previous) => ({ ...previous, tags: { ...previous.tags, [group]: [...(previous.tags[group] ?? []), label] } }));
      setTagEditor(null);
      setMessage("");
    } finally { setBusy(false); }
  }

  async function deleteTag(tag: string) {
    const tagged = active.filter((profile) => profile.tags.some((label) => label.tag === tag));
    if (tagged.some((profile) => profile.trava)) {
      setMessage("Feche os perfis em uso antes de remover esta tag.");
      return;
    }
    if (!window.confirm(`Apagar a tag “${tag}” dos perfis ativos deste grupo?`)) return;
    setBusy(true);
    try {
      for (const profile of tagged) {
        if (!(await props.update(profile.id, { tags: profile.tags.filter((item) => item.tag !== tag) }))) {
          setMessage("A remoção ficou incompleta. Você pode tentar novamente.");
          return;
        }
      }
      changeLocal((previous) => ({ ...previous, tags: { ...previous.tags, [group]: (previous.tags[group] ?? []).filter((item) => item.tag !== tag) } }));
      if (tagFilter === tag) setTagFilter(null);
      setMessage("");
    } finally { setBusy(false); }
  }

  function createGroup(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const target = name.trim();
    if (!target) return;
    if (groupEditor === "subdivision") {
      const existing = local.subdivisions[group] ?? [];
      if (existing.some((value) => value.toLowerCase() === target.toLowerCase())) {
        setMessage("Já existe uma subdivisão com esse nome neste grupo.");
        return;
      }
      changeLocal((previous) => ({
        ...previous,
        subdivisions: { ...previous.subdivisions, [group]: [...(previous.subdivisions[group] ?? []), target] },
      }));
      selectGroup(group, target);
      setGroupEditor(null);
      return;
    }
    if (local.groups.some((value) => value.toLowerCase() === target.toLowerCase())) {
      setMessage("Já existe um grupo com esse nome.");
      return;
    }
    changeLocal((previous) => ({ ...previous, groups: [...previous.groups, target] }));
    selectGroup(target);
    setGroupEditor(null);
  }

  return (
    <div className="flex min-h-0 flex-1">
    <MenuDaHome section={section} onSelect={setSection} onSettings={props.onSettings} />
    <main className="flex min-h-0 min-w-0 flex-1 flex-col overflow-y-auto bg-[radial-gradient(ellipse_at_top_left,#173049_0%,#101827_44%,#0e1521_100%)] text-slate-100">
      {section !== "Overview" && (
        <section aria-labelledby="home-section-title" className="max-w-3xl space-y-4 p-5 sm:p-8">
          <h1 id="home-section-title" className="text-xl font-semibold">{section}</h1>
          {section === "Pessoas" ? <GestaoDeUsuarios /> : <p className="text-sm text-slate-400">Esta seção ainda não tem conteúdo.</p>}
        </section>
      )}
      {section === "Overview" && <>
      <header className="flex flex-wrap items-center gap-3 border-b border-slate-700/60 bg-[#101827]/90 px-5 py-3 sm:px-8">
        <SeletorDeGrupos
          groups={local.groups}
          subdivisions={local.subdivisions}
          membership={local.membership}
          subdivisionMembership={local.subdivisionMembership}
          profiles={props.profiles}
          group={group}
          subdivision={subdivision}
          onSelect={selectGroup}
          onSettings={setMembersGroup}
          onCreate={(mode) => { setName(""); setMessage(""); setGroupEditor(mode); }}
        />
        <button className="btn-secondary" type="button" aria-label="Notificações" title="Notificações" aria-expanded={notifications} onClick={() => setNotifications(!notifications)}><Bell size={17} /></button>
        <button type="button" className="btn-secondary flex items-center gap-1.5 aria-pressed:ring-2 aria-pressed:ring-inset aria-pressed:ring-indigo-500" aria-label="Lixeira" title="Lixeira" aria-pressed={trash} onClick={() => { setTrash(!trash); setChecked([]); }}>
          <Trash2 size={17} className={trash ? "text-indigo-400" : undefined} /> {archived.length > 0 && <span className="text-xs">{archived.length}</span>}
        </button>
        <div className="ml-auto flex flex-wrap items-center gap-3">{props.tools}</div>
      </header>
      {notifications && <section aria-label="Notificações" className="border-b border-slate-700 bg-slate-900 px-5 py-3 text-sm text-slate-200 sm:px-8">{props.notification || "Nenhuma notificação disponível."}</section>}
      <div className="mx-auto w-full max-w-[1600px] space-y-5 px-5 py-6 sm:px-8">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">{trash ? "Lixeira" : "Perfis"}</h1>
          <p className="mt-1 text-sm text-slate-400">{group}{subdivision ? ` / ${subdivision}` : ""} · {visible.length} {visible.length === 1 ? "perfil" : "perfis"}{checked.filter((id) => visibleIds.includes(id)).length ? ` · ${checked.filter((id) => visibleIds.includes(id)).length} selecionados` : ""}</p>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <button className="flex h-10 items-center gap-2 rounded-lg bg-teal-300 px-4 text-sm font-bold text-slate-950 hover:bg-teal-200" type="button" onClick={() => props.onNew((id) => move(id, group, subdivision))}><Plus size={18} /> Novo perfil</button>
          <label className="flex h-10 min-w-48 flex-1 items-center gap-2 rounded-lg border border-slate-700 bg-slate-950/40 px-3 text-slate-400">
            <Search size={17} />
            <input type="search" aria-label="Pesquisar perfis" placeholder="Pesquisar perfis" className="h-full w-full bg-transparent text-sm text-slate-100 outline-none" value={query} onChange={(event) => setQuery(event.target.value)} />
          </label>
          {!trash && props.lote && (
            <button type="button" className="btn-secondary flex h-10 items-center gap-2 rounded-lg"
              aria-haspopup="dialog" disabled={!selectedProfiles.length} onClick={() => { setBatchError(""); setBatch(true); }}>
              <Flame size={16} /> Aquecer
            </button>
          )}
          <button type="button" className="btn-secondary flex h-10 items-center gap-2 rounded-lg" aria-pressed={showTags && !trash} disabled={trash} onClick={() => { if (showTags) setTagFilter(null); setShowTags(!showTags); }}><Tag size={16} /> Tags</button>
        </div>
        {showTags && !trash && (
          <div className="flex flex-wrap items-center gap-1.5" aria-label="Tags do grupo">
            <button type="button" className="flex items-center gap-1.5 rounded-full border border-teal-500/60 px-3 py-1.5 text-xs font-semibold text-teal-200 hover:bg-teal-950" onClick={() => openEditor()}><Plus size={14} /> Adicionar tag</button>
            {tags.map((label) => (
              <div key={label.tag} style={estiloDaEtiqueta(label.color)} className={`group inline-flex items-center rounded-full border pr-1 ${tagFilter === label.tag ? "ring-2 ring-teal-300" : ""}`}>
                <button type="button" aria-pressed={tagFilter === label.tag} className="flex items-center rounded-full py-1 pl-2 pr-0.5" onClick={() => setTagFilter(tagFilter === label.tag ? null : label.tag)}><Etiqueta {...label} insideChip /></button>
                <button type="button" disabled={busy} className="grid size-4 place-items-center rounded-full opacity-0 group-hover:opacity-100 focus-visible:opacity-100 hover:brightness-125" aria-label={`Apagar tag ${label.tag}`} onClick={() => void deleteTag(label.tag)}><X size={12} /></button>
              </div>
            ))}
          </div>
        )}
        {message && !tagEditor && !groupEditor && <p role="status" className="text-sm text-amber-200">{message}</p>}
        <div className="overflow-x-auto rounded-xl border border-slate-700/70 bg-[#111a28]/95">
          <table className="w-full min-w-[850px] table-fixed text-left">
            <thead className="bg-[#1c293a] text-xs font-semibold text-slate-300">
              <tr><th className="w-12 px-4 py-3"><input type="checkbox" aria-label="Selecionar todos os perfis visíveis" checked={allChecked} disabled={!visible.length} onChange={() => setChecked(allChecked ? checked.filter((id) => !visibleIds.includes(id)) : [...new Set([...checked, ...visibleIds])])} /></th><th className="w-[27%]">Perfil</th><th className="w-[18%] px-4">Proxy</th><th className="w-24 px-4">Ações</th><th className="w-[20%] px-4">Tags</th><th className="px-4">Descrição</th><th className="w-14"><span className="sr-only">Opções</span></th></tr>
            </thead>
            <tbody>
              {visible.map((profile) => <LinhaDaHome key={profile.id} profile={profile} directIp={directIp} itemDoLote={props.lote?.itens[profile.id]}
                checked={checked.includes(profile.id)} onCheck={() => setChecked(checked.includes(profile.id) ? checked.filter((id) => id !== profile.id) : [...checked, profile.id])}
                onEdit={() => props.onEdit(profile.id)} onDescription={() => setDescriptionId(profile.id)} onRename={async (name) => { await props.update(profile.id, { name }); }} onView={() => props.onView(profile.id)} onToggleRun={() => props.onToggleRun(profile)} onTags={() => openEditor(profile.id)}
                onWarmup={() => props.onWarmup(profile.id)} onRestore={() => props.onRestore(profile.id)}
                onMove={() => setMoving(profile.id)}
                onDuplicate={() => { setCopyBrowserState(false); setDuplicateId(profile.id); }}
                onReset={async () => {
                  if (window.confirm(`Resetar “${profile.name}”? Cookies, histórico e dados dos sites serão apagados. Favoritos e configurações serão mantidos.`)) {
                    await props.onReset(profile.id);
                  }
                }}
                onArchive={async () => { if (window.confirm(`Mover “${profile.name}” para a lixeira? Você poderá restaurar o perfil.`)) await props.onArchive(profile.id); }}
              />)}
              {!visible.length && <tr><td colSpan={7} className="px-6 py-14 text-center text-sm text-slate-400">{trash ? "Nenhum perfil na lixeira." : search || tagFilter ? "Nenhum perfil corresponde aos filtros." : "Nenhum perfil neste grupo."}</td></tr>}
            </tbody>
          </table>
        </div>
      </div>
      {!trash && batch && selectedProfiles.length > 0 && (
        <ModalDoPainel title="Aquecimento de sessão" onClose={() => { if (!startingBatch) setBatch(false); }} wide>
          <div className="space-y-4 bg-[#101827] p-5">
            <label className="flex items-center gap-2 text-sm text-slate-200">
              <input type="checkbox" defaultChecked />
              Configurar e-mail
            </label>
            <div className="flex flex-wrap items-end gap-4">
              {([
                ["Total de URLs", shownUrlTotal, setUrlTotal, maxUrls],
                ["Profundidade", depth, setDepth, 999],
                ["Tempo por URL (s)", secondsPerUrl, setSecondsPerUrl, 999],
              ] as const).map(([label, value, setValue, max]) => (
                <div key={label} className="grid gap-1 text-sm font-medium text-slate-200">
                  <span>{label}</span>
                  <div className="flex h-9 items-stretch overflow-hidden rounded-lg border border-slate-700 bg-slate-950/50">
                    <button type="button" aria-label={`Diminuir ${label}`} disabled={value <= 1}
                      onClick={() => setValue(value - 1)} className="grid w-8 place-items-center hover:bg-slate-800 disabled:opacity-35"><Minus size={15} /></button>
                    <input type="number" aria-label={label} min={max ? 1 : 0} max={max} step={1} value={value} disabled={!max}
                      className="w-12 appearance-none border-x border-slate-700 bg-transparent text-center tabular-nums focus-visible:outline focus-visible:outline-teal-300 [&::-webkit-inner-spin-button]:appearance-none [&::-webkit-outer-spin-button]:appearance-none"
                      onChange={(event) => setValue(Math.min(max, Math.max(1, Math.trunc(event.target.valueAsNumber || 1))))} />
                    <button type="button" aria-label={`Aumentar ${label}`} disabled={value >= max}
                      onClick={() => setValue(value + 1)} className="grid w-8 place-items-center hover:bg-slate-800 disabled:opacity-35"><Plus size={15} /></button>
                  </div>
                </div>
              ))}
              <label className="flex h-9 items-center gap-2 text-sm text-slate-200">
                <input type="checkbox" checked={defaultUrls} onChange={(event) => setDefaultUrls(event.target.checked)} />
                URLs padrão
              </label>
              <output aria-label="Tempo estimado" aria-live="polite" className="flex h-9 items-center gap-2 rounded-lg border border-teal-800/70 bg-teal-950/35 px-3 text-sm font-semibold tabular-nums text-teal-200">
                <Timer size={17} aria-hidden="true" /> {formatDuration(estimatedSeconds)}
              </output>
            </div>
            {defaultUrls && <UrlsDoAquecimento total={shownUrlTotal} onAvailable={setAvailableUrls} />}
            <p className="text-xs text-slate-400">O sistema sorteia os destinos no início. O lote usa as configurações de aquecimento atuais.</p>
            {batchError && <p role="alert" className="text-sm text-red-300">{batchError}</p>}
            <div className="flex justify-end gap-2 border-t border-slate-700 pt-4">
              <button type="button" className="btn-secondary" disabled={startingBatch} onClick={() => setBatch(false)}>Cancelar</button>
              <button type="button" className="btn-primary flex items-center gap-2" disabled={startingBatch} onClick={() => void startBatch()}>
                <Play size={15} /> {startingBatch ? "Iniciando…" : "Começar"}
              </button>
            </div>
          </div>
        </ModalDoPainel>
      )}
      {duplicateProfile && <ModalDoPainel title={`Duplicar perfil · ${duplicateProfile.name}`} onClose={() => { if (!duplicating) setDuplicateId(null); }}>
        <form className="space-y-4 p-5" onSubmit={async (event) => {
          event.preventDefault();
          if (duplicating || duplicateProfile.trava) return;
          setDuplicating(true);
          try {
            const copy = await props.onDuplicate(duplicateProfile.id, copyBrowserState && duplicateProfile.status === "stopped");
            if (copy) {
              move(copy.id, local.membership[duplicateProfile.id] ?? general, local.subdivisionMembership[duplicateProfile.id]);
              setDuplicateId(null);
            }
          } finally { setDuplicating(false); }
        }}>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={copyBrowserState && duplicateProfile.status === "stopped"} disabled={duplicating || duplicateProfile.status !== "stopped"}
              onChange={(event) => setCopyBrowserState(event.target.checked)} />
            Incluir cookies, histórico e sessões do navegador
          </label>
          {duplicateProfile.status === "running" && <p className="text-xs text-slate-400">Feche o navegador para incluir os dados da sessão.</p>}
          <div className="flex justify-end gap-2">
            <button className="btn-secondary" type="button" disabled={duplicating} onClick={() => setDuplicateId(null)}>Cancelar</button>
            <button className="btn-primary" type="submit" disabled={duplicating || Boolean(duplicateProfile.trava)}>Duplicar</button>
          </div>
        </form>
      </ModalDoPainel>}
      {descriptionProfile && <DescricaoDoPerfil
        key={descriptionProfile.id}
        profile={descriptionProfile}
        onClose={() => setDescriptionId(null)}
        onSave={async (notes) => Boolean(await props.update(descriptionProfile.id, { notes }))}
      />}
      {tagEditor && <ModalDoPainel title={tagProfile ? `Tags de ${tagProfile.name}` : "Adicionar tag"} wide onClose={() => { if (!busy) { setTagEditor(null); setMessage(""); } }}>
        <form className="space-y-5 p-5" onSubmit={createTag}>
          <div className="flex flex-wrap items-end gap-4 rounded-xl border border-slate-700 bg-slate-900/65 p-4">
            <label className="grid min-w-44 flex-1 gap-1.5 text-sm text-slate-200">
              Nome da tag
              <span className="flex items-center gap-2">
                <span aria-hidden="true" className="size-3 shrink-0 rounded-sm" style={{ backgroundColor: color }} />
                <input className="input" value={name} maxLength={60} required onChange={(event) => setName(event.target.value)} />
              </span>
            </label>
            <fieldset>
              <legend className="mb-1.5 text-sm text-slate-200">Cor</legend>
              <div className="flex flex-wrap gap-2.5">
                {tagColors.map(([label, value]) => (
                  <button key={value} type="button" aria-label={label} aria-pressed={color === value} title={label}
                    onClick={() => setColor(value)} style={{ backgroundColor: value }}
                    className="grid size-7 place-items-center rounded-md text-slate-950 ring-offset-2 ring-offset-slate-900 hover:brightness-110 focus-visible:outline-2 focus-visible:outline-offset-2 aria-pressed:ring-2 aria-pressed:ring-teal-200">
                    {color === value && <Check size={16} aria-hidden="true" />}
                  </button>
                ))}
              </div>
            </fieldset>
          </div>
          <fieldset>
            <legend className="mb-2 text-sm font-medium text-slate-300">Tags existentes</legend>
            {tags.length ? (
              <div className="flex flex-wrap items-center gap-2">
                {tags.map((label) => tagProfile ? (
                  <button key={label.tag} type="button" disabled={busy} style={estiloDaEtiqueta(label.color)}
                    aria-pressed={tagProfile.tags.some(({ tag }) => tag === label.tag)}
                    className="inline-flex items-center rounded-full border px-2.5 py-1 hover:brightness-125 aria-pressed:ring-1 aria-pressed:ring-teal-300"
                    onClick={async () => {
                      setBusy(true);
                      try {
                        if (!(await toggleTag(label))) setMessage("Não foi possível alterar as tags do perfil.");
                      } finally { setBusy(false); }
                    }}>
                    <Etiqueta {...label} insideChip />
                  </button>
                ) : <Etiqueta key={label.tag} {...label} />)}
              </div>
            ) : <p className="text-sm text-slate-400">Nenhuma tag neste grupo.</p>}
          </fieldset>
          {message && <p role="alert" className="text-sm text-amber-200">{message}</p>}
          <div className="flex justify-end gap-2 border-t border-slate-700 pt-4">
            <button type="button" className="btn-secondary" disabled={busy} onClick={() => { setTagEditor(null); setMessage(""); }}>Cancelar</button>
            <button type="submit" className="btn-primary" disabled={busy}>Criar tag</button>
          </div>
        </form>
      </ModalDoPainel>}
      {membersGroup && <MembrosDoGrupo
        group={membersGroup}
        members={local.members[membersGroup] ?? []}
        subdivisions={local.subdivisions[membersGroup] ?? []}
        onClose={() => setMembersGroup(null)}
        onAdd={(member) => changeLocal((previous) => ({
          ...previous,
          members: { ...previous.members, [membersGroup]: [...(previous.members[membersGroup] ?? []), member] },
        }))}
      />}
      {groupEditor && <ModalDoPainel title={groupEditor === "subdivision" ? `Nova subdivisão de ${group}` : "Novo grupo"} onClose={() => { setGroupEditor(null); setMessage(""); }}>
        <form className="space-y-3 p-5" onSubmit={createGroup}>
          <label className="block text-sm">
            {groupEditor === "subdivision" ? "Nome da subdivisão" : "Nome do grupo"}
            <input className="input mt-1" value={name} maxLength={60} required onChange={(event) => setName(event.target.value)} />
          </label>
          {message && <p role="alert" className="text-sm text-amber-200">{message}</p>}
          <button className="btn-primary" type="submit">{groupEditor === "subdivision" ? "Criar subdivisão" : "Criar grupo"}</button>
        </form>
      </ModalDoPainel>}
      {moving && <ModalDoPainel title="Mover para grupo" onClose={() => setMoving(null)}>
        <div className="grid gap-3 p-5">
          {local.groups.map((value) => (
            <div key={value} className="grid gap-1.5">
              <button type="button" className="btn-secondary text-left" onClick={() => move(moving, value)}>{value}</button>
              {(local.subdivisions[value] ?? []).map((section) => (
                <button type="button" key={section} className="btn-secondary ml-4 text-left"
                  aria-label={`${value} / ${section}`} onClick={() => move(moving, value, section)}>{section}</button>
              ))}
            </div>
          ))}
        </div>
      </ModalDoPainel>}
      </>}
    </main>
    </div>
  );
}
