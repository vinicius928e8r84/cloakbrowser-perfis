import { Bell, Plus, Search, Tag, Trash2, X } from "lucide-react";
import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { api, type Profile, type ProfileCreateData } from "../lib/api";
import { estiloDaEtiqueta, Etiqueta, LinhaDaHome } from "./LinhaDaHome";
import type { ItemDoLote } from "../lib/loteApi";
import { ProfileWarmupDialog } from "./ProfileWarmupDialog";
import { ProfileTagDialog } from "./ProfileTagDialog";
import { DuplicateProfileDialog } from "./DuplicateProfileDialog";
import { DescricaoDoPerfil } from "./DescricaoDoPerfil";
import { ModalDoPainel } from "./ModalDoPainel";
import { SeletorDeGrupos } from "./SeletorDeGrupos";
import { GestaoDeUsuarios } from "./GestaoDeUsuarios";
import { MenuDaHome, type SecaoDaHome } from "./MenuDaHome";
import { MembrosDoGrupo } from "./MembrosDoGrupo";
import { general, groupsChanged, readGroups, saveGroups, type LocalGroups } from "../lib/localGroups";

type Label = Profile["tags"][number];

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
  const [checked, setChecked] = useState<string[]>([]);
  const [tagEditor, setTagEditor] = useState<{ profileId?: string } | null>(null);
  const [duplicateId, setDuplicateId] = useState<string | null>(null);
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
          <ProfileWarmupDialog batch={batch} setBatch={setBatch} hidden={trash} selectedProfiles={selectedProfiles} iniciar={props.lote?.iniciar}
            onStarted={() => setChecked([])} />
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
                onDuplicate={() => setDuplicateId(profile.id)}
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
      {duplicateProfile && <DuplicateProfileDialog key={duplicateProfile.id} duplicateProfile={duplicateProfile}
        onDuplicate={props.onDuplicate} onClose={() => setDuplicateId(null)}
        onCopied={(copy) => move(copy.id, local.membership[duplicateProfile.id] ?? general, local.subdivisionMembership[duplicateProfile.id])} />}
      {descriptionProfile && <DescricaoDoPerfil
        key={descriptionProfile.id}
        profile={descriptionProfile}
        onClose={() => setDescriptionId(null)}
        onSave={async (notes) => Boolean(await props.update(descriptionProfile.id, { notes }))}
      />}
      {tagEditor && <ProfileTagDialog tagProfile={tagProfile} tags={tags} name={name} color={color} busy={busy}
        message={message} setName={setName} setColor={setColor} setBusy={setBusy} setMessage={setMessage}
        createTag={createTag} toggleTag={toggleTag} onClose={() => { setTagEditor(null); setMessage(""); }} />}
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
