import { ChevronRight, Info } from "lucide-react";
import { useId, useState } from "react";
import type { UserInfo } from "../lib/api";
import { tema } from "../lib/temaClocap";
import { SecaoDoProcesso } from "./SecaoDoProcesso";
import { etapasMarcadas, etapasCheckoutInfo, gruposLogin, todasEtapas, processosShopify, gruposDeEtapas, folhasDasEtapas, processoCheckoutInfo, usaCheckoutInfo } from "../lib/processosDoPerfil";
import { useProcessosDoPerfil } from "../hooks/useProcessosDoPerfil";
import { ModalDoPainel } from "./ModalDoPainel";
import { GravacaoShopify } from './GravacaoShopify';

const estados = { pendente: "Pendente", aguardando: "Aguardando", em_andamento: "Fazendo", concluido: "Concluído", erro: "Erro" };

export function HistoricoDaEtapa({ registro }: { registro?: import("../lib/processosDoPerfil").RegistroEtapa }) {
  return <div className="corpo-modal max-h-[60vh] overflow-auto" role="log">
    {registro?.logs?.length ? [...registro.logs].reverse().map((evento, i) =>
      <div key={evento.data + i} className="py-2 break-words">
        <small>{new Date(evento.data).toLocaleString("pt-BR")} · {origemDoLog(evento.origem)} · <span className="status-etapa" data-estado={evento.estado}>{estados[evento.estado]}</span></small>
        <p>{evento.mensagem}</p>
      </div>) : <p>{registro ? `${new Date(registro.atualizado_em).toLocaleString("pt-BR")} · ${origemDoLog(registro.origem)} · ${estados[registro.estado]}` : "Nenhum registro nesta etapa."}</p>}
  </div>;
}

function origemDoLog(origem: string) {
  return origem === "api" ? "API" : origem === "manual" ? "Manual" : origem === "agente" ? "Agente" : origem;
}

const documentos = [
  { campo: "ssn", nome: "SSN", descricao: "Número de Seguro Social" },
  { campo: "ein", nome: "EIN", descricao: "Número de identificação do empregador" },
] as const;

type Documento = typeof documentos[number];

function situacao(dados: UserInfo, campo: Documento["campo"]) {
  if (dados[campo]?.trim()) return "encontrado";
  return dados.documentos_procurados?.[campo] ? "não encontrado" : "ainda não procurado";
}

export function ProcessosDoPerfil({ userInfo, onChange, disabled, profileId, ensino, abrirShopify = false }: {
  ensino?: 'ensinar' | 'editar';
  abrirShopify?: boolean;
  profileId?: string;
  userInfo: UserInfo;
  onChange: (dados: UserInfo) => void;
  disabled?: boolean;
}) {
  const id = useId();
  const [detalhe, setDetalhe] = useState<Documento | null>(null);
  const concluidos = documentos.filter(({ campo }) => situacao(userInfo, campo) === "encontrado").length;
  const total = documentos.length;
  const checkoutInfo = abrirShopify || usaCheckoutInfo(userInfo.store_generation);
  const logins = gruposLogin(userInfo, abrirShopify);
  const chavesLogin = logins.flatMap(grupo => grupo.chaves);
  const visiveis = new Set([...chavesLogin, ...(checkoutInfo ? etapasCheckoutInfo.map(([id]) => id) : [])]);
  const acompanhamento = useProcessosDoPerfil(profileId);
  const registros = acompanhamento.dados[processoCheckoutInfo] ?? {};
  const [logs, verLogs] = useState<string>();
  const [gravacao, abrirGravacao] = useState<string>();
  const registroAberto = logs ? registros[logs] : undefined;
  const antigos = userInfo.processos_concluidos?.[processoCheckoutInfo] ?? {};
  const marcados = etapasMarcadas(acompanhamento.dados, userInfo);

  function renderEtapa(chave: string) {
    const grupo = gruposDeEtapas[chave];
    if (grupo) return <li key={chave} className="p-3">
      <SecaoDoProcesso nome={grupo.nome} total={grupo.chaves.length}
        concluidos={grupo.chaves.filter(item => marcados[item]).length}>
        <ul className="ui-lista processos-subitens">{grupo.chaves.map(renderEtapa)}</ul>
      </SecaoDoProcesso>
    </li>;
    const nome = todasEtapas.find(([id]) => id === chave)![1];
    const ensinar = ensino && profileId && !disabled && etapasCheckoutInfo.some(([id]) => id === chave);
    const registro = registros[chave];
    const estado = registro?.estado ?? (marcados[chave] ? "concluido" : "pendente");
    const mensagem = registro?.logs?.at(-1)?.mensagem;
    return <li key={chave}>
              <div className="ui-linha flex items-center gap-2 px-4">
                <label className="flex min-w-0 flex-1 items-center gap-3">
                <input type="checkbox" aria-label={nome} checked={Boolean(marcados[chave])} disabled={disabled || acompanhamento.salvando || estado === "em_andamento" || estado === "aguardando"}
                  onChange={e => profileId ? void acompanhamento.marcar(chave, e.target.checked) : onChange({ processos_concluidos: {
                    ...userInfo.processos_concluidos,
                    [processoCheckoutInfo]: { ...antigos, [chave]: e.target.checked },
                  } })} />
                <span className="flex-1">{nome}</span>
                </label>
                <span className="status-etapa" data-estado={estado}>{estados[estado]}</span>
                <button type="button" className={tema.botaoIcone} aria-label={`${ensinar ? 'Gravação de' : 'Ver logs de'} ${nome}`} aria-haspopup="dialog" onClick={() => ensinar ? abrirGravacao(chave) : verLogs(chave)}><Info size={16} /></button>
              </div>
              {mensagem && mensagem !== estados[estado] && <p className="instrucao-anexos px-4 pb-2 break-words">{mensagem}</p>}
              {["dynadot", "cloudflare"].includes(chave) && <div className="px-4 pb-3">
                <a href={chave === "dynadot" ? "https://www.dynadot.com/" : "https://dash.cloudflare.com/"}
                  target="_blank" rel="noreferrer">Abrir {nome}</a>
              </div>}
    </li>;
  }

  return (
    <section aria-label="Processos" className="processos-perfil">
      {acompanhamento.erro && <p role="alert">{acompanhamento.erro}</p>}
      {todasEtapas.filter(([chave]) => visiveis.has(chave) && registros[chave]?.estado === "em_andamento").map(([chave, nome]) =>
        <div key={chave} role="status" className="flex items-center gap-2">
          <span className="flex-1">{nome} · {registros[chave]?.logs?.at(-1)?.mensagem || "Em execução"}</span>
          <span className="status-etapa" data-estado="em_andamento">Fazendo</span>
          <button type="button" className={tema.botaoIcone} aria-label={`Acompanhar ${nome}`} onClick={() => verLogs(chave)}><Info size={16} /></button>
        </div>)}
      {gravacao && profileId && !disabled && <GravacaoShopify key={`${profileId}:${gravacao}`} perfil={profileId} etapa={gravacao}
        nome={etapasCheckoutInfo.find(([id]) => id === gravacao)![1]} fechar={() => abrirGravacao(undefined)} />}
      {logs && <ModalDoPainel title={`Logs · ${todasEtapas.find(([id]) => id === logs)?.[1]}`} onClose={() => verLogs(undefined)}>
        <HistoricoDaEtapa registro={registroAberto} />
      </ModalDoPainel>}
      <SecaoDoProcesso nome="Usuário" concluidos={concluidos} total={total} unidade="documentos"
        rotulo="documentos do usuário" progresso="Documentos informados">
      <ul className="ui-lista" aria-label="Documentos do usuário">
        {documentos.map(documento => {
          const estado = situacao(userInfo, documento.campo);
          return (
            <li key={documento.campo}>
              <button type="button" className="ui-linha documento-usuario" aria-haspopup="dialog" aria-describedby={id + documento.campo}
                aria-label={`Detalhes de ${documento.nome}`} onClick={() => setDetalhe(documento)}>
                <span className="nome-documento">
                  <span>{documento.nome}</span>
                  <span>{documento.descricao}</span>
                </span>
                <span id={id + documento.campo} className="estado-documento" data-informado={estado === "encontrado"}>
                  {estado === "encontrado" ? "Informado" : estado === "não encontrado" ? "Não encontrado" : "Pendente"}
                </span>
                <ChevronRight size={16} aria-hidden="true" />
              </button>
            </li>
          );
        })}
      </ul>
      </SecaoDoProcesso>
      <SecaoDoProcesso nome="Login" concluidos={chavesLogin.filter(chave => marcados[chave]).length} total={chavesLogin.length}>
        {!logins.length ? <p className="instrucao-anexos">Nenhum processo de Login cadastrado.</p> :
          <div className="processos-fases grid gap-5">
            {logins.map(({ nome, chaves, aviso }) => <SecaoDoProcesso key={nome} nome={nome} total={chaves.length}
              concluidos={chaves.filter(chave => marcados[chave]).length}>
              <p className="instrucao-anexos">{aviso}</p>
              <ul className="ui-lista processos-subitens">{chaves.map(renderEtapa)}</ul>
            </SecaoDoProcesso>)}
          </div>}
      </SecaoDoProcesso>
      <SecaoDoProcesso nome="Shopify" abertaInicialmente={abrirShopify} total={checkoutInfo ? etapasCheckoutInfo.length : 0}
        concluidos={checkoutInfo ? etapasCheckoutInfo.filter(([chave]) => marcados[chave]).length : 0}>
        {checkoutInfo ? <>
          {ensino && <p className="instrucao-anexos">{ensino === 'ensinar' ? 'Ensinar ao agente' : 'Editar aprendizado'} · Use o ícone de informações de cada etapa para gravar ou revisar os passos.</p>}
          <div aria-label="Etapas de Shopify Checkout Info" className="grid gap-5">
            {processosShopify.map(([nome, fases]) => {
              return <section key={nome} aria-label={nome} className="processos-fases grid gap-5">
                {fases.map(([fase, chaves]) => {
                  const folhas = folhasDasEtapas(chaves);
                  return <SecaoDoProcesso key={fase} nome={fase} total={folhas.length}
                    concluidos={folhas.filter(chave => marcados[chave]).length}>
                    <ul className="ui-lista processos-subitens">{chaves.map(renderEtapa)}</ul>
                  </SecaoDoProcesso>;
                })}
              </section>;
            })}
          </div>
        </> : <p className="instrucao-anexos">Nenhum processo de Shopify cadastrado.</p>}
      </SecaoDoProcesso>
      {detalhe && <ModalDoPainel title={`Detalhes de ${detalhe.nome}`} className="modal-processo" tamanho="compacto" onClose={() => setDetalhe(null)}>
        <div className="corpo-modal">
          <p role="status">{detalhe.nome} {situacao(userInfo, detalhe.campo)}</p>
          <p>A busca consulta apenas os dados da seção Usuário deste perfil.</p>
        </div>
        <footer className="rodape-modal">
          <button type="button" className={tema.botaoSecundario} onClick={() => setDetalhe(null)}>Voltar</button>
          <button type="button" className={tema.botaoPrimario} disabled={disabled}
            onClick={() => onChange({ documentos_procurados: { ...userInfo.documentos_procurados, [detalhe.campo]: true } })}>
            Procurar {detalhe.nome}
          </button>
        </footer>
      </ModalDoPainel>}
    </section>
  );
}
