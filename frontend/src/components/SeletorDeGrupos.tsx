import { ChevronDown, Folder, Layers, Plus, Search } from "lucide-react";
import { ModalDoPainel } from "./ModalDoPainel";
import { useState } from "react";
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
  onSelect: (group: string, subdivision: string | null) => void;
  onCreate: (mode: "group" | "subdivision") => void;
}

function Count({ profiles }: { profiles: Profile[] }) {
  const total = profiles.length;
  return <span aria-hidden="true" className="rounded-md bg-[#f1f3f6] px-2 py-1 text-xs font-medium text-[#5b6574]" title={total === 1 ? "1 perfil" : total + " perfis"}>{total}</span>;
}

export function SeletorDeGrupos({ groups, subdivisions, membership, subdivisionMembership, profiles, group, subdivision, onSelect, onCreate }: Props) {
  const [open, setOpen] = useState(false);
  const [search, setSearch] = useState("");
  const [expanded, setExpanded] = useState<string[]>([]);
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

  function close() {
    setOpen(false);
    setSearch("");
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
    <>
      <button type="button" onClick={() => setOpen(true)} aria-haspopup="dialog" aria-expanded={open}
        className="flex min-w-0 max-w-[45vw] items-center gap-2 rounded-lg px-2 py-2 text-[13px] font-medium text-[#454c59] hover:bg-[#f6f7fa]">
        <Layers size={17} className="shrink-0 text-[#717885]" aria-hidden="true" />
        <span className="truncate">{subdivision ? `${group} / ${subdivision}` : group || "Todos os grupos"}</span>
        <ChevronDown size={15} className="shrink-0 " />
      </button>
      {open && <ModalDoPainel title="Grupos" onClose={close}>
      <section aria-label="Grupos e subdivisões" className="flex flex-col px-2 text-[13px]">
        <div className="border-b border-[#e4e7ed] p-3">
          <label className="flex items-center gap-2 rounded-[10px] border border-[#e4e7ed] bg-white px-3 text-[#818895]">
            <Search size={17} />
            <input aria-label="Pesquisar grupos e subdivisões" type="search" placeholder="Pesquisar grupos e subdivisões" value={search} onChange={(event) => setSearch(event.target.value)} className="min-w-0 flex-1 bg-transparent py-2.5 text-[13px] text-[#191d26] outline-none placeholder:text-[#818895]" />
          </label>
        </div>
        <div className="grid gap-3 overflow-y-auto p-3">
          {!query && <button type="button" onClick={() => select("", null)} aria-current={!group ? "true" : undefined}
            className="flex items-center justify-between rounded-[10px] px-3 py-2 text-left font-semibold hover:bg-[#f6f7fa] aria-[current=true]:bg-[#eaf3ff] aria-[current=true]:text-[#0672ea]">
            Todos os grupos <Count profiles={profiles.filter(p => !p.archived_at)} />
          </button>}
          {filtered.map(({ name, color, children }) => {
            const groupProfiles = profiles.filter((profile) => !profile.archived_at && (membership[profile.id] ?? groups[0]) === name);
            const collapsed = !query && !expanded.includes(name);
            return (
              <article key={name} className="overflow-hidden rounded-[10px] border border-[#e4e7ed] border-l-[3px] bg-white" style={{ borderLeftColor: color }}>
                <div className={`flex items-center hover:bg-[#f6f7fa] ${group === name && !subdivision ? "bg-[#eaf3ff]" : ""}`}>
                  <button type="button" onClick={() => select(name, null)} aria-current={group === name && !subdivision ? "true" : undefined}
                    className="flex min-w-0 flex-1 items-center gap-2.5 px-3 py-3 text-left font-semibold">
                    <Folder size={17} className="shrink-0" style={{ color }} />
                    <span className="min-w-0 flex-1 break-words" title={name}>{name}</span>
                    <Count profiles={groupProfiles} />
                  </button>
                  {children.length > 0 && !query && (
                    <button
                      type="button"
                      aria-expanded={!collapsed}
                      aria-label={`${collapsed ? "Expandir" : "Recolher"} subdivisões de ${name}`}
                      className="rounded p-1.5 text-[#717885] hover:bg-[#eff1f5]"
                      onClick={() => setExpanded((previous) => !collapsed ? previous.filter((item) => item !== name) : [...previous, name])}
                    >
                      <ChevronDown size={16} className={collapsed ? "-rotate-90" : undefined} />
                    </button>
                  )}
                </div>
                {children.length > 0 && !collapsed && <div className="border-t border-[#e4e7ed] p-1.5">
                  {children.map((section) => (
                    <button key={section} type="button" aria-label={`${name} / ${section}`} onClick={() => select(name, section)}
                      aria-current={group === name && subdivision === section ? "true" : undefined}
                      className="flex w-full items-center gap-2.5 rounded-[8px] py-2 pl-5 pr-2 text-left text-[#414856] hover:bg-[#f6f7fa] aria-[current=true]:bg-[#eaf3ff] aria-[current=true]:text-[#086ce1]">
                      <span className="min-w-0 flex-1 break-words" title={section}>{section}</span>
                      <Count profiles={groupProfiles.filter((profile) => subdivisionMembership[profile.id] === section)} />
                    </button>
                  ))}
                </div>}
              </article>
            );
          })}
          {filtered.length === 0 && <p className="px-2 py-4 text-[#717885]">Nenhum grupo ou subdivisão encontrado.</p>}
        </div>
        <div className="flex flex-wrap gap-2 border-t border-[#e4e7ed] p-3">
          <button type="button" className="flex h-9 items-center gap-1.5 rounded-[8px] border border-[#e4e7ed] bg-white px-3 text-[12px] font-medium text-[#303643] hover:bg-[#f6f7fa]" onClick={() => create("group")}><Plus size={15} /> Novo grupo</button>
          <button type="button" className="flex h-9 items-center gap-1.5 rounded-[8px] border border-[#e4e7ed] bg-white px-3 text-[12px] font-medium text-[#303643] hover:bg-[#f6f7fa]" onClick={() => create("subdivision")}><Plus size={15} /> Nova subdivisão</button>
        </div>
      </section>
      </ModalDoPainel>}
    </>
  );
}
