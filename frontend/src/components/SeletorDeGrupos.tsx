import { ChevronDown, Folder, Plus, Search, Settings, UsersRound } from "lucide-react";
import { useRef, useState } from "react";
import type { Profile } from "../lib/api";

const colors = ["#55c9bc", "#a7a3ff", "#68b0ed", "#edbc78", "#e79ba8"];

interface Props {
  groups: string[];
  subdivisions: Record<string, string[]>;
  membership: Record<string, string>;
  subdivisionMembership: Record<string, string | null>;
  profiles: Profile[];
  group: string;
  subdivision: string | null;
  onSettings: (group: string) => void;
  onSelect: (group: string, subdivision: string | null) => void;
  onCreate: (mode: "group" | "subdivision") => void;
}

function Count({ profiles }: { profiles: Profile[] }) {
  const running = profiles.filter((profile) => profile.status === "running").length;
  return (
    <span className="flex shrink-0 items-center gap-2 text-xs tabular-nums text-slate-300" title={`${running} em execução de ${profiles.length} perfis`}>
      <UsersRound size={15} className={running ? "text-teal-300" : "text-slate-500"} />
      <span>{running} / {profiles.length}</span>
    </span>
  );
}

export function SeletorDeGrupos({ groups, subdivisions, membership, subdivisionMembership, profiles, group, subdivision, onSettings, onSelect, onCreate }: Props) {
  const menu = useRef<HTMLDetailsElement>(null);
  const [search, setSearch] = useState("");
  const [collapsedGroups, setCollapsedGroups] = useState<string[]>([]);
  const query = search.trim().toLocaleLowerCase("pt-BR");
  const filtered = groups.map((name, index) => {
    const children = subdivisions[name] ?? [];
    const matchesGroup = name.toLocaleLowerCase("pt-BR").includes(query);
    return {
      name,
      color: colors[index % colors.length],
      matchesGroup,
      children: matchesGroup ? children : children.filter((child) => child.toLocaleLowerCase("pt-BR").includes(query)),
    };
  }).filter(({ matchesGroup, children }) => matchesGroup || children.length);

  function close(restoreFocus = true) {
    if (menu.current) menu.current.open = false;
    setSearch("");
    if (restoreFocus) menu.current?.querySelector("summary")?.focus();
  }

  function select(name: string, section: string | null) {
    onSelect(name, section);
    close();
  }

  function create(mode: "group" | "subdivision") {
    close();
    onCreate(mode);
  }

  return (
    <details ref={menu} className="group/menu relative" onBlur={(event) => {
      if (!event.currentTarget.contains(event.relatedTarget) && event.currentTarget.open) close(false);
    }} onKeyDown={(event) => {
      if (event.key === "Escape" && event.currentTarget.open) close();
    }}>
      <summary className="btn-secondary flex max-w-[55vw] cursor-pointer list-none items-center gap-2 [&::-webkit-details-marker]:hidden">
        <Folder size={16} className="shrink-0 text-teal-300" />
        <span className="truncate">{subdivision ? `${group} / ${subdivision}` : group}</span>
        <ChevronDown size={15} className="shrink-0 group-open/menu:rotate-180" />
      </summary>
      <section aria-label="Grupos e subdivisões" className="absolute left-0 top-full z-20 mt-2 flex max-h-[min(38rem,70dvh)] w-[min(28rem,calc(100vw-6rem))] flex-col overflow-hidden rounded-2xl border border-slate-700 bg-[#141e2c] text-sm shadow-2xl sm:w-[min(28rem,calc(100vw-14rem))]">
        <div className="border-b border-slate-700/70 p-3">
          <label className="flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-950/50 px-3 text-slate-400">
            <Search size={17} />
            <input aria-label="Pesquisar grupos e subdivisões" type="search" placeholder="Pesquisar grupos e subdivisões" value={search} onChange={(event) => setSearch(event.target.value)} className="min-w-0 flex-1 bg-transparent py-2.5 text-sm text-slate-100 outline-none" />
          </label>
        </div>
        <div className="grid gap-3 overflow-y-auto p-3">
          {filtered.map(({ name, color, children }) => {
            const groupProfiles = profiles.filter((profile) => !profile.archived_at && (membership[profile.id] ?? groups[0]) === name);
            const collapsed = !query && collapsedGroups.includes(name);
            return (
              <article key={name} className="overflow-hidden rounded-xl border border-slate-700 border-l-[3px] bg-slate-900/70" style={{ borderLeftColor: color }}>
                <div className={`flex items-center hover:bg-slate-800/70 ${group === name && !subdivision ? "bg-slate-800" : ""}`}>
                  <button type="button" onClick={() => select(name, null)} aria-current={group === name && !subdivision ? "true" : undefined}
                    className="flex min-w-0 flex-1 items-center gap-2.5 px-3 py-3 text-left font-semibold">
                    <Folder size={17} className="shrink-0" style={{ color }} />
                    <span className="min-w-0 flex-1 truncate" title={name}>{name}</span>
                    <Count profiles={groupProfiles} />
                  </button>
                  {children.length > 0 && !query && (
                    <button
                      type="button"
                      aria-expanded={!collapsed}
                      aria-label={`${collapsed ? "Expandir" : "Recolher"} subdivisões de ${name}`}
                      className="rounded p-1.5 text-slate-300 hover:text-white"
                      onClick={() => setCollapsedGroups((previous) => collapsed ? previous.filter((item) => item !== name) : [...previous, name])}
                    >
                      <ChevronDown size={16} className={collapsed ? "-rotate-90" : undefined} />
                    </button>
                  )}
                  <button type="button" aria-label={`Configurações de ${name}`} title={`Configurações de ${name}`}
                    className="mr-2 rounded p-1.5 text-slate-300 hover:text-white"
                    onClick={() => { close(); onSettings(name); }}>
                    <Settings size={16} />
                  </button>
                </div>
                {children.length > 0 && !collapsed && <div className="border-t border-slate-700/70 p-1.5">
                  {children.map((section) => (
                    <button key={section} type="button" aria-label={`${name} / ${section}`} onClick={() => select(name, section)}
                      aria-current={group === name && subdivision === section ? "true" : undefined}
                      className="flex w-full items-center gap-2.5 rounded-md py-2 pl-5 pr-2 text-left text-slate-200 hover:bg-slate-800 aria-[current=true]:bg-teal-950 aria-[current=true]:text-teal-100">
                      <span className="min-w-0 flex-1 truncate" title={section}>{section}</span>
                      <Count profiles={groupProfiles.filter((profile) => subdivisionMembership[profile.id] === section)} />
                    </button>
                  ))}
                </div>}
              </article>
            );
          })}
          {filtered.length === 0 && <p className="px-2 py-4 text-slate-400">Nenhum grupo ou subdivisão encontrado.</p>}
        </div>
        <div className="flex flex-wrap gap-2 border-t border-slate-700/70 p-3">
          <button type="button" className="btn-secondary flex items-center gap-1.5" onClick={() => create("group")}><Plus size={15} /> Criar novo grupo</button>
          <button type="button" className="btn-secondary flex items-center gap-1.5" onClick={() => create("subdivision")}><Plus size={15} /> Criar subdivisão</button>
        </div>
      </section>
    </details>
  );
}
