import { useState } from "react";
import { Activity, AlertTriangle, Clock3, RefreshCw, Square } from "lucide-react";
import { ModalDoPainel } from "./ModalDoPainel";
import { tema } from "../lib/temaClocap";
import { alertaDeRede, amostraAtual, type Leitura, type TestePontual } from "../lib/saudeConexao";
import type { useSaudeConexao } from "../hooks/useSaudeConexao";

const eventos = { inicio: "Início", ok: "Mesmo IP", falha: "Falha", retorno: "Retorno", troca: "Mudou o IP" };
const hora = (t: number) => new Date(t).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "medium" });
const ms = (tempo?: number | null) => tempo == null ? "—" : tempo + " ms";

function quantidade(n: number, nome: string) {
  return n + " " + nome + (n === 1 ? "" : "s");
}

function duracao(min: number) {
  const horas = Math.floor(min / 60);
  return horas ? horas + " h" + (min % 60 ? " " + (min % 60) + " min" : "") : min + " min";
}

function Dado({ titulo, valor }: { titulo: string; valor: string | number }) {
  return <div className="min-w-0">
    <dt className="text-xs text-[#717885]">{titulo}</dt>
    <dd className="mt-1 break-words text-sm font-semibold tabular-nums">{valor}</dd>
  </div>;
}

function ResultadoAba({ aba }: { aba: Leitura }) {
  const diferente = aba.webrtc.some(ip => !aba.ips.includes(ip));
  return <>
    <dl className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
      <Dado titulo="IP da página" valor={aba.ips.join(", ")} />
      <Dado titulo="WebRTC" valor={aba.webrtc.join(", ") || "Sem leitura"} />
      <Dado titulo="Servidores DNS" valor={aba.dns ?? "Sem leitura"} />
      <Dado titulo="IPv6" valor={{ indisponivel: "Inacessível", presente: "Presente", pendente: "Sem leitura" }[aba.ipv6]} />
    </dl>
    {aba.resolvedores.length > 0 && <details className="ui-expansivel ui-discreta mt-2 text-xs">
      <summary>Endereços DNS observados (até 30)</summary>
      <p className="mt-1 break-words">{aba.resolvedores.join(", ")}</p>
    </details>}
    <p className="mt-2 text-xs text-[#717885]">Leitura de {hora(aba.quando)}. {diferente
      ? "WebRTC e página mostram IPs diferentes. Confira novamente após recarregar."
      : "A quantidade de servidores, por si só, não confirma a rota do DNS."}</p>
  </>;
}

type Props = {
  nome: string;
  tipo: string;
  resultado?: TestePontual;
  testar: () => void;
  testando: boolean;
  monitor: ReturnType<typeof useSaudeConexao>;
  editar: boolean;
  fechar: () => void;
};

export function SaudeDaConexao({ nome, tipo, resultado, testar, testando, monitor, editar, fechar }: Props) {
  const [minutos, escolher] = useState(15);
  const { dados, ocupado, executar, erro, rodando } = monitor;
  const alerta = alertaDeRede(dados);
  const local = [resultado?.city, resultado?.region, resultado?.country].filter(Boolean).join(" · ");
  const atual = dados?.historico[0];
  const recente = amostraAtual(dados, resultado);
  const ok = recente ? Boolean(recente.ip) : resultado?.ok;
  const estado = testando ? "Testando…" : ok == null ? "Sem medição" : ok ? "Conectada" : "Falha na conexão";
  return <ModalDoPainel title="Saúde da conexão" tamanho="amplo" onClose={fechar}>
    <div className="corpo-modal space-y-5 text-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex min-w-0 items-center gap-3">
          <span className="icone-tile shrink-0" data-cor={testando || ok == null ? 0 : ok ? 2 : 4}><Activity size={19} /></span>
          <div className="min-w-0"><h3 className="truncate font-semibold">{nome}</h3>
            <p className="text-xs text-[#717885]">{tipo}{local && " · " + local}</p></div>
        </div>
        <span role="status" className="font-medium">{estado}</span>
      </div>
      <dl className={`${tema.cartao} grid grid-cols-2 gap-4 p-4 sm:grid-cols-4`}>
        <Dado titulo="IP do teste pontual" valor={testando ? "…" : resultado?.ip || "Indisponível"} />
        <Dado titulo="Tempo de resposta" valor={testando ? "…" : ms(resultado?.latency_ms)} />
        <Dado titulo="IP inicial do monitor" valor={dados?.inicial || "—"} />
        <Dado titulo="Última amostra" valor={atual?.ip || (atual ? "Falha" : "—")} />
      </dl>
      {alerta && <p role="alert" className="flex items-center gap-2 rounded-xl border border-amber-500/40 bg-amber-400/10 px-3 py-2">
        <AlertTriangle size={16} />{alerta} · Confira o histórico e a leitura da aba.
      </p>}
      {!rodando ? <p className={tema.secundario}>Abra o perfil para acompanhar a sessão e consultar o IPLeak.</p> : <>
        {tipo !== "Direta" && <section className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="flex items-center gap-2 font-semibold"><Clock3 size={16}/>Monitor da proxy</h3>
            {editar && <div className="flex items-center gap-2">
              {!dados?.ativo && <select className={tema.campo} aria-label="Duração do monitor" value={minutos}
                onChange={e => escolher(Number(e.target.value))} disabled={ocupado}>
                <option value={15}>15 min</option><option value={60}>1 hora</option>
                <option value={360}>6 horas</option><option value={1440}>24 horas</option>
              </select>}
              <button type="button" className={tema.botaoSecundario + " whitespace-nowrap"} disabled={ocupado || !dados}
                onClick={() => void executar(dados?.ativo ? { acao: "parar" } : { acao: "iniciar", minutos })}>
                {dados?.ativo ? <><Square size={13}/>Parar</> : dados?.minutos ? "Nova medição" : "Iniciar"}
              </button>
            </div>}
          </div>
          <p className="text-xs leading-5 text-[#717885]">Uma medição por minuto pela proxy da sessão, mesmo com o painel fechado. Usa serviços externos e consome tráfego. O histórico fica na memória até fechar o perfil ou iniciar outra medição.</p>
          {dados && dados.minutos > 0 && <>
            <p role="status" className="text-sm tabular-nums">
              {dados.ativo ? "Em andamento" : "Encerrado"} · {duracao(Math.floor(dados.segundos / 60))} de {duracao(dados.minutos)} · {quantidade(dados.amostras, "amostra")} · {quantidade(dados.trocas, "troca")} · {quantidade(dados.falhas, "falha")} · {quantidade(dados.lacunas, "lacuna")}
            </p>
            <div className="max-h-40 overflow-auto rounded-xl border border-[#e4e7ed]">
              <table className="w-full text-left tabular-nums">
                <caption className="sr-only">Últimas 30 medições da sessão</caption>
                <thead className="sticky top-0 bg-[#f6f7fa]"><tr>{["Data e hora", "Saída", "Resposta", "Evento"].map(t => <th scope="col" key={t} className={t === "Resposta" ? "p-2 text-right" : "p-2"}>{t}</th>)}</tr></thead>
                <tbody>{dados.historico.map(a => <tr key={a.quando} className="border-t border-[#eaecf0]">
                  <td className="p-2">{hora(a.quando)}</td><td className="p-2">{a.ip || "—"}</td>
                  <td className="whitespace-nowrap p-2 text-right">{ms(a.ms)}</td><td className="p-2">{eventos[a.evento]}</td>
                </tr>)}</tbody>
              </table>
            </div>
          </>}
        </section>}
        <section className="border-t border-[#e4e7ed] pt-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div><h3 className="font-semibold">Leitura do navegador</h3>
              <p className="mt-1 text-xs text-[#717885]">Recarregue ipleak.net neste perfil antes de ler a aba.</p></div>
            {editar && <button className={tema.botaoSecundario} disabled={ocupado} onClick={() => void executar({ acao: "ler" })}>Ler IPLeak</button>}
          </div>
          {dados?.leitura && <ResultadoAba aba={dados.leitura} />}
        </section>
        {erro && <p role="alert">{erro}</p>}
      </>}
    </div>
    <footer className="rodape-modal">
      <button type="button" className={tema.botaoSecundario} disabled={testando} onClick={testar}><RefreshCw size={15} />Testar de novo</button>
      <button type="button" className={tema.botaoPrimario} onClick={fechar}>Concluir</button>
    </footer>
  </ModalDoPainel>;
}
