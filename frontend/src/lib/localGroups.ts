import type { Membro } from "../components/MembrosDoGrupo";
import type { Profile } from "./api";

export type LocalUser = { id: string; name: string; email: string };
export type LocalGroups = {
  groups: string[];
  membership: Record<string, string>;
  tags: Record<string, Profile["tags"]>;
  subdivisions: Record<string, string[]>;
  members: Record<string, Membro[]>;
  subdivisionMembership: Record<string, string | null>;
  users: LocalUser[];
};

const storageKey = "cloakbrowser.home.groups.v1";
export const general = "Geral";
export const groupsChanged = "cloakbrowser-groups-changed";

export function emailKey(email: string) {
  return email.trim().toLowerCase();
}

export function readGroups(): LocalGroups {
  const defaults: LocalGroups = {
    groups: [general], membership: {}, tags: {}, members: {},
    subdivisions: {}, subdivisionMembership: {}, users: [],
  };
  try {
    const saved = localStorage.getItem(storageKey);
    if (!saved) return defaults;
    const data: LocalGroups = { ...defaults, ...JSON.parse(saved) };
    const users = new Map(data.users.map((user) => [emailKey(user.email), user]));
    for (const member of Object.values(data.members).flat()) {
      const key = emailKey(member.email);
      if (!users.has(key)) users.set(key, { id: `member:${key}`, name: "", email: member.email });
    }
    return { ...data, users: [...users.values()] };
  } catch {
    return defaults;
  }
}

export function saveGroups(data: LocalGroups) {
  localStorage.setItem(storageKey, JSON.stringify(data));
  window.dispatchEvent(new Event(groupsChanged));
}
