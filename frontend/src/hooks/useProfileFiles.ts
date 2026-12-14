import { useCallback, useEffect, useRef, useState } from "react";
import { api, type ProfileFile } from "../lib/api";

function sameFiles(a: ProfileFile[], b: ProfileFile[]): boolean {
  return (
    a.length === b.length &&
    a.every((file, i) => {
      const other = b[i];
      return (
        !!other &&
        file.id === other.id &&
        file.state === other.state &&
        file.size === other.size &&
        file.name === other.name
      );
    })
  );
}

export interface Transfer {
  id: string;
  name: string;
  state: "uploading" | "done" | "failed";
  error?: string;
  file: File;
  kind?: "folder";
}

export function useProfileFiles(profileId: string, includeDefaultFolders = false, habilitado = true) {
  const [files, setFiles] = useState<ProfileFile[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [transfers, setTransfers] = useState<Transfer[]>([]);
  const [error, setError] = useState<string | null>(null);
  const mutations = useRef(0);
  const listing = useRef(false);

  const refresh = useCallback(async () => {
    if (!habilitado || listing.current) return;
    listing.current = true;
    const generation = mutations.current;
    try {
      const next = await api.listProfileFiles(profileId, includeDefaultFolders);
      if (generation !== mutations.current) return;
      setFiles((prev) => (sameFiles(prev, next) ? prev : next));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to list files");
    } finally {
      listing.current = false;
      setLoaded(true);
    }
  }, [profileId, includeDefaultFolders, habilitado]);

  const uploadFiles = useCallback(
    async (chosen: File[], kind?: "folder") => {
      setError(null);
      for (const file of chosen) {
        const id = `${Date.now()}-${file.name}-${Math.random().toString(36).slice(2, 8)}`;
        setTransfers((prev) => [...prev, { id, name: file.name, state: "uploading", file, kind }]);
        mutations.current += 1;
        try {
          const added = await api.uploadProfileFile(profileId, file, kind);
          setFiles((prev) => [added, ...prev.filter((f) => f.id !== added.id)]);
          setTransfers((prev) => prev.map((t) => (t.id === id ? { ...t, state: "done" } : t)));
        } catch (err) {
          const message = err instanceof Error ? err.message : "Upload failed";
          setTransfers((prev) =>
            prev.map((t) => (t.id === id ? { ...t, state: "failed", error: message } : t)),
          );
        } finally {
          mutations.current += 1;
        }
      }
    },
    [profileId],
  );

  const dismissTransfer = useCallback(
    (id: string) => setTransfers((prev) => prev.filter((t) => t.id !== id)),
    [],
  );

  const retryTransfer = useCallback(
    async (id: string) => {
      const transfer = transfers.find((t) => t.id === id);
      if (!transfer) return;
      dismissTransfer(id);
      await uploadFiles([transfer.file], transfer.kind);
    },
    [transfers, dismissTransfer, uploadFiles],
  );

  useEffect(() => {
    const done = transfers.filter((t) => t.state === "done");
    if (done.length === 0) return;
    const timer = setTimeout(
      () => setTransfers((prev) => prev.filter((t) => t.state !== "done")),
      6000,
    );
    return () => clearTimeout(timer);
  }, [transfers]);

  const uploading = transfers.some((t) => t.state === "uploading");

  const remove = useCallback(
    async (fileId: string, recoverable = false) => {
      try {
        setError(null);
        mutations.current += 1;
        await api.deleteProfileFile(profileId, fileId, recoverable);
        setFiles((prev) => prev.filter((f) => f.id !== fileId));
      } catch (err) {
        setError(err instanceof Error ? err.message : "Delete failed");
      } finally {
        mutations.current += 1;
      }
    },
    [profileId],
  );

  const rename = async (fileId: string, name: string) => {
    setError(null);
    mutations.current += 1;
    try {
      const updated = await api.renameProfileFile(profileId, fileId, name);
      setFiles((prev) => prev.map((file) => file.id === fileId ? updated : file));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Não foi possível renomear o item.");
    } finally {
      mutations.current += 1;
    }
  };

  useEffect(() => {
    refresh();
  }, [refresh]);

  const pickNative = async () => {
    try {
      const result = await api.pickProfileFiles(profileId);
      const added = new Set(result.files.map((file) => file.id));
      setFiles((previous) => [...result.files, ...previous.filter((file) => !added.has(file.id))]);
      return result.errors;
    } finally {
      mutations.current += 1;
    }
  };

  return {
    files, loaded, transfers, uploading, error, refresh,
    uploadFiles, remove, rename, pickNative, dismissTransfer, retryTransfer,
    clearError: () => setError(null),
  };
}
