import { useEffect, useState } from "react";
import { Receipt } from "lucide-react";
import { request } from "../lib/api";

type Gasto = {
  provedor: string;
  chamadas: number;
  sem_valor: number;
  valor_usd: number;
};

const nomes: Record<string, string> = { openai: "OpenAI", claude: "Claude", deepseek: "DeepSeek", venice: "Venice AI" };
const moeda = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "USD" });

function formatar(valor: number) {
  return valor > 0 && valor < 0.01 ? `< ${moeda.format(0.01)}` : moeda.format(valor);
}

export function GastosDeApis() {
  const [gastos, setGastos] = useState<Gasto[]>();
  const [falhou, setFalhou] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    request<Gasto[]>("/api/faturamento/gastos-apis", { signal: controller.signal })
      .then(dados => {
        if (!Array.isArray(dados)) throw new Error("Resumo de gastos inválido.");
        if (!controller.signal.aborted) setGastos(dados);
      })
      .catch(() => {
        if (!controller.signal.aborted) setFalhou(true);
      });
    return () => controller.abort();
  }, []);

  const total = gastos?.reduce((soma, item) => soma + item.valor_usd, 0);
  const possuiValor = gastos?.some(item => item.chamadas > item.sem_valor);
  return <section className="bloco-painel space-y-4" aria-labelledby="titulo-gastos-apis">
    <div className="flex items-center gap-3">
      <span className="icone-tile" data-cor="1"><Receipt size={20} aria-hidden="true" /></span>
      <div>
        <h3 id="titulo-gastos-apis">Gastos com APIs</h3>
        <p className="text-sm text-[#697180]">Custos estimados de IA acumulados nesta conta</p>
      </div>
    </div>
    {falhou && <p role="status" className="text-sm text-[#697180]">Não foi possível carregar os gastos.</p>}
    {!falhou && !gastos && <p role="status" className="text-sm text-[#697180]">Carregando gastos…</p>}
    {gastos?.length === 0 && <p className="text-sm text-[#697180]">Nenhum uso de API registrado.</p>}
    {gastos && gastos.length > 0 && <>
      <div className="flex items-center justify-between gap-2">
        <span className="text-sm text-[#697180]">Total estimado</span>
        <strong className="text-lg tabular-nums">{possuiValor ? formatar(total ?? 0) : "Indisponível"}</strong>
      </div>
      <ul className="divide-y divide-surface-3 border-t border-surface-3">
        {gastos.map(item => <li key={item.provedor} className="flex items-center justify-between gap-2 py-2 text-sm">
          <div>
            <p className="font-medium">{nomes[item.provedor] ?? item.provedor}</p>
            <p className="text-xs text-[#697180]">
              {item.chamadas} {item.chamadas === 1 ? "chamada" : "chamadas"}
              {item.sem_valor > 0 && ` · ${item.sem_valor} sem custo informado`}
            </p>
          </div>
          <span className="shrink-0 tabular-nums">{item.sem_valor === item.chamadas ? "Indisponível" : formatar(item.valor_usd)}</span>
        </li>)}
      </ul>
    </>}
  </section>;
}
