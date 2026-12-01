import type { Profile } from "../lib/api";

export interface TagFilter {
  tag: string;
  color: string | null;
  count: number;
}

export type FilterMode = "all" | "ungrouped" | "tags" | "archived";

export function archivedOn(profile: Profile): string {
  const when = new Date(profile.archived_at ?? "");
  return `Arquivado em ${when.toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit" })}`;
}

export function getTagFilters(profiles: Profile[]): TagFilter[] {
  const tags = new Map<string, TagFilter>();

  profiles.forEach((profile) => {
    profile.tags.forEach((tag) => {
      const current = tags.get(tag.tag);
      if (current) {
        current.count += 1;
        current.color = current.color ?? tag.color;
        return;
      }
      tags.set(tag.tag, { tag: tag.tag, color: tag.color, count: 1 });
    });
  });

  return Array.from(tags.values()).sort((a, b) =>
    a.tag.localeCompare(b.tag, undefined, { numeric: true, sensitivity: "base" }),
  );
}

export function filterButtonClass(active: boolean): string {
  return [
    "shrink-0 rounded-full border px-2 py-1 text-[11px] font-medium transition-colors",
    "focus:outline-none focus:ring-1 focus:ring-accent/50",
    active
      ? "border-accent bg-accent text-white"
      : "border-border bg-surface-2 text-gray-400 hover:bg-surface-3 hover:text-gray-200",
  ].join(" ");
}

export function getProfileSearchText(profile: Profile): string {
  return [profile.name, profile.proxy, profile.notes]
    .filter(Boolean)
    .join(" ")
    .toLowerCase();
}
