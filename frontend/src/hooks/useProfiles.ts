import { useCallback, useEffect, useState } from "react";
import { api, ApiError, type Profile, type ProfileCreateData } from "../lib/api";
import { catalogoApi, INTERVALO_DA_CONFERENCIA_MS } from "../lib/catalogoApi";

export interface NameConflict {
  message: string;
  archived: { id: string; name: string } | null;
}

function nameConflictOf(err: unknown): NameConflict | null {
  if (err instanceof ApiError && err.status === 409 && err.archivedProfile !== undefined) {
    return { message: err.message, archived: err.archivedProfile };
  }
  return null;
}

export function useProfiles() {
  const [profiles, setProfiles] = useState<Profile[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [nameConflict, setNameConflict] = useState<NameConflict | null>(null);

  const refresh = useCallback(async () => {
    try {
      const data = await api.listProfiles();
      setProfiles(data);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to fetch profiles");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
    // Poll for status changes every 3 seconds
    const interval = setInterval(refresh, 3000);
    const conferir = () => catalogoApi.conferir().then(refresh, () => {});
    conferir();
    const conferencia = setInterval(conferir, INTERVALO_DA_CONFERENCIA_MS);
    return () => {
      clearInterval(interval);
      clearInterval(conferencia);
    };
  }, [refresh]);

  const create = useCallback(
    async (data: ProfileCreateData): Promise<Profile | undefined> => {
      try {
        const profile = await api.createProfile(data);
        setProfiles((prev) => [profile, ...prev]);
        setNameConflict(null);
        return profile;
      } catch (err) {
        const conflict = nameConflictOf(err);
        if (conflict) return void setNameConflict(conflict);
        setError(err instanceof Error ? err.message : "Failed to create profile");
      }
    },
    [],
  );

  const update = useCallback(
    async (id: string, data: Partial<ProfileCreateData>) => {
      try {
        const profile = await api.updateProfile(id, data);
        setProfiles((prev) => prev.map((p) => (p.id === id ? profile : p)));
        setNameConflict(null);
        return profile;
      } catch (err) {
        const conflict = nameConflictOf(err);
        if (conflict) return void setNameConflict(conflict);
        setError(err instanceof Error ? err.message : "Failed to update profile");
      }
    },
    [],
  );

  // Persist a manual order. Optimistic so the UI updates instantly; the 3s poll
  // then confirms the server order rather than reverting it. Resync on failure.
  const reorder = useCallback(
    async (orderedIds: string[]) => {
      setProfiles((prev) => {
        const byId = new Map(prev.map((p) => [p.id, p]));
        const ordered = orderedIds
          .map((id) => byId.get(id))
          .filter((p): p is Profile => p !== undefined);
        return [...ordered, ...prev.filter((p) => !orderedIds.includes(p.id))];
      });
      try {
        await api.reorderProfiles(orderedIds);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to reorder profiles");
        await refresh();
      }
    },
    [refresh],
  );

  const archive = useCallback(
    async (id: string) => {
      try {
        const archived = await api.archiveProfile(id);
        setProfiles((prev) => prev.map((p) => (p.id === id ? archived : p)));
      } catch (err) {
        setError(err instanceof Error ? err.message : "Não consegui arquivar o perfil");
      }
    },
    [],
  );

  const unarchive = useCallback(
    async (id: string): Promise<Profile | undefined> => {
      try {
        const profile = await api.unarchiveProfile(id);
        setProfiles((prev) => prev.map((p) => (p.id === id ? profile : p)));
        setNameConflict(null);
        return profile;
      } catch (err) {
        setError(err instanceof Error ? err.message : "Não consegui desarquivar o perfil");
      }
    },
    [],
  );

  const launch = useCallback(
    async (id: string) => {
      // Don't swallow: a launch denial (out of seats, bad/expired key) carries a
      // structured reason + upgrade CTA that LaunchButton renders. Re-throw so it
      // reaches the button's own catch instead of a flat hook-level banner.
      const result = await api.launchProfile(id);
      await refresh();
      return result;
    },
    [refresh],
  );

  const stop = useCallback(
    async (id: string) => {
      try {
        await api.stopProfile(id);
        await refresh();
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to stop profile");
      }
    },
    [refresh],
  );

  // Wipe browser state + re-roll fingerprint. Stays stopped — the profile keeps
  // its config (proxy, locale, bookmarks, default search) and takes a fresh
  // identity; the user launches it when ready.
  const reset = useCallback(
    async (id: string) => {
      try {
        await api.resetProfile(id);
        await refresh();
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to reset profile");
      }
    },
    [refresh],
  );

  // Clone a profile into a new profile (same settings + fingerprint). With
  // includeBrowserState the source's cookies, logged-in sessions and history
  // come along too, so the clone opens already signed in. Returns the clone so
  // the caller can select it.
  const duplicate = useCallback(
    async (id: string, includeBrowserState = false): Promise<Profile | undefined> => {
      try {
        const profile = await api.duplicateProfile(id, includeBrowserState);
        setProfiles((prev) => [profile, ...prev]);
        return profile;
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to duplicate profile");
      }
    },
    [],
  );

  const dismissNameConflict = useCallback(() => setNameConflict(null), []);

  return { profiles, loading, error, nameConflict, dismissNameConflict, refresh, create, update, archive, unarchive, reorder, launch, stop, reset, duplicate };
}
