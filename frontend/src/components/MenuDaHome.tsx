import { Building2, Check, ChevronDown, Factory, House, Package, SlidersHorizontal, Store, Users } from "lucide-react";

const groups = [
  { name: "Gestão", items: [
    { name: "Tarefas", Icon: Check },
    { name: "Metas", Icon: Package },
    { name: "Pessoas", Icon: Users },
  ] },
  { name: "Lojas", items: [
    { name: "Lojas", Icon: Store },
    { name: "Store Factory", Icon: Factory },
    { name: "Documentos", Icon: Building2 },
  ] },
] as const;

export type SecaoDaHome = "Overview" | (typeof groups)[number]["items"][number]["name"];

interface Props {
  section: SecaoDaHome;
  onSelect: (section: SecaoDaHome) => void;
  onSettings: () => void;
}

export function MenuDaHome({ section, onSelect, onSettings }: Props) {
  const itemClass = "flex w-full items-center justify-center gap-2 rounded-lg px-2 py-2.5 text-sm hover:bg-slate-800 focus-visible:outline focus-visible:outline-sky-300 sm:justify-start sm:px-3";

  function item(name: SecaoDaHome, Icon: typeof House) {
    const active = name === section;
    return (
      <button
        key={name}
        type="button"
        aria-label={name}
        aria-current={active ? "page" : undefined}
        title={name}
        onClick={() => onSelect(name)}
        className={`${itemClass} ${active ? "bg-sky-950 font-semibold text-sky-200" : "text-slate-200"}`}
      >
        <Icon size={17} aria-hidden="true" className="shrink-0" />
        <span className="hidden sm:inline">{name}</span>
      </button>
    );
  }

  return (
    <aside className="flex w-14 shrink-0 flex-col border-r border-slate-700/60 bg-[#101827] text-slate-100 sm:w-44" aria-label="Menu lateral">
      <p className="px-2 py-4 text-center text-xs font-semibold leading-tight sm:px-5 sm:text-left sm:text-base">Clocap Browser</p>
      <nav aria-label="Seções do painel" className="min-h-0 flex-1 space-y-3 overflow-y-auto px-2 pb-2">
        {item("Overview", House)}
        {groups.map(({ name, items }) => (
          <details key={name} open className="group">
            <summary
              aria-label={`Grupo ${name}`}
              title={name}
              className="flex cursor-pointer list-none flex-col items-center justify-center gap-1 rounded-lg py-2 text-[0.5625rem] sm:flex-row sm:gap-2 sm:text-xs font-medium uppercase tracking-wide text-slate-400 hover:bg-slate-800 focus-visible:outline focus-visible:outline-sky-300 sm:justify-between sm:px-3 [&::-webkit-details-marker]:hidden"
            >
              <span>{name}</span>
              <ChevronDown size={14} aria-hidden="true" className="-rotate-90 transition-transform group-open:rotate-0" />
            </summary>
            <div className="space-y-1">{items.map(({ name, Icon }) => item(name, Icon))}</div>
          </details>
        ))}
      </nav>
      <div className="border-t border-slate-700/60 p-2">
        <button type="button" aria-label="Configurações" title="Configurações" onClick={onSettings} className={`${itemClass} text-slate-200`}>
          <SlidersHorizontal size={17} aria-hidden="true" /> <span className="hidden sm:inline">Configurações</span>
        </button>
      </div>
    </aside>
  );
}
