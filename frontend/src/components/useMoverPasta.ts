import { useCallback, useEffect, useState } from "react";
import { api, type DataFolder, type DataFolderMove } from "../lib/api";

export function useMoverPasta() {
  const [folder, setFolder] = useState<DataFolder | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [moved, setMoved] = useState<DataFolderMove | null>(null);

  useEffect(() => {
    api
      .getDataFolder()
      .then(setFolder)
      .catch(() => setError("Não consegui carregar os dados da pasta."));
  }, []);

  const move = useCallback(async (destination?: string) => {
    setBusy(true);
    setError(null);
    try {
      setMoved(await api.moveDataFolder(destination));
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Não consegui mover a pasta de dados.",
      );
    } finally {
      setBusy(false);
    }
  }, []);

  return { folder, busy, error, moved, move };
}
