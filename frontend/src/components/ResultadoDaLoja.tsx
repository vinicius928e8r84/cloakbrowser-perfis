import { Download, ExternalLink, Loader2 } from "lucide-react";
import { type GeracaoLoja, urlGeracaoLoja } from "../lib/api";

export function ResultadoDaLoja({ profileId, result }: { profileId: string; result: GeracaoLoja }) {
  if (result.etapa === "idle") return null;
  return (
    <section aria-label="Geração da loja" className="space-y-3 rounded-lg border border-slate-700/70 p-3 text-sm">
      <div role="status" className="flex items-center gap-2 font-medium">
        {result.etapa === "running" && <Loader2 className="size-4 animate-spin" aria-hidden="true" />}
        {result.fase}
        {result.marca && <span className="text-teal-200">· {result.marca}</span>}
      </div>
      {result.erro && <p role="alert" className="text-red-300">{result.erro}</p>}
      {result.pacote && (
        <>
          <div className="flex flex-wrap gap-2">
            <a className="btn-secondary inline-flex items-center gap-2" href={urlGeracaoLoja(profileId, "/pacote")}>
              <Download className="size-4" /> Baixar pacote da loja
            </a>
            {result.tema_url && <a className="btn-secondary inline-flex items-center gap-2" href={result.tema_url}
              target="_blank" rel="noopener noreferrer"><ExternalLink className="size-4" /> Prévia na Shopify</a>}
          </div>
          {result.produtos && result.produtos.length > 0 && (
            <details className="ui-expansivel">
              <summary>PDFs dos produtos ({result.produtos.length})</summary>
              <ul className="lista-de-resultados">
                {result.produtos.map(({ handle, titulo }) => (
                  <li key={handle}>
                    <a className="flex min-h-(--ui-altura-linha) items-center justify-between gap-2 text-teal-200 hover:underline" href={urlGeracaoLoja(profileId, `/pdfs/${encodeURIComponent(handle)}`)}>
                      {titulo}<Download size={16} className="shrink-0" aria-hidden="true" />
                    </a>
                  </li>
                ))}
              </ul>
            </details>
          )}
          {result.shopify === "sem_conexao" && (
            <p className="text-slate-300">Para enviar à Shopify, preencha Logins → Shopify → Aplicativos → API online e clique em Gerar loja.</p>
          )}
          {(result.shopify === "pronto" || result.shopify === "rascunhos") && (
            <p className="text-slate-300">Vincule os PDFs no app Digital Products e teste o e-mail de entrega antes de ativar as vendas.</p>
          )}
        </>
      )}
    </section>
  );
}
