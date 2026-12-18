import { ArrowUpRight, CircleAlert, Clock3, LoaderCircle } from "lucide-react";
import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { api, request, type GeracaoLoja } from "../lib/api";
import { aquecimentoApi, type EstadoDoAquecimento } from "../lib/aquecimentoApi";
import type { ItemDoLote } from "../lib/loteApi";
import { etapasCheckoutInfo, processoCheckoutInfo, type EstadoProcessos, type RegistroEtapa } from "../lib/processosDoPerfil";
import { ModalDoPainel } from "./ModalDoPainel";
import { HistoricoDaEtapa } from "./ProcessosDoPerfil";

const estados = {
  em_andamento: ["Em andamento", LoaderCircle], aguardando: ["Pendente", Clock3], erro: ["Erro", CircleAlert],
} as const;
type Estado = keyof typeof estados;
type Atividade = { nome: string; estado: Estado; destino: "loja" | "lote" | "aquecer" | "janela" | "etapa"; chave?: string; detalhe?: string };
type Registros = Record<string, RegistroEtapa>;
type Dados = { registros?: Registros; loja?: GeracaoLoja; aquecimento?: EstadoDoAquecimento; falha?: boolean };
const geracao = ["marca", "imagens", "tema", "produtos", "politicas", "moeda"];
const nomes: Record<string, string> = {
  idioma: "Idioma", mercado: "Mercado", moeda: "Moeda", dados: "Dados", verificar_email: "Verificar e-mail", app_online: "Loja online", disputas: "Disputas",
  digital_product: "Produto digital", dominio: "Domínio", email_pedido: "E-mail pedido", payments: "Pagamentos",
  paypal: "PayPal", email_marketing: "E-mail mkt.", criar_loja: "Criar conta",
};

function atividade({ registros = {}, loja, aquecimento }: Dados, lote?: ItemDoLote, automacao?: boolean) {
  const atividades: Atividade[] = [];
  const fase = aquecimento?.andamento?.fase ?? (lote?.estado === "aquecendo" ? lote.andamento?.fase : undefined);
  if (fase || lote?.estado === "aquecendo") {
    atividades.push({ nome: fase === "login_email" ? "Login e-mail" : "Aquecimento",
      estado: fase === "pausado" || fase === "login_email" ? "aguardando" : "em_andamento",
      destino: lote?.estado === "aquecendo" ? "lote" : "aquecer" });
  } else if (lote && lote.estado !== "contou") {
    atividades.push({ nome: "Aquecimento", destino: "lote", detalhe: lote.mensagem,
      estado: ["erro", "nao_contou"].includes(lote.estado) ? "erro" : "aguardando" });
  }
  const ultimo = aquecimento?.ultimo;
  if (!lote && !fase && ultimo?.contou === false && !ultimo.usado_a_mao && !ultimo.janela_fechada && !ultimo.mensagem.startsWith("Aquecimento parado")) {
    atividades.push({ nome: "Aquecimento", destino: "aquecer", estado: "erro", detalhe: ultimo.mensagem });
  }
  if (loja && ["running", "paused", "error"].includes(loja.etapa)) {
    const estado = loja.etapa === "error" ? "erro" : loja.etapa === "paused" || loja.fase === "Na fila" ? "aguardando" : "em_andamento";
    atividades.push({ nome: loja.publicando ? "Publicar loja" : "Criar loja", estado, destino: "loja", detalhe: loja.fase });
  }
  const etapas = etapasCheckoutInfo.filter(([id]) => registros[id] && registros[id].estado !== "concluido")
    .sort(([a], [b]) => (registros[b]?.atualizado_em ?? "").localeCompare(registros[a]?.atualizado_em ?? ""));
  for (const [id, titulo] of etapas) {
    const registro = registros[id]!;
    const detalhe = registro.logs?.at(-1)?.mensagem;
    if (registro.estado === "pendente" && !registro.logs?.length) continue;
    if (geracao.includes(id) && registro.origem === "api" && loja && (loja.etapa !== "idle" || detalhe?.startsWith("Na fila de"))) continue;
    const estado = registro.estado === "erro" || registro.estado === "em_andamento" ? registro.estado : "aguardando";
    atividades.push({ nome: nomes[id] ?? titulo, estado, destino: "etapa", chave: id, detalhe });
  }
  if (automacao && !fase && lote?.estado !== "aquecendo" && !atividades.some(a => a.destino === "etapa" && a.estado === "em_andamento")) {
    atividades.push({ nome: "Automação", estado: "em_andamento", destino: "janela" });
  }
  return atividades.find(a => a.estado === "em_andamento") ?? atividades.find(a => a.estado === "erro" && a.destino === "loja")
    ?? atividades.find(a => a.estado === "erro") ?? atividades[0];
}

function useAtividade(id: string, consultarLoja: boolean) {
  const [dados, definir] = useState<Dados>({});
  useEffect(() => {
    const controle = new AbortController();
    const { signal } = controle;
    let timer: number;
    let consultando = false;
    let ultimaConsulta = "";
    let finalizada: GeracaoLoja | undefined;
    async function atualizar() {
      if (document.hidden || signal.aborted || consultando) return;
      consultando = true;
      const [processos, aquecimento] = await Promise.allSettled([
        request<EstadoProcessos>(`/api/profiles/${encodeURIComponent(id)}/processos`, { signal, cache: "no-store" }),
        aquecimentoApi.ler(id, signal),
      ]);
      if (signal.aborted) return;
      const registros = processos.status === "fulfilled" ? processos.value?.[processoCheckoutInfo] ?? {} : undefined;
      let loja: GeracaoLoja | undefined;
      if (consultarLoja && geracao.some(c => {
        const r = registros?.[c];
        return r?.origem === "api" && r.estado !== "concluido" && (r.estado !== "pendente" || r.logs?.length);
      })) {
        const versao = geracao.map(c => registros?.[c]?.atualizado_em).join("|");
        loja = versao === ultimaConsulta && finalizada ? finalizada : await api.statusGeracaoLoja(id, signal).catch(() => undefined);
        ultimaConsulta = versao;
        finalizada = loja?.etapa === "ready" ? loja : undefined;
      } else finalizada = undefined;
      if (signal.aborted) return;
      definir({ registros, loja, aquecimento: aquecimento.status === "fulfilled" ? aquecimento.value : undefined,
        falha: !registros || aquecimento.status === "rejected" });
      consultando = false;
      timer = window.setTimeout(atualizar, 5000);
    }
    function visibilidade() {
      window.clearTimeout(timer);
      if (!document.hidden) void atualizar();
    }
    void atualizar();
    document.addEventListener("visibilitychange", visibilidade);
    return () => {
      controle.abort();
      window.clearTimeout(timer);
      document.removeEventListener("visibilitychange", visibilidade);
    };
  }, [id, consultarLoja]);
  return dados;
}

type Props = {
  id: string; nome: string; lote?: ItemDoLote; automacao: boolean; loja?: () => void;
  aquecer?: () => void; janela?: () => void; abrirLote?: () => void;
};

export function ProcessoNaLista({ id, nome, lote, automacao, loja, aquecer, janela, abrirLote }: Props) {
  const dados = useAtividade(id, !!loja);
  const [aberta, abrir] = useState<string>();
  const atual = atividade(dados, lote, automacao);
  const [estado, Icone] = estados[atual?.estado ?? "aguardando"];
  const acao = atual && { loja, aquecer, janela, lote: abrirLote ?? aquecer, etapa: () => abrir(atual.chave) }[atual.destino];
  return <>
    {atual ? <button type="button" disabled={!acao} onClick={acao} data-estado={atual.estado}
      aria-label={`${atual.nome} · ${estado} · ${nome}`} title={`${atual.nome} · ${estado}${atual.detalhe ? ` — ${atual.detalhe}` : ""}`}
      className="status-etapa inline-flex max-w-full items-center gap-1 rounded-md py-1 enabled:hover:underline">
      <Icone size={14} aria-hidden="true" className={atual.estado === "em_andamento" ? "shrink-0 motion-safe:animate-spin" : "shrink-0"} />
      <span className="truncate !whitespace-nowrap">{atual.nome}</span>{acao && <ArrowUpRight size={14} className="shrink-0" aria-hidden="true" />}
    </button> : <span className="text-(--ui-auxiliar)" title={dados.falha ? "Não foi possível consultar todos os processos" : "Sem processo ativo"}>—</span>}
    {aberta && createPortal(<ModalDoPainel title={`${nome} · ${etapasCheckoutInfo.find(([id]) => id === aberta)?.[1]}`} onClose={() => abrir(undefined)}>
      <HistoricoDaEtapa registro={dados.registros?.[aberta]} />
    </ModalDoPainel>, document.body)}
  </>;
}
