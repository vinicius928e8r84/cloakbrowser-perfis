import { ChevronDown, Flame, Minus, Play, Plus, Timer } from "lucide-react";
import { loteApi } from "../lib/loteApi";
import { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import type { Profile } from "../lib/api";
import { ModalDoPainel } from "./ModalDoPainel";
import { UrlsDoAquecimento } from "./UrlsDoAquecimento";

const durationNumber = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 2 });

const niveis = [
  { nome: "fraco", urls: 7, segundos: 3, profundidade: 1 },
  { nome: "médio", urls: 10, segundos: 5, profundidade: 2 },
  { nome: "forte", urls: 15, segundos: 8, profundidade: 3 },
] as const;

function formatDuration(seconds: number) {
  if (seconds >= 3600) return `${durationNumber.format(seconds / 3600)} h`;
  if (seconds >= 60) return `${durationNumber.format(seconds / 60)} min`;
  return `${seconds} s`;
}

function NomesDosPerfis({ perfis }: { perfis: Profile[] }) {
  const [expandido, setExpandido] = useState(false);
  const [temMais, setTemMais] = useState(false);
  const lista = useRef<HTMLDivElement>(null);
  const id = useId();

  useLayoutEffect(() => {
    const elemento = lista.current;
    if (!elemento) return;
    const medir = () => {
      const primeiro = elemento.firstElementChild;
      const ultimo = elemento.lastElementChild;
      const variasLinhas = primeiro && ultimo && ultimo.getBoundingClientRect().top > primeiro.getBoundingClientRect().top;
      const nomeLongo = Array.from(elemento.querySelectorAll("span > span")).some(
        nome => nome.scrollWidth > nome.clientWidth
      );
      setTemMais(Boolean(variasLinhas || nomeLongo));
    };
    medir();
    if (typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(medir);
    observer.observe(elemento);
    return () => observer.disconnect();
  }, [perfis, expandido]);

  return <div className="grid grid-cols-[minmax(0,1fr)_24px] items-start gap-2">
    <div className={expandido ? "" : "max-h-6 overflow-hidden"}>
      <div ref={lista} id={id} className="flex flex-wrap items-start gap-2" aria-label="Perfis selecionados">
        {perfis.map(perfil => <span key={perfil.id} className="etiqueta-painel">
          <span className={expandido ? "break-all" : "truncate"}>{perfil.name}</span>
        </span>)}
      </div>
    </div>
    {(temMais || expandido) && <button type="button" aria-expanded={expandido} aria-controls={id}
      aria-label={expandido ? "Recolher lista de perfis" : "Mostrar todos os perfis"}
      className="grid h-6 w-6 place-items-center rounded-md text-[#414856] hover:bg-[#eff1f5]"
      onClick={() => setExpandido(!expandido)}>
      <ChevronDown size={16} className={expandido ? "rotate-180" : ""} />
    </button>}
  </div>;
}

export function ProfileWarmupDialog({ batch, setBatch, hidden, selectedProfiles, iniciar, onStarted }: {
  batch: boolean;
  setBatch: (open: boolean) => void;
  hidden: boolean;
  selectedProfiles: Profile[];
  iniciar?: import("../lib/loteApi").IniciarLote;
  onStarted: () => void;
}) {
  const [startingBatch, setStartingBatch] = useState(false);
  const [batchError, setBatchError] = useState("");
  const [nivel, setNivel] = useState<typeof niveis[number] | null>(niveis[2]);
  const [urlsManuais, setUrlTotal] = useState(7);
  const [profundidadeManual, setDepth] = useState(1);
  const [segundosManuais, setSecondsPerUrl] = useState(3);
  const selecao = batch && !hidden ? JSON.stringify(selectedProfiles.map(p => p.id).sort()) : "";
  const [consulta, definirConsulta] = useState<{ selecao: string; usarEmail: boolean } | null>(null);
  const usarEmail = consulta?.selecao === selecao && consulta.usarEmail;
  const consultando = consulta?.selecao !== selecao;
  useEffect(() => {
    definirConsulta(null);
    if (!selecao) return;
    const controlador = new AbortController();
    loteApi.contas(JSON.parse(selecao), controlador.signal).then(resposta => {
      if (!controlador.signal.aborted) definirConsulta({ selecao, usarEmail: resposta.perfis.length > 0 });
    }).catch(() => {
      if (controlador.signal.aborted) return;
      definirConsulta({ selecao, usarEmail: false });
      setBatchError("Não consegui consultar as contas cadastradas. Você pode escolher a opção de e-mail manualmente.");
    });
    return () => controlador.abort();
  }, [selecao]);
  const [defaultUrls, setDefaultUrls] = useState(true);
  const [availableUrls, setAvailableUrls] = useState<number | null>(null);
  const maxUrls = defaultUrls && availableUrls !== null ? Math.min(999, availableUrls) : 999;
  const shownUrlTotal = Math.min(nivel?.urls ?? urlsManuais, maxUrls);
  const depth = nivel?.profundidade ?? profundidadeManual;
  const secondsPerUrl = nivel?.segundos ?? segundosManuais;
  const estimatedSeconds = shownUrlTotal * depth * secondsPerUrl;
  async function startBatch() {
    if (!iniciar || !selectedProfiles.length || startingBatch) return;
    setStartingBatch(true);
    setBatchError("");
    try {
      await iniciar(selectedProfiles.map(({ id }) => id), {
        total_urls: shownUrlTotal, profundidade: depth, segundos_por_url: secondsPerUrl,
        urls_padrao: defaultUrls, usar_email: usarEmail,
      });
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
            <NomesDosPerfis perfis={selectedProfiles} />
            <label className="flex items-center gap-2 text-sm text-slate-200">
              <input type="checkbox" checked={usarEmail} disabled={consultando} onChange={e => definirConsulta({ selecao, usarEmail: e.target.checked })} />
              Entrar no e-mail cadastrado e preenchê-lo nos sites
            </label>
            <label className="flex items-center gap-2 text-sm text-slate-200">
              <input type="checkbox" checked={defaultUrls} onChange={(event) => setDefaultUrls(event.target.checked)} />
              URLs padrão
            </label>
            <details className="group rounded-xl border border-[#e4e7ed] bg-white text-sm">
              <summary className="flex cursor-pointer list-none items-center gap-3 rounded-xl px-4 py-3 font-semibold text-[#414856] hover:bg-[#eff1f5] [&::-webkit-details-marker]:hidden">
                Intensidade do aquecimento
                <span className="ml-auto text-xs font-medium capitalize text-[#687080]">{nivel?.nome ?? "Manual"}</span>
                <ChevronDown size={16} aria-hidden="true" className="transition-transform group-open:rotate-180" />
              </summary>
              <div className="px-4 pb-4">
                <div className="segmentos flex-wrap" role="group" aria-label="Intensidade do aquecimento">
                  {[...niveis, null].map(opcao => (
                    <button key={opcao?.nome ?? "manual"} type="button" aria-pressed={nivel === opcao}
                      className="flex-1 capitalize" onClick={() => setNivel(opcao)}>
                      {opcao?.nome ?? "Manual"}
                    </button>
                  ))}
                </div>
              </div>
              {!nivel && (
                <div className="controles-aquecimento flex flex-wrap items-end gap-4 px-3 pb-3">
                  {([
                    ["Total de URLs", shownUrlTotal, setUrlTotal, maxUrls],
                    ["Profundidade", depth, setDepth, 3],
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
                </div>
              )}
            </details>
              <output aria-label="Tempo estimado" aria-live="polite" className="flex w-fit items-center gap-2 text-sm font-medium tabular-nums text-[#687080]">
                <Timer size={16} aria-hidden="true" /> Tempo estimado · {formatDuration(estimatedSeconds)}
              </output>
            {defaultUrls && <UrlsDoAquecimento resumido total={shownUrlTotal} onAvailable={setAvailableUrls} />}
            <p className="text-xs text-slate-400">{defaultUrls ? "Usa os endereços da lista exibida." : "Usa até o total indicado, conforme a lista do país ou a lista geral."} Tempo estimado por perfil, sem contar o carregamento. Não envia e-mails.</p>
            {batchError && <p role="alert" className="text-sm text-red-300">{batchError}</p>}
            <div className="flex justify-end gap-2 border-t border-slate-700 pt-4">
              <button type="button" className="btn-secondary" disabled={startingBatch} onClick={() => setBatch(false)}>Cancelar</button>
              <button type="button" className="btn-primary flex items-center gap-2" disabled={consultando || startingBatch || !shownUrlTotal || (defaultUrls && availableUrls === null)} onClick={() => void startBatch()}>
                <Play size={15} /> {startingBatch ? "Iniciando…" : "Começar"}
              </button>
            </div>
          </div>
        </ModalDoPainel>
      )}
  </>;
}
