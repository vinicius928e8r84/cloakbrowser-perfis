import { ModalDoPainel } from "./ModalDoPainel";
import { useConfirmacao } from "./useConfirmacao";
import { X } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "../lib/api";
import type { ExtensionAdded, ExtensionItem, Profile, ResultadoNoPerfil } from "../lib/api";
import { textoDaTrava } from "../lib/catalogoApi";
import { EscolhaDePerfisDaExtensao } from "./EscolhaDePerfisDaExtensao";
import { faltou, ResultadoDaExtensaoPorPerfil } from "./ResultadoDaExtensaoPorPerfil";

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

interface Lote {
  tipo: "add" | "update" | "copy";
  entry?: string;
  folder?: string;
}

interface UltimoLote {
  rotulo: string;
  resultados: ResultadoNoPerfil[];
  refazer: (ids: string[]) => Promise<ResultadoNoPerfil[]>;
}

const TITULO_DO_LOTE = {
  add: "Adicionar em quais perfis?",
  update: "Atualizar em quais perfis?",
  copy: "Usar também em quais perfis?",
};
const BOTAO_DO_LOTE = { add: "Adicionar em", update: "Atualizar em", copy: "Copiar para" };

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
  const [lote, setLote] = useState<Lote | null>(null);
  const [ultimo, setUltimo] = useState<UltimoLote | null>(null);
  const [verResultado, setVerResultado] = useState(false);
  const profileId = profile?.id;
  const soParaVer = Boolean(profile?.trava);
  const faltaram = ultimo ? ultimo.resultados.filter(faltou).length : 0;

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

  const loadProfiles = useCallback(
    () => api.listProfiles().then((all) => setOthers(all.filter((p) => p.id !== profileId))).catch(() => setOthers([])),
    [profileId],
  );

  useEffect(() => {
    loadProfiles();
  }, [loadProfiles]);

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
    setLote(target === "add" ? { tipo: "add", folder } : { tipo: "update", entry: target, folder });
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

  const { confirmar, dialogo } = useConfirmacao();
  const remove = async (item: ExtensionItem) => {
    const text = `Tirar ${item.name} deste perfil? A cópia dentro do perfil sai. O que a extensão guardou fica, e a pasta original não é tocada.`;
    if (!profile || !await confirmar("Tirar extensão?", text, "Tirar extensão")) return;
    run(async () => {
      await api.removeExtension(profile.id, item.entry);
      return `${item.name} saiu deste perfil.`;
    });
  };

  const aplicar = (ids: string[]) =>
    run(async () => {
      if (!profile || !lote) return;
      const refazer = (alvos: string[]) =>
        lote.tipo === "add"
          ? api.addExtensionToProfiles(lote.folder ?? "", alvos)
          : lote.tipo === "update"
            ? api.updateExtensionInProfiles(lote.entry ?? "", lote.folder ?? "", alvos)
            : api.copyExtension(profile.id, lote.entry ?? "", alvos);
      const resultados = await refazer(ids);
      const antes = items.find((item) => item.entry === lote.entry);
      const nova = resultados.find((r) => r.extensao)?.extensao;
      setLote(null);
      setUltimo({ rotulo: antes?.name ?? nova?.name ?? "Extensão", resultados, refazer });
      setVerResultado(true);
      await loadProfiles();
      if (!nova) return;
      if (lote.tipo === "add") return describeAdded(nova);
      return `${antes?.name ?? nova.name}: ${antes?.version} → ${nova.version}, mesmo ID ✓`;
    });

  const tentarDeNovo = () =>
    run(async () => {
      if (!ultimo) return;
      setVerResultado(true);
      const novos = new Map((await ultimo.refazer(ultimo.resultados.filter(faltou).map((r) => r.profile_id))).map((r) => [r.profile_id, r]));
      setUltimo({ ...ultimo, resultados: ultimo.resultados.map((r) => novos.get(r.profile_id) ?? r) });
      await loadProfiles();
    });

  const candidatos = (atual: Lote): Profile[] => {
    const ativos = others.filter((p) => !p.archived_at);
    const todos = profile ? [profile, ...ativos] : ativos;
    if (atual.tipo === "add") return todos;
    if (atual.tipo === "copy") return ativos;
    return todos.filter((p) => p.id === profile?.id || p.extension_paths?.includes(atual.entry ?? ""));
  };

  return (
    <section>
      {dialogo}
      <h3 className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-3">Extensões</h3>
      {profile?.status === "running" && (
        <p className="text-xs text-amber-400 mb-2">Vale na próxima vez que você abrir este perfil.</p>
      )}
      {soParaVer && profile?.trava && (
        <p className="text-xs text-amber-400 mb-2">
          🔒 {textoDaTrava(profile.trava)}: as extensões aparecem só para ver. Para mudar, espere o outro Mac fechar o perfil.
        </p>
      )}
      {faltaram > 0 && !verResultado && (
        <p role="status" className="mb-2 flex flex-wrap items-center gap-2 text-xs text-amber-400">
          🔒 {faltaram} {faltaram === 1 ? "perfil ficou" : "perfis ficaram"} sem a mudança de {ultimo?.rotulo}.
          <button type="button" className="btn-secondary text-xs" disabled={busy} onClick={tentarDeNovo}>
            Tentar de novo nos que faltaram
          </button>
        </p>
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
            {!soParaVer && (
              <div className="mt-1.5 flex flex-wrap gap-2">
                {item.managed && (
                  <button type="button" className="btn-secondary text-xs" disabled={busy} onClick={() => setLote(lote?.entry === item.entry && lote.tipo === "copy" ? null : { tipo: "copy", entry: item.entry })}>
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
      {profile && lote && (
        <ModalDoPainel title="Aplicar extensão" onClose={() => { if (!busy) setLote(null); }}>
        <div className="corpo-modal"><EscolhaDePerfisDaExtensao
          key={`${lote.tipo}:${lote.entry ?? ""}:${lote.folder ?? ""}`}
          titulo={TITULO_DO_LOTE[lote.tipo]}
          perfis={candidatos(lote)}
          marcadosNoInicio={lote.tipo === "copy" ? [] : lote.tipo === "add" ? [profile.id] : candidatos(lote).map((p) => p.id)}
          ocupado={busy}
          rotuloDoBotao={(n) => `${BOTAO_DO_LOTE[lote.tipo]} ${n} ${n === 1 ? "perfil" : "perfis"}`}
          onAplicar={aplicar}
          onCancelar={() => setLote(null)}
        /></div></ModalDoPainel>
      )}
      {profile && ultimo && verResultado && (
        <ModalDoPainel title="Resultado da extensão" onClose={() => { if (!busy) setVerResultado(false); }}>
        <div className="corpo-modal"><ResultadoDaExtensaoPorPerfil
          rotulo={ultimo.rotulo}
          resultados={ultimo.resultados}
          perfis={profile ? [profile, ...others] : others}
          ocupado={busy}
          onTentarDeNovo={tentarDeNovo}
          onFechar={() => setVerResultado(false)}
        /></div></ModalDoPainel>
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
