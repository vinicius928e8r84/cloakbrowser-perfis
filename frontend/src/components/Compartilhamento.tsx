import { ModalDoPainel } from "./ModalDoPainel";
import { useEffect, useState, type ReactNode } from "react";
import { Loader2 } from "lucide-react";
import { tema } from "../lib/temaClocap";
import { servidorApi, type ResultadoDoTeste } from "../lib/servidorApi";
import { ABRIR_ENTRADA, EVENTO_DA_ENTRADA, entradaApi } from "../lib/entradaApi";
import { versaoCombinadaApi } from "../lib/versaoCombinadaApi";
import { AtualizacaoAutomatica } from "./AtualizacaoAutomatica";
import { PainelDoCompartilhamento } from "./PainelDoCompartilhamento";
import { VersaoCombinada } from "./VersaoCombinada";
import { AtualizacaoDeTeste } from "./AtualizacaoDeTeste";
import { VERSAO_DO_MANAGER } from "../lib/versao";
import { ServidorHttps } from "./ServidorHttps";

const COR_DO_ESTADO: Record<ResultadoDoTeste["estado"], string> = {
  ok: "text-green-400",
  fora_da_rede: "text-amber-400",
  servidor_sem_resposta: "text-amber-400",
};

type SecoesDoSoftware = {
  esteMac?: ReactNode;
  armazenamento?: ReactNode;
  online?: boolean;
  onQuit?: () => void;
  simularAtualizacao?: boolean;
  demonstracao?: boolean;
};

export type CompartilhamentoProps = SecoesDoSoftware & { permiteTailscale?: boolean };

export function Compartilhamento({ permiteTailscale, ...secoes }: CompartilhamentoProps) {
  return permiteTailscale || secoes.demonstracao ? <Tailscale {...secoes} /> : <TopicosSoftware {...secoes} />;
}

function TopicosSoftware({
  esteMac, armazenamento, online, onQuit, atualizacao, tailscale, demonstracao,
  simularAtualizacao = import.meta.env.VITE_PREVIA_ATUALIZACAO === "1",
}: SecoesDoSoftware & { atualizacao?: ReactNode; tailscale?: ReactNode }) {
  const [versao, definirVersao] = useState(VERSAO_DO_MANAGER);
  return <div className="grid gap-(--ui-espaco-secao)">
    {esteMac}
    <section aria-labelledby="software-sistema">
      <h2 id="software-sistema" className="ui-titulo-ajuste">Sistema</h2>
      <div className="grid gap-(--ui-espaco-campo)">
        <div className="ui-lista">
          <div className="ui-linha">
            <img src="/clocap.svg" width="39" height="39" alt="" />
            <span>Clocap Browser<small>Versão <span>{versao}</span></small></span>
            {online && <span className="online-painel ml-auto">Online</span>}
          </div>
          {onQuit && <div className="ui-linha">
            <span className="flex-1">Parar o servidor neste Mac</span>
            <button type="button" onClick={onQuit} disabled={demonstracao} className={tema.botaoSecundario}>Encerrar</button>
          </div>}
        </div>
        {demonstracao || simularAtualizacao ? <AtualizacaoDeTeste aoInstalar={definirVersao} /> : atualizacao}
      </div>
    </section>
    {armazenamento}
    {tailscale && <section className="space-y-4" aria-labelledby="software-compartilhamento">
      <h2 id="software-compartilhamento" className="ui-titulo-ajuste">Compartilhamento</h2>
      <ServidorHttps />
      {tailscale}
    </section>}
  </div>;
}

function Tailscale({ demonstracao, ...secoes }: SecoesDoSoftware) {
  const [mensagemVersao, informar] = useState("");
  const [versao, verVersao] = useState(false);
  const [podeEntrar, permitirEntrada] = useState(false);
  const [servidor, verServidor] = useState(false);
  const [endereco, setEndereco] = useState(demonstracao ? "servidor-exemplo.ts.net" : "");
  const [conta, setConta] = useState(demonstracao ? "clocap-teste" : "");
  const [carregou, setCarregou] = useState(demonstracao);
  const [testando, setTestando] = useState(false);
  const [resultado, setResultado] = useState<ResultadoDoTeste | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [ligado, setLigado] = useState(false);

  useEffect(() => {
    if (demonstracao) return;
    versaoCombinadaApi
      .lerOpcao()
      .then((opcao) => setLigado(opcao.ligado))
      .catch(() => setLigado(false));
  }, [demonstracao]);

  useEffect(() => {
    if (demonstracao || !ligado) return;
    let ativo = true;
    const ler = () => entradaApi.ler().then(info => {
      if (ativo) permitirEntrada(info.ligado && info.estado !== "concluida");
    }).catch(() => { if (ativo) permitirEntrada(false); });
    ler();
    window.addEventListener(EVENTO_DA_ENTRADA, ler);
    return () => { ativo = false; window.removeEventListener(EVENTO_DA_ENTRADA, ler); };
  }, [demonstracao, ligado]);

  useEffect(() => {
    if (demonstracao) return;
    let ativo = true;
    versaoCombinadaApi.conferir().then(info => {
      if (ativo) informar(info.mensagem);
    }).catch(() => { if (ativo) informar("Não foi possível conferir a versão."); });
    return () => { ativo = false; };
  }, [demonstracao, ligado, versao]);

  const mudarOpcao = async (valor: boolean) => {
    setErro(null);
    if (demonstracao) {
      setLigado(valor);
      return;
    }
    try {
      setLigado((await versaoCombinadaApi.gravarOpcao(valor)).ligado);
      window.dispatchEvent(new Event(EVENTO_DA_ENTRADA));
    } catch (err) {
      setErro(err instanceof Error ? err.message : "Não consegui guardar a opção.");
    }
  };

  useEffect(() => {
    if (demonstracao) return;
    servidorApi
      .ler()
      .then((config) => {
        setEndereco(config.endereco);
        setConta(config.conta);
      })
      .catch((err) =>
        setErro(err instanceof Error ? err.message : "Não consegui ler o servidor guardado."),
      )
      .finally(() => setCarregou(true));
  }, [demonstracao]);

  const testar = async () => {
    if (demonstracao) {
      setResultado({ estado: "ok", mensagem: "Conexão simulada com sucesso." });
      return;
    }
    setTestando(true);
    setErro(null);
    setResultado(null);
    try {
      await servidorApi.gravar({ endereco: endereco.trim(), conta: conta.trim() });
      setResultado(await servidorApi.testarConexao());
    } catch (err) {
      setErro(err instanceof Error ? err.message : "Não consegui testar a conexão.");
    } finally {
      setTestando(false);
    }
  };

  const faltaPreencher = !endereco.trim() || !conta.trim();

  return <TopicosSoftware {...secoes} demonstracao={demonstracao} atualizacao={ligado ? <AtualizacaoAutomatica /> : (
    <div className="ui-lista">
      <p className="ui-linha">Ative o compartilhamento via Tailscale para usar a atualização automática neste Mac.</p>
    </div>
  )} tailscale={<div className="space-y-4">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <h3 className="ui-subtitulo-ajuste">Tailscale</h3>
      {ligado && podeEntrar && <button className={tema.botaoPrimario}
        onClick={() => window.dispatchEvent(new Event(ABRIR_ENTRADA))}>Adicionar Mac</button>}
    </div>

    <div className="ui-lista">
      <label className="ui-opcao-ajuste" htmlFor="compartilhamento-ligado">
        <span className="flex-1">Usar o compartilhamento neste Mac</span>
        <input
          id="compartilhamento-ligado"
          aria-label="Usar o compartilhamento neste Mac" className="chave-membro"
          type="checkbox" role="switch"
          checked={ligado}
          onChange={(e) => mudarOpcao(e.target.checked)}
        />
      </label>
      <details className="ui-expansivel" open={servidor}>
        <summary role="button" aria-label={servidor ? "Recolher" : "Configurar"} aria-expanded={servidor}
          onClick={event => { event.preventDefault(); verServidor(!servidor); }}>
          <span>Servidor privado{endereco && !servidor && <small className="ui-contexto-ajuste">{endereco}</small>}</span><span className="ui-resumo">{servidor ? "Recolher" : "Configurar"}</span>
        </summary>
        <div className="space-y-3">
          <div className="dupla-campos">

            <div>
              <label className="label" htmlFor="servidor-endereco">
                Endereço do servidor
              </label>
              <input
                id="servidor-endereco"
                className="input font-mono"
                autoComplete="off"
                spellCheck={false}
                disabled={!carregou}
                value={endereco}
                onChange={(e) => setEndereco(e.target.value)}
              />
              <p className="mt-1 text-xs text-gray-500">
                O nome do servidor na rede privada. Fica só neste Mac.
              </p>
            </div>

            <div>
              <label className="label" htmlFor="servidor-conta">
                Conta de arquivos
              </label>
              <input
                id="servidor-conta"
                className="input font-mono"
                autoComplete="off"
                spellCheck={false}
                disabled={!carregou}
                value={conta}
                onChange={(e) => setConta(e.target.value)}
              />
              <p className="mt-1 text-xs text-gray-500">
                A conta do servidor que guarda os perfis. Não tem senha: a entrada vem da rede privada.
              </p>
            </div>

          </div>
          <div className="flex items-center gap-3">
            <button
              onClick={testar}
              disabled={!carregou || testando || faltaPreencher}
              className={tema.botaoSecundario}
            >
              {testando && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
              <span>Testar conexão</span>
            </button>
          </div>

          {resultado && (
            <p
              role="status"
              data-estado={resultado.estado}
              className={`text-xs ${COR_DO_ESTADO[resultado.estado]}`}
            >
              {resultado.mensagem}
            </p>
          )}
        </div>
      </details>
    </div>
    {erro && (
      <p role="alert" className="text-xs text-red-400">
        {erro}
      </p>
    )}

    {ligado && !demonstracao && <>
      <div className="ui-lista">
        <div className="ui-linha">
          <span className="flex-1">Versão combinada<small>{mensagemVersao || "Conferir a versão dos dispositivos"}</small></span>
          <button className={tema.botaoSecundario} aria-label="Conferir versão combinada" onClick={() => verVersao(true)}>Conferir</button>
        </div>
      </div>
      {versao && <ModalDoPainel title="Versão combinada" onClose={() => verVersao(false)}>
        <div className="corpo-modal"><VersaoCombinada /></div>
      </ModalDoPainel>}
      <PainelDoCompartilhamento />
    </>}
  </div>} />;
}
