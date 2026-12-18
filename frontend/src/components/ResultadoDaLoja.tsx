import { ExternalLink, Loader2 } from "lucide-react";
import type { GeracaoLoja } from "../lib/api";

import type { Pendencia } from "../lib/pendenciasLoja";

export function ResultadoDaLoja({ result, pendencias, corrigir }: {
  result: GeracaoLoja; pendencias?: Pendencia[]; corrigir?: (item: Pendencia) => void;
}) {
  if (result.etapa === "idle") return null;
  return <section aria-label="Geração da loja" className="space-y-3 text-sm">
    <div role="status" className="flex items-center gap-2 font-medium">
      {result.etapa === "running" && <Loader2 className="size-4 animate-spin" aria-hidden="true" />}
      {result.fase} {result.marca && <span>· {result.marca}</span>}
    </div>
    {pendencias ? pendencias.length ? <div role="alert" className="space-y-2">
      <p className="text-red-400">Para publicar, preencha em Marketing: {pendencias.map(p => p.nome).join(", ")}.</p>
      <div className="flex flex-wrap gap-2">
        {pendencias.map(p => <button key={p.campo} type="button" className="btn-secondary" onClick={() => corrigir?.(p)}>
          Preencher {p.nome}
        </button>)}
      </div>
    </div> : <p role="status">Dados preenchidos. Clique em “Atualizar loja” e depois publique novamente.</p>
      : result.erro && <p role="alert" className="text-red-400">{result.erro}</p>}
    {result.tema_url && <a className="btn-secondary inline-flex items-center gap-2" href={result.tema_url}
      target="_blank" rel="noopener noreferrer"><ExternalLink size={16} /> Abrir tema na Shopify</a>}
  </section>;
}
