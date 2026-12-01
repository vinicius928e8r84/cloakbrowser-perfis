import { X } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "../lib/api";
import type { ExtensionAdded, ExtensionItem, Profile } from "../lib/api";

interface ExtensionsSectionProps {
  profile: Profile | null;
  copyFrom: string | null | undefined;
  folders: string[];
  onCreateChange: (copyFrom: string | null, folders: string[]) => void;
}

function describeAdded(added: ExtensionAdded): string {
  const key = added.key_created ? "a key foi criada na cópia" : "a key já existia";
  return `${added.name} ${added.version} · ID ${added.ext_id} · ${key}`;
}

function baseName(path: string): string {
  return path.split(/[\\/]/).filter(Boolean).pop() ?? path;
}

export function ExtensionsSection({ profile, copyFrom, folders, onCreateChange }: ExtensionsSectionProps) {
  const [items, setItems] = useState<ExtensionItem[]>([]);
  const [others, setOthers] = useState<Profile[]>([]);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [typing, setTyping] = useState<string | null>(null);
  const [typedPath, setTypedPath] = useState("");
  const [sharing, setSharing] = useState<string | null>(null);
  const [targets, setTargets] = useState<string[]>([]);
  const profileId = profile?.id;

  const load = useCallback(async () => {
    if (!profileId) return;
    try {
      setItems(await api.listExtensions(profileId));
    } catch {
      setItems([]);
    }
  }, [profileId]);

  useEffect(() => {
    load();
  }, [load, profile?.extension_paths?.length]);

  useEffect(() => {
    api.listProfiles().then((all) => setOthers(all.filter((p) => p.id !== profileId))).catch(() => setOthers([]));
  }, [profileId]);

  const run = async (job: () => Promise<string | void>) => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const message = await job();
      if (message) setNotice(message);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não consegui concluir. Tente de novo.");
    } finally {
      setBusy(false);
    }
  };

  const chooseFolder = async (target: string): Promise<string | null> => {
    try {
      return (await api.pickExtensionFolder()).path;
    } catch (err) {
      if (err instanceof ApiError && err.status === 501) {
        setTyping(target);
        setTypedPath("");
        return null;
      }
      throw err;
    }
  };

  const applyFolder = async (target: string, folder: string): Promise<string | void> => {
    if (!profile) {
      onCreateChange(copyFrom ?? null, [...folders, folder]);
      return;
    }
    if (target === "add") return describeAdded(await api.addExtension(profile.id, folder));
    const before = items.find((item) => item.entry === target);
    const updated = await api.updateExtension(profile.id, target, folder);
    return `${before?.name ?? updated.name}: ${before?.version} → ${updated.version}, mesmo ID ✓`;
  };

  const pickFor = (target: string) =>
    run(async () => {
      const folder = await chooseFolder(target);
      if (folder) return applyFolder(target, folder);
    });

  const submitTyped = () =>
    run(async () => {
      const target = typing;
      setTyping(null);
      if (target && typedPath.trim()) return applyFolder(target, typedPath.trim());
    });

  const remove = (item: ExtensionItem) => {
    const text = `Tirar ${item.name} deste perfil? A cópia dentro do perfil sai. O que a extensão guardou fica, e a pasta original não é tocada.`;
    if (!profile || !confirm(text)) return;
    run(async () => {
      await api.removeExtension(profile.id, item.entry);
      return `${item.name} saiu deste perfil.`;
    });
  };

  const share = (item: ExtensionItem) =>
    run(async () => {
      if (!profile) return;
      const results = await api.copyExtension(profile.id, item.entry, targets);
      setSharing(null);
      setTargets([]);
      const done = results.filter((r) => r.result === "copiada").length;
      return `${item.name}: copiada para ${done} de ${results.length} perfis.`;
    });

  const toggleTarget = (id: string) =>
    setTargets((current) => (current.includes(id) ? current.filter((t) => t !== id) : [...current, id]));

  return (
    <section>
      <h3 className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-3">Extensões</h3>
      {profile?.status === "running" && (
        <p className="text-xs text-amber-400 mb-2">Vale na próxima vez que você abrir este perfil.</p>
      )}
      {profile && items.length === 0 && <p className="text-xs text-gray-500 mb-2">Nenhuma extensão neste perfil.</p>}
      <div className="space-y-2 mb-3">
        {items.map((item) => (
          <div key={item.entry} className="rounded-md bg-surface-3 px-3 py-2 text-xs">
            <div className="flex items-center gap-2">
              <span className="font-medium text-gray-200 truncate">{item.name}</span>
              {item.version && <span className="text-gray-400">{item.version}</span>}
              {item.newer_elsewhere && (
                <span className="rounded-full bg-accent/20 px-1.5 py-0.5 text-[10px] text-accent">
                  há {item.newer_elsewhere} em outro perfil
                </span>
              )}
            </div>
            {item.ext_id && <code className="block truncate text-[11px] text-gray-500">{item.ext_id}</code>}
            {item.missing && <p className="text-red-400">A pasta desta extensão não foi encontrada.</p>}
            {!item.managed && !item.missing && <p className="text-gray-500">Pasta fora do perfil (caminho antigo).</p>}
            {item.managed && (
              <p className="text-gray-400">
                {item.also_in.length > 0 ? `Também em: ${item.also_in.join(", ")}` : "Só neste perfil"}
              </p>
            )}
            <div className="mt-1.5 flex flex-wrap gap-2">
              {item.managed && (
                <button type="button" className="btn-secondary text-xs" disabled={busy} onClick={() => setSharing(sharing === item.entry ? null : item.entry)}>
                  Usar também em…
                </button>
              )}
              {item.managed && (
                <button type="button" className="btn-secondary text-xs" disabled={busy} onClick={() => pickFor(item.entry)}>
                  Atualizar…
                </button>
              )}
              <button type="button" className="btn-secondary text-xs" disabled={busy} onClick={() => remove(item)}>
                Tirar
              </button>
            </div>
            {sharing === item.entry && (
              <div className="mt-2 space-y-1">
                {others.length === 0 && <p className="text-gray-500">Não há outros perfis.</p>}
                {others.map((other) => (
                  <label key={other.id} className="flex items-center gap-2 text-gray-300">
                    <input type="checkbox" checked={targets.includes(other.id)} onChange={() => toggleTarget(other.id)} />
                    {other.name}
                  </label>
                ))}
                <button type="button" className="btn-secondary text-xs" disabled={busy || targets.length === 0} onClick={() => share(item)}>
                  Copiar para os marcados
                </button>
              </div>
            )}
          </div>
        ))}
      </div>
      {!profile && folders.length > 0 && (
        <div className="space-y-1.5 mb-3">
          {folders.map((folder) => (
            <div key={folder} className="flex items-center gap-2 rounded-md bg-surface-3 px-2 py-1.5">
              <code className="flex-1 truncate text-xs text-gray-300" title={folder}>{baseName(folder)}</code>
              <button type="button" aria-label={`Tirar ${baseName(folder)}`} className="hover:opacity-70" onClick={() => onCreateChange(copyFrom ?? null, folders.filter((f) => f !== folder))}>
                <X className="h-3 w-3" />
              </button>
            </div>
          ))}
        </div>
      )}
      {!profile && (
        <label className="block text-xs text-gray-400 mb-2">
          Copiar as extensões de…
          <select className="input mt-1 w-full" value={copyFrom ?? ""} onChange={(e) => onCreateChange(e.target.value || null, folders)}>
            <option value="">Não copiar</option>
            {others.map((other) => (
              <option key={other.id} value={other.id}>{other.name}</option>
            ))}
          </select>
        </label>
      )}
      <button type="button" className="btn-secondary text-xs" disabled={busy} onClick={() => pickFor("add")}>
        {profile ? "+ Adicionar pasta de extensão…" : "+ Adicionar pasta…"}
      </button>
      {typing && (
        <div className="mt-2 flex gap-2">
          <input className="input flex-1 font-mono" aria-label="Caminho da pasta" value={typedPath} onChange={(e) => setTypedPath(e.target.value)} placeholder="Caminho da pasta da extensão" />
          <button type="button" className="btn-secondary text-xs" onClick={submitTyped}>Usar esta pasta</button>
        </div>
      )}
      {notice && <p className="mt-2 text-xs text-green-400">{notice}</p>}
      {error && <p role="alert" className="mt-2 text-xs text-red-400">{error}</p>}
    </section>
  );
}
