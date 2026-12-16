import { useEffect, useRef, useState } from "react";
import {
  ArrowRight,
  CloudCheck,
  CloudOff,
  HardDrive,
  History,
  MonitorSmartphone,
  Laptop,
  RefreshCw,
  CircleCheck,
  ArrowDownToLine,
} from "lucide-react";
import { tema } from "../src/lib/temaClocap";
import { request } from "../src/lib/api";
import { ModalDoPainel } from "../src/components/ModalDoPainel";

import { Compartilhamento as Software, type CompartilhamentoProps } from "../src/components/Compartilhamento";
import { ServidorHttps } from "../src/components/ServidorHttps";
import { Administracao, type Infra } from "./Administracao";
import "./compartilhamento.css";

type Sessao = { id: string; atual: boolean; criado_em: string; expira_em: string };
type Conta = { conta: string; papel: "admin" | "fundador"; usado: number; limite: number; versoes: number };
type Dados = { conta: Conta; sessoes: Sessao[] | null; servidor: Infra | null };
const hora = () => new Date().toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });

export function Compartilhamento(props: CompartilhamentoProps) {
  if (props.demonstracao || !props.permiteTailscale) return <Software {...props} simularAtualizacao />;
  return <PreviaDoCompartilhamento esteMac={props.esteMac} armazenamento={props.armazenamento} />;
}

function PreviaDoCompartilhamento({ esteMac, armazenamento }: Pick<CompartilhamentoProps, "esteMac" | "armazenamento">) {
  const [dados, definir] = useState<Dados | null>(null);
  const [erro, avisar] = useState(false);
  const [tentativa, repetir] = useState(0);
  useEffect(() => {
    let controlador: AbortController | undefined;
    async function ler() {
      controlador?.abort();
      controlador = new AbortController();
      const opcoes = { cache: "no-store" as const, signal: controlador.signal };
      try {
        const conta = await request<Conta>("/api/previa/conta", opcoes);
        if (opcoes.signal.aborted) return;
        if (conta.papel !== "admin" && conta.papel !== "fundador") throw new Error();
        definir((anterior) =>
          anterior?.conta.conta === conta.conta && anterior.conta.papel === conta.papel ? anterior : null,
        );
        const [lista, servidor] = await Promise.all([
          request<{ itens: Sessao[] }>("/api/sessao/aparelhos", opcoes).catch(() => null),
          conta.papel === "fundador" ? request<Infra>("/api/previa/servidor", opcoes).catch(() => null) : null,
        ]);
        if (opcoes.signal.aborted) return;
        definir({
          conta,
          servidor,
          sessoes: lista?.itens.filter((s) => Date.parse(s.expira_em) > Date.now()) ?? null,
        });
        avisar(false);
      } catch {
        if (!opcoes.signal.aborted) {
          definir(null);
          avisar(true);
        }
      }
    }
    void ler();
    window.addEventListener("focus", ler);
    return () => {
      controlador?.abort();
      window.removeEventListener("focus", ler);
    };
  }, [tentativa]);
  if (dados)
    return (
      <Conteudo key={dados.conta.conta + dados.conta.papel} {...dados} esteMac={esteMac} armazenamento={armazenamento} atualizar={() => repetir((i) => i + 1)} />
    );
  return erro ? (
    <div role="alert">
      Não foi possível carregar o compartilhamento.{" "}
      <button type="button" className={tema.botaoSecundario} onClick={() => repetir((i) => i + 1)}>
        Tentar de novo
      </button>
    </div>
  ) : (
    <p role="status">Carregando compartilhamento…</p>
  );
}

function preferencia(chave: string) {
  return typeof window === "undefined" || sessionStorage.getItem(chave) !== "pausada";
}

function Atualizacao({ chave }: { chave: string }) {
  const [ligado, mudar] = useState(() => preferencia(chave));
  const [ocupado, conferir] = useState(false);
  const [verificado, marcar] = useState("");
  useEffect(() => {
    if (!ocupado) return;
    const timer = window.setTimeout(() => {
      marcar(hora());
      conferir(false);
    }, 750);
    return () => window.clearTimeout(timer);
  }, [ocupado]);
  return (
    <div className="ui-lista previa-atualizacao">
      <label className="ui-linha">
        <span className="icone-tile" data-cor="1">
          <ArrowDownToLine size={19} />
        </span>
        <span>
          Atualização automática
          <small>
            {ligado
              ? "O Clocap será atualizado quando todos os perfis estiverem fechados."
              : "Você pode conferir as atualizações manualmente."}
          </small>
        </span>
        <input
          type="checkbox"
          role="switch"
          aria-label="Atualização automática"
          checked={ligado}
          onChange={() => {
            sessionStorage.setItem(chave, ligado ? "pausada" : "ativa");
            mudar(!ligado);
          }}
        />
      </label>
      <div className="ui-linha previa-versoes" role="status">
        <span>
          <CircleCheck size={15} />
          Aplicativo e navegador em dia
        </span>
        {verificado && !ocupado && <small>Verificado às {verificado}</small>}
        <button type="button" className={tema.botaoSecundario} onClick={() => conferir(true)} disabled={ocupado}>
          <RefreshCw size={14} className={ocupado ? "animate-spin" : ""} />
          {ocupado ? "Conferindo…" : "Conferir agora"}
        </button>
      </div>
    </div>
  );
}

export function Conteudo({ conta, sessoes, servidor, atualizar, esteMac, armazenamento }:
  Dados & Pick<CompartilhamentoProps, "esteMac" | "armazenamento"> & { atualizar: () => void }) {
  const chave = "previa-compartilhamento-" + conta.conta;
  const [auto, trocar] = useState(() => preferencia(chave));
  const [ultima, registrar] = useState(hora);
  const [aberto, mostrar] = useState(false);
  const bloco = useRef<HTMLElement>(null);
  const percentual = Math.round((conta.usado / conta.limite) * 100);
  useEffect(() => {
    const nav = bloco.current?.closest(".grade-ajustes")?.querySelector("nav");
    if (!nav) return;
    const alinhar = () => {
      if (nav.scrollWidth > nav.clientWidth) {
        nav.querySelector("button[aria-current]")?.scrollIntoView({ block: "nearest", inline: "nearest" });
      }
    };
    alinhar();
    window.addEventListener("resize", alinhar);
    return () => window.removeEventListener("resize", alinhar);
  }, []);
  function alternar() {
    if (!auto) registrar(hora());
    sessionStorage.setItem(chave, auto ? "pausada" : "ativa");
    trocar(!auto);
  }
  return (
    <section ref={bloco} aria-label="Software" className="previa-compartilhamento">
      <header className="previa-titulo">
        <span className="etiqueta-painel" title="A nuvem e as atualizações são simuladas">Prévia de teste</span>
      </header>
      {esteMac}
      <section className="space-y-3" aria-labelledby="previa-software-atualizacao">
        <h2 id="previa-software-atualizacao" className="ui-titulo-ajuste">Sistema</h2>
        <Atualizacao chave={chave + "-atualizacao"} />
      </section>
      {armazenamento}
      <section className="space-y-3" aria-labelledby="previa-software-compartilhamento">
        <h2 id="previa-software-compartilhamento" className="ui-titulo-ajuste">Compartilhamento</h2>
        <ServidorHttps />
        <div className="bloco-painel resumo-compartilhamento">
          <div className="previa-linha">
            <div className="previa-estado">
              <span className="icone-tile">{auto ? <CloudCheck size={25} /> : <CloudOff size={25} />}</span>
              <div aria-live="polite">
                <h3>{auto ? "Sincronização ativa" : "Sincronização pausada"}</h3>
                <small>Última sincronização às {ultima}</small>
              </div>
            </div>
            <label>
              Automática
              <input
                type="checkbox"
                role="switch"
                aria-label="Sincronização automática"
                checked={auto}
                onChange={alternar}
              />
            </label>
          </div>
          <dl className="previa-metricas">
            <div>
              <dt>
                <HardDrive />
                Armazenamento
              </dt>
              <dd>
                <strong>{conta.usado.toLocaleString("pt-BR")} GB</strong> <span>de {conta.limite} GB</span>
              </dd>
              <progress value={percentual} max="100" aria-label={percentual + "% de armazenamento utilizado"} />
            </div>
            <div>
              <dt>
                <History />
                Versões salvas
              </dt>
              <dd>
                <strong>{conta.versoes}</strong>
              </dd>
              <small>A cada alteração salva</small>
            </div>
            <div>
              <dt>
                <MonitorSmartphone />
                Dispositivos
              </dt>
              <dd>
                <strong>{sessoes?.length ?? "—"}</strong>
              </dd>
              <button
                type="button"
                className={tema.botaoSecundario}
                onClick={() => {
                  atualizar();
                  mostrar(true);
                }}
                aria-haspopup="dialog"
              >
                Ver sessões <ArrowRight size={14} />
              </button>
            </div>
          </dl>
        </div>
        {conta.papel === "fundador" &&
          (servidor ? (
            <Administracao dados={servidor} />
          ) : (
            <p role="alert">
              Não foi possível consultar o servidor.{" "}
              <button type="button" className={tema.botaoSecundario} onClick={atualizar}>
                Tentar de novo
              </button>
            </p>
          ))}
      </section>
      {aberto && (
        <ModalDoPainel title="Dispositivos" onClose={() => mostrar(false)}>
          <div className="corpo-modal campos-modal previa-sessoes">
            <p>
              Cada sessão corresponde a um navegador conectado à sua conta. Dois navegadores no mesmo computador
              contam como duas sessões.
            </p>
            {!sessoes ? (
              <p role="alert">Não foi possível consultar as sessões agora.</p>
            ) : !sessoes.length ? (
              <p role="status">Nenhuma sessão ativa.</p>
            ) : (
              <ul className="ui-lista" aria-label="Sessões ativas">
                {sessoes.map((s, i) => (
                  <li className="ui-linha" key={s.id}>
                    <span className="icone-tile">
                      <Laptop size={19} aria-hidden="true" />
                    </span>
                    <span>
                      {s.atual ? "Este navegador" : "Outra sessão " + (i + 1)}
                      <small>
                        Conectado em{" "}
                        {new Date(s.criado_em).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" })}
                      </small>
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </div>
          {!sessoes && (
            <footer className="rodape-modal">
              <button type="button" className={tema.botaoSecundario} onClick={() => mostrar(false)}>Cancelar</button>
              <button type="button" className={tema.botaoPrimario} onClick={atualizar}>Tentar de novo</button>
            </footer>
          )}
        </ModalDoPainel>
      )}
    </section>
  );
}
