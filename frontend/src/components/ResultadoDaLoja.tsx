import { ExternalLink, Loader2 } from "lucide-react";
import type { GeracaoLoja } from "../lib/api";

export function ResultadoDaLoja({ result }: { result: GeracaoLoja }) {
  if (result.etapa === "idle") return null;
  return <section aria-label="Geração da loja" className="space-y-3 text-sm">
    <div role="status" className="flex items-center gap-2 font-medium">
      {result.etapa === "running" && <Loader2 className="size-4 animate-spin" aria-hidden="true" />}
      {result.fase} {result.marca && <span>· {result.marca}</span>}
    </div>
    {result.erro && <p role="alert" className="text-red-400">{result.erro}</p>}
    {result.tema_url && <a className="btn-secondary inline-flex items-center gap-2" href={result.tema_url}
      target="_blank" rel="noopener noreferrer"><ExternalLink size={16} /> Abrir tema na Shopify</a>}
  </section>;
}
