import { Flame, Minus, Play, Plus, Timer } from "lucide-react";
import { useState } from "react";
import type { Profile } from "../lib/api";
import { ModalDoPainel } from "./ModalDoPainel";
import { UrlsDoAquecimento } from "./UrlsDoAquecimento";

const durationNumber = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 2 });

function formatDuration(seconds: number) {
  if (seconds >= 3600) return `${durationNumber.format(seconds / 3600)} h`;
  if (seconds >= 60) return `${durationNumber.format(seconds / 60)} min`;
  return `${seconds} s`;
}

export function ProfileWarmupDialog({ batch, setBatch, hidden, selectedProfiles, iniciar, onStarted }: {
  batch: boolean;
  setBatch: (open: boolean) => void;
  hidden: boolean;
  selectedProfiles: Profile[];
  iniciar?: (ids: string[]) => Promise<void>;
  onStarted: () => void;
}) {
  const [startingBatch, setStartingBatch] = useState(false);
  const [batchError, setBatchError] = useState("");
  const [urlTotal, setUrlTotal] = useState(7);
  const [depth, setDepth] = useState(1);
  const [secondsPerUrl, setSecondsPerUrl] = useState(3);
  const [defaultUrls, setDefaultUrls] = useState(true);
  const [availableUrls, setAvailableUrls] = useState<number | null>(null);
  const maxUrls = defaultUrls && availableUrls !== null ? Math.min(999, availableUrls) : 999;
  const shownUrlTotal = Math.min(urlTotal, maxUrls);
  const estimatedSeconds = shownUrlTotal * depth * secondsPerUrl;
  async function startBatch() {
    if (!iniciar || !selectedProfiles.length || startingBatch) return;
    setStartingBatch(true);
    setBatchError("");
    try {
      await iniciar(selectedProfiles.map(({ id }) => id));
      onStarted();
      setBatch(false);
    } catch (error) {
      setBatchError(error instanceof Error ? error.message : "Não consegui iniciar o aquecimento.");
    } finally {
      setStartingBatch(false);
    }
  }

  return <>
          {!hidden && iniciar && (
            <button type="button" className="btn-secondary flex h-10 items-center gap-2 rounded-lg"
              aria-haspopup="dialog" disabled={!selectedProfiles.length} onClick={() => { setBatchError(""); setBatch(true); }}>
              <Flame size={16} /> Aquecer
            </button>
          )}
      {!hidden && batch && selectedProfiles.length > 0 && (
        <ModalDoPainel title="Aquecimento de sessão" onClose={() => { if (!startingBatch) setBatch(false); }} wide>
          <div className="space-y-4 bg-[#101827] p-5">
            <label className="flex items-center gap-2 text-sm text-slate-200">
              <input type="checkbox" defaultChecked />
              Configurar e-mail
            </label>
            <div className="flex flex-wrap items-end gap-4">
              {([
                ["Total de URLs", shownUrlTotal, setUrlTotal, maxUrls],
                ["Profundidade", depth, setDepth, 999],
                ["Tempo por URL (s)", secondsPerUrl, setSecondsPerUrl, 999],
              ] as const).map(([label, value, setValue, max]) => (
                <div key={label} className="grid gap-1 text-sm font-medium text-slate-200">
                  <span>{label}</span>
                  <div className="flex h-9 items-stretch overflow-hidden rounded-lg border border-slate-700 bg-slate-950/50">
                    <button type="button" aria-label={`Diminuir ${label}`} disabled={value <= 1}
                      onClick={() => setValue(value - 1)} className="grid w-8 place-items-center hover:bg-slate-800 disabled:opacity-35"><Minus size={15} /></button>
                    <input type="number" aria-label={label} min={max ? 1 : 0} max={max} step={1} value={value} disabled={!max}
                      className="w-12 appearance-none border-x border-slate-700 bg-transparent text-center tabular-nums focus-visible:outline focus-visible:outline-teal-300 [&::-webkit-inner-spin-button]:appearance-none [&::-webkit-outer-spin-button]:appearance-none"
                      onChange={(event) => setValue(Math.min(max, Math.max(1, Math.trunc(event.target.valueAsNumber || 1))))} />
                    <button type="button" aria-label={`Aumentar ${label}`} disabled={value >= max}
                      onClick={() => setValue(value + 1)} className="grid w-8 place-items-center hover:bg-slate-800 disabled:opacity-35"><Plus size={15} /></button>
                  </div>
                </div>
              ))}
              <label className="flex h-9 items-center gap-2 text-sm text-slate-200">
                <input type="checkbox" checked={defaultUrls} onChange={(event) => setDefaultUrls(event.target.checked)} />
                URLs padrão
              </label>
              <output aria-label="Tempo estimado" aria-live="polite" className="flex h-9 items-center gap-2 rounded-lg border border-teal-800/70 bg-teal-950/35 px-3 text-sm font-semibold tabular-nums text-teal-200">
                <Timer size={17} aria-hidden="true" /> {formatDuration(estimatedSeconds)}
              </output>
            </div>
            {defaultUrls && <UrlsDoAquecimento total={shownUrlTotal} onAvailable={setAvailableUrls} />}
            <p className="text-xs text-slate-400">O sistema sorteia os destinos no início. O lote usa as configurações de aquecimento atuais.</p>
            {batchError && <p role="alert" className="text-sm text-red-300">{batchError}</p>}
            <div className="flex justify-end gap-2 border-t border-slate-700 pt-4">
              <button type="button" className="btn-secondary" disabled={startingBatch} onClick={() => setBatch(false)}>Cancelar</button>
              <button type="button" className="btn-primary flex items-center gap-2" disabled={startingBatch} onClick={() => void startBatch()}>
                <Play size={15} /> {startingBatch ? "Iniciando…" : "Começar"}
              </button>
            </div>
          </div>
        </ModalDoPainel>
      )}
  </>;
}
