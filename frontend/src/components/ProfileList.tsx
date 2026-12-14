import { Plus, Search, Monitor } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import {
  DndContext,
  PointerSensor,
  closestCenter,
  useSensor,
  useSensors,
  type DragEndEvent,
} from "@dnd-kit/core";
import {
  SortableContext,
  arrayMove,
  useSortable,
  verticalListSortingStrategy,
} from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import type { Profile } from "../lib/api";
import { EstadoNaLista as EstadoDoCatalogoNaLista } from "./EstadoDoCatalogo";
import type { ItemDoLote } from "../lib/loteApi";
import { EscolhaParaAquecer } from "./EscolhaParaAquecer";
import { EstadoNaLista } from "./EstadoNaLista";
import { StatusIndicator } from "./StatusIndicator";
import {
  archivedOn,
  filterButtonClass,
  getProfileSearchText,
  getTagFilters,
  type FilterMode,
} from "./apoioDaLista";

interface ProfileListProps {
  profiles: Profile[];
  selectedId: string | null;
  onSelect: (id: string) => void;
  onNew: () => void;
  onReorder: (orderedIds: string[]) => void;
  lote?: { itens: Record<string, ItemDoLote>; ativo: boolean; iniciar: (ids: string[]) => Promise<void> };
}

interface RowProps {
  profile: Profile;
  selected: boolean;
  draggable: boolean;
  onSelect: (id: string) => void;
  marcada?: boolean;
  item?: ItemDoLote;
}

function SortableProfileRow({ profile, selected, draggable, onSelect, marcada, item }: RowProps) {
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } =
    useSortable({ id: profile.id, disabled: !draggable });

  return (
    <button
      ref={setNodeRef}
      style={{ transform: CSS.Transform.toString(transform), transition }}
      onClick={() => onSelect(profile.id)}
      {...attributes}
      {...listeners}
      {...(marcada === undefined ? {} : { role: "checkbox", "aria-checked": marcada })}
      className={`w-full text-left px-3 py-1 rounded-md mb-1 transition-colors ${
        draggable ? "cursor-grab active:cursor-grabbing" : ""
      } ${isDragging ? "opacity-50" : ""} ${
        selected
          ? "bg-surface-3 border border-border-hover"
          : "hover:bg-surface-2 border border-transparent"
      }`}
    >
      <div className="flex items-center gap-2">
        {marcada !== undefined && <span aria-hidden="true">{marcada ? "☑" : "☐"}</span>}
        <StatusIndicator status={profile.status} />
        <span className="text-sm font-medium truncate">{profile.name}</span>
        {item && <EstadoNaLista item={item} />}
        {(profile.extension_paths?.length ?? 0) > 0 && (
          <span className="ml-auto shrink-0 text-[11px] text-gray-400" title="Extensões neste perfil">
            🧩 {profile.extension_paths.length}
          </span>
        )}
      </div>
      {profile.archived_at && (
        <div className="mt-1 ml-4 text-xs text-gray-500">{archivedOn(profile)}</div>
      )}
      <EstadoDoCatalogoNaLista profile={profile} />
      {(profile.tags.length > 0 || profile.notes) && (
        <div className="mt-1 ml-4 flex min-w-0 items-center gap-1.5">
          {profile.tags.map((t) => (
            <span
              key={t.tag}
              className="shrink-0 max-w-24 truncate text-[10px] px-1.5 py-0.5 rounded-full bg-surface-4 text-gray-400"
              style={{ color: "#fff", backgroundColor: t.color ? `${t.color}70` : undefined }}
              title={t.tag}
            >
              {t.tag}
            </span>
          ))}
          {profile.notes && (
            <span className="min-w-0 truncate text-xs text-gray-500" title={profile.notes}>
              {profile.notes}
            </span>
          )}
        </div>
      )}
    </button>
  );
}

export function ProfileList({ profiles: allProfiles, selectedId, onSelect, onNew, onReorder, lote }: ProfileListProps) {
  const profiles = useMemo(() => allProfiles.filter((p) => !p.archived_at), [allProfiles]);
  const archived = useMemo(() => allProfiles.filter((p) => p.archived_at), [allProfiles]);
  const [escolha, setEscolha] = useState<Set<string> | null>(null);
  const [search, setSearch] = useState("");
  const [filterMode, setFilterMode] = useState<FilterMode>("all");
  const [selectedTags, setSelectedTags] = useState<string[]>([]);
  const normalizedSearch = search.trim().toLowerCase();
  const tagFilters = useMemo(() => getTagFilters(profiles), [profiles]);
  const selectedTagSet = useMemo(() => new Set(selectedTags), [selectedTags]);
  const ungroupedCount = useMemo(
    () => profiles.filter((profile) => profile.tags.length === 0).length,
    [profiles],
  );

  useEffect(() => {
    const availableTags = new Set(tagFilters.map((tag) => tag.tag));
    setSelectedTags((current) => {
      const next = current.filter((tag) => availableTags.has(tag));
      return next.length === current.length ? current : next;
    });
  }, [tagFilters]);

  useEffect(() => {
    if (filterMode === "tags" && selectedTags.length === 0) {
      setFilterMode("all");
    }
    if (filterMode === "archived" && archived.length === 0) {
      setFilterMode("all");
    }
  }, [filterMode, selectedTags.length, archived.length]);

  const selectAll = () => {
    setFilterMode("all");
    setSelectedTags([]);
  };

  const selectUngrouped = () => {
    setFilterMode("ungrouped");
    setSelectedTags([]);
  };

  const toggleTagFilter = (tag: string) => {
    const nextTags = selectedTagSet.has(tag)
      ? selectedTags.filter((selected) => selected !== tag)
      : [...selectedTags, tag];
    setSelectedTags(nextTags);
    setFilterMode(nextTags.length === 0 ? "all" : "tags");
  };

  const selectArchived = () => {
    setFilterMode("archived");
    setSelectedTags([]);
  };

  const archivedWithThisName =
    normalizedSearch === "" || filterMode === "archived"
      ? 0
      : archived.filter((p) => p.name.toLowerCase().includes(normalizedSearch)).length;

  const filtered = (filterMode === "archived" ? archived : profiles).filter((profile) => {
    const matchesSearch = getProfileSearchText(profile).includes(normalizedSearch);
    const matchesTag = (() => {
      if (filterMode === "all" || filterMode === "archived") return true;
      if (filterMode === "ungrouped") return profile.tags.length === 0;
      if (selectedTags.length === 0) return true;

      const profileTags = new Set(profile.tags.map((tag) => tag.tag));
      return selectedTags.every((tag) => profileTags.has(tag));
    })();
    return matchesSearch && matchesTag;
  });

  const runningCount = profiles.filter((p) => p.status === "running").length;

  // Reordering is disabled while any filter is active because dragging within
  // a filtered subset is ambiguous. All + empty search preserves list order.
  const escolhendo = escolha !== null && filterMode !== "archived";
  const dragEnabled = normalizedSearch === "" && filterMode === "all" && !escolhendo;
  const alternar = (id: string) =>
    setEscolha((atual) => {
      const novo = new Set(atual);
      if (!novo.delete(id)) novo.add(id);
      return novo;
    });

  // A small activation distance so a plain click still selects (no accidental drag).
  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 5 } }),
  );

  const handleDragEnd = (event: DragEndEvent) => {
    const { active, over } = event;
    if (!over || active.id === over.id) return;
    const ids = profiles.map((p) => p.id);
    const from = ids.indexOf(String(active.id));
    const to = ids.indexOf(String(over.id));
    if (from === -1 || to === -1) return;
    onReorder(arrayMove(ids, from, to));
  };

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="p-4 border-b border-border">
        <div className="flex items-center gap-2 mb-3">
          <Monitor className="h-4 w-4 text-accent" />
          <h1 className="text-sm font-semibold tracking-tight">Clocap Browser</h1>
        </div>
        {runningCount > 0 && (
          <div className="text-xs text-gray-500 mb-3">
            {runningCount} em execução
          </div>
        )}
        {/* Search */}
        <div className="relative">
          <Search className="absolute left-2.5 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-gray-500" />
          <input
            type="text"
            placeholder="Buscar perfis"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="input pl-8 py-1.5 text-xs"
          />
        </div>
        {allProfiles.length > 0 && (
          <div
            role="group"
            aria-label="Profile tag filters"
            className="-mx-1 mt-3 flex flex-wrap gap-1 px-1 pb-1"
          >
            <button
              type="button"
              aria-label={`Todos ${profiles.length}`}
              aria-pressed={filterMode === "all"}
              onClick={selectAll}
              className={filterButtonClass(filterMode === "all")}
            >
              <span>Todos</span>
              <span className="ml-1 opacity-70">{profiles.length}</span>
            </button>
            <button
              type="button"
              aria-label={`Sem tag ${ungroupedCount}`}
              aria-pressed={filterMode === "ungrouped"}
              onClick={selectUngrouped}
              className={filterButtonClass(filterMode === "ungrouped")}
            >
              <span>Sem tag</span>
              <span className="ml-1 opacity-70">{ungroupedCount}</span>
            </button>
            {tagFilters.map((tag) => (
              <button
                key={tag.tag}
                type="button"
                aria-label={`${tag.tag} ${tag.count}`}
                aria-pressed={filterMode === "tags" && selectedTagSet.has(tag.tag)}
                onClick={() => toggleTagFilter(tag.tag)}
                className={filterButtonClass(filterMode === "tags" && selectedTagSet.has(tag.tag))}
                title={tag.tag}
              >
                <span>{tag.tag}</span>
                <span className="ml-1 opacity-70">{tag.count}</span>
              </button>
            ))}
            {archived.length > 0 && (
              <button
                type="button"
                aria-pressed={filterMode === "archived"}
                onClick={selectArchived}
                className={filterButtonClass(filterMode === "archived")}
              >
                Arquivados ({archived.length})
              </button>
            )}
          </div>
        )}
        {lote && filterMode !== "archived" && (
          <EscolhaParaAquecer
            profiles={profiles}
            escolha={escolha}
            onEscolha={setEscolha}
            onIniciar={lote.iniciar}
            loteAtivo={lote.ativo}
          />
        )}
      </div>

      {archivedWithThisName > 0 && (
        <div className="px-4 py-2 text-xs text-gray-400 border-b border-border">
          {archivedWithThisName === 1
            ? "1 perfil arquivado também tem esse nome"
            : `${archivedWithThisName} perfis arquivados também têm esse nome`}
          {" · "}
          <button type="button" onClick={selectArchived} className="underline hover:text-gray-200">
            Ver arquivados
          </button>
        </div>
      )}

      {/* Profile list */}
      <div className="flex-1 overflow-y-auto p-2">
        {filtered.length === 0 && (
          <div className="text-center text-gray-500 text-xs py-8">
            {allProfiles.length === 0 ? "Nenhum perfil cadastrado" : "Nenhum perfil encontrado"}
          </div>
        )}
        <DndContext sensors={sensors} collisionDetection={closestCenter} onDragEnd={handleDragEnd}>
          <SortableContext items={filtered.map((p) => p.id)} strategy={verticalListSortingStrategy}>
            {filtered.map((profile) => (
              <SortableProfileRow
                key={profile.id}
                profile={profile}
                selected={selectedId === profile.id}
                draggable={dragEnabled}
                onSelect={escolhendo ? alternar : onSelect}
                marcada={escolhendo ? escolha.has(profile.id) : undefined}
                item={lote?.itens[profile.id]}
              />
            ))}
          </SortableContext>
        </DndContext>
      </div>

      {/* New profile button */}
      <div className="p-3 border-t border-border">
        <button onClick={onNew} className="btn-secondary w-full flex items-center justify-center gap-1.5">
          <Plus className="h-3.5 w-3.5" />
          <span>Novo perfil</span>
        </button>
      </div>
    </div>
  );
}
