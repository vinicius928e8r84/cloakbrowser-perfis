import { useEffect, useState } from "react";
import { Globe } from "lucide-react";
import { ModalDoPainel } from "./ModalDoPainel";
import { request } from "../lib/api";

export function UrlsDoAquecimento({ total, onAvailable, resumido }: { resumido?: boolean; total: number; onAvailable: (count: number) => void }) {
  const [aberto, abrir] = useState(false);
  const [urls, setUrls] = useState<string[] | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    let active = true;
    request<{ urls: string[] }>("/api/aquecimento/listas/urls-padrao")
      .then(({ urls: items }) => {
        if (!active) return;
        setUrls(items);
        onAvailable(items.length);
      })
      .catch(() => { if (active) setError(true); });
    return () => { active = false; };
  }, [onAvailable]);

  const conteudo = (
    <section aria-label="URLs padrão disponíveis" className="rounded-xl border border-slate-700/80 bg-slate-950/50">
      <h3 className="border-b border-slate-700/80 px-4 py-3 text-sm font-medium text-slate-200">URLs padrão disponíveis</h3>
      {urls?.length ? (
        <ol className="max-h-64 list-decimal space-y-2 overflow-y-auto break-all py-3 pl-11 pr-4 font-mono text-sm text-slate-300 marker:text-slate-500">
          {urls.slice(0, total).map((url, index) => <li key={`${index}:${url}`} className="pl-2">{url}</li>)}
        </ol>
      ) : (
        <p role="status" className="px-4 py-3 text-sm text-slate-400">
          {error ? "Não foi possível carregar as URLs." : urls ? "Nenhuma URL disponível." : "Carregando URLs…"}
        </p>
      )}
    </section>
  );
  if (!resumido) return conteudo;
  return <div className="linha-painel justify-between">
    <span>{error ? "Endereços indisponíveis" : total + " endereços"}</span>
    <button type="button" className="btn-secondary" onClick={() => abrir(true)}>Ver URLs</button>
    {aberto && <ModalDoPainel title="Endereços disponíveis" onClose={() => abrir(false)}>
      <div className="corpo-modal">
        {urls?.length ? urls.slice(0, total).map((url, index) =>
          <div key={index} className="linha-painel min-h-[67px]">
            <span className="icone-tile"><Globe size={18} /></span>
            <span className="flex-1 break-all">{url}</span>
            <span className="rounded bg-green-50 px-2 py-1 text-xs text-green-700">Disponível</span>
          </div>) : conteudo}
      </div>
      <footer className="rodape-modal"><button className="btn-primary" type="button" onClick={() => abrir(false)}>Voltar</button></footer>
    </ModalDoPainel>}
  </div>;
}
