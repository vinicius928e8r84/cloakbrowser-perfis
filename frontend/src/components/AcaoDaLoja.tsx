import { Check, Pause, Play, RefreshCw, Settings, Store, Trash2 } from "lucide-react";
import { useState, type FormEvent } from "react";
import { createPortal } from "react-dom";
import { useConfirmacao } from "./useConfirmacao";
import { request, urlGeracaoLoja, ApiError, type EstiloDeLoja, type GeracaoLoja, type StoreGeneration } from "../lib/api";
import { apiEstilosDeLoja } from "../lib/estilosDeLojaApi";
import { ModalDoPainel } from "./ModalDoPainel";

interface Props {
  profileId?: string;
  config: StoreGeneration;
  fluxoAtual: boolean;
  geracao: GeracaoLoja | null;
  onAtualizarGeracao?: (status: GeracaoLoja) => void;
  editou: boolean;
  cadastradaAgora?: boolean;
  onConfigurarManual?: () => void;
  onGerar: (valor: StoreGeneration) => void;
  onEstiloCadastrado: (estilo: EstiloDeLoja) => void;
}

export function AcaoDaLoja({ profileId, config, fluxoAtual, geracao, onAtualizarGeracao, editou, cadastradaAgora = false, onGerar, onEstiloCadastrado, onConfigurarManual }: Props) {
  const [escolhendoPublicacao, escolherPublicacao] = useState(false);
  const [configurando, setConfigurando] = useState(false);
  const [modal, setModal] = useState(false);
  const [nome, setNome] = useState("");
  const [erro, setErro] = useState("");
  const [salvando, setSalvando] = useState(false);
  const gerando = geracao?.etapa === "running";
  const comErro = geracao?.etapa === "error";
  const publicando = gerando && geracao.publicando;
  const pausada = geracao?.etapa === "paused";
  const falhaPublicacao = comErro && geracao.publicando && geracao.pacote;
  const criando = (gerando && !publicando) || (comErro && !falhaPublicacao) || pausada;
  const controle = geracao?.controle;
  const [operando, setOperando] = useState(false);
  const pronta = geracao?.etapa === "ready";
  const { confirmar, dialogo } = useConfirmacao();
  const [enviando, enviar] = useState(false);
  const [falha, avisar] = useState("");
  const desatualizada = (pronta || falhaPublicacao) && (editou || Boolean(geracao?.desatualizada));
  const publicada = geracao?.shopify === "publicado";
  const podePublicar = !desatualizada && !!geracao?.versao && ((pronta && geracao.shopify === "pronto") || falhaPublicacao);
  async function controlar(acao: "pausar" | "retomar" | "apagar") {
    if (!profileId || !geracao?.versao || operando || controle) return;
    if (acao === "apagar" && !await confirmar("Apagar geração da loja?",
      "Isso apaga os arquivos e o progresso da geração atual neste dispositivo. A configuração do perfil e os produtos e temas na Shopify serão mantidos. Não é possível desfazer.", "Apagar geração")) return;
    const versao = encodeURIComponent(geracao.versao);
    const sufixo = acao === "retomar" ? `?retomar=${versao}` : `/controle?acao=${acao}&versao=${versao}`;
    setOperando(true);
    avisar("");
    try {
      const status = await request<GeracaoLoja>(urlGeracaoLoja(profileId, sufixo), { method: "POST" });
      onAtualizarGeracao?.(status);
    } catch (e) {
      avisar(e instanceof Error ? e.message : "Não foi possível alterar a geração.");
    } finally { setOperando(false); }
  }

  async function publicar() {
    if (!profileId || !podePublicar || !geracao.versao || enviando) return;
    if (!await confirmar("Publicar loja?", `Você vai substituir as políticas de reembolso, entrega, termos de serviço e contato de ${geracao.marca || "sua loja"} na Shopify, ativar os produtos e trocar o tema. A política de privacidade continuará sob o controle da Shopify. Em caso de erro, parte das alterações pode ficar publicada.\n\nO endereço e os contatos exibidos em Contato ficarão públicos, inclusive os preenchidos pelo perfil. Confirme que revisou esses dados e os textos, vinculou os PDFs e testou a entrega digital.`, "Publicar loja")) return;
    avisar("");
    enviar(true);
    try {
      const status = await request<GeracaoLoja>(urlGeracaoLoja(profileId, `?publicar=${encodeURIComponent(geracao.versao)}`), { method: "POST" });
      onAtualizarGeracao?.(status);
    } catch (e) {
      avisar(e instanceof Error ? e.message : "Não foi possível publicar a loja.");
    } finally { enviar(false); }
  }
  const cadastrada = pronta && (Boolean(geracao?.estilo_cadastrado) || cadastradaAgora);

  function acionar() {
    if (!pronta || desatualizada) {
      onGerar({ ...config, enabled: true });
      return;
    }
    if (cadastrada) return;
    setNome(geracao?.marca?.trim() || "Meu estilo");
    setErro("");
    setModal(true);
  }

  async function salvar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    evento.stopPropagation();
    if (!profileId || !nome.trim() || salvando) return;
    setSalvando(true);
    setErro("");
    try {
      const estilo = await apiEstilosDeLoja.cadastrar(profileId, nome.trim());
      setModal(false);
      setNome("");
      onEstiloCadastrado(estilo);
    } catch (falha) {
      setErro(falha instanceof ApiError ? falha.message : "Não consegui cadastrar o estilo de loja.");
    } finally {
      setSalvando(false);
    }
  }

  return (
    <>
      <div className="flex flex-wrap items-center gap-2">
      {dialogo}
      {onConfigurarManual && profileId && !pronta && !criando && !publicando && (
        <button type="button" className="btn-secondary" disabled={!fluxoAtual} aria-haspopup="dialog"
          onClick={() => setConfigurando(true)}>
          <Settings size={16} aria-hidden="true" />Configurar loja
        </button>
      )}
      {configurando && onConfigurarManual && createPortal(
        <ModalDoPainel title="Configurar loja" tamanho="compacto" onClose={() => setConfigurando(false)}>
          <div className="corpo-modal">
            <p>Como deseja configurar a loja?</p>
          </div>
          <footer className="rodape-modal">
            <button type="button" className="btn-secondary" disabled>Com agente (em breve)</button>
            <button type="button" className="btn-primary" onClick={onConfigurarManual}>Manual</button>
          </footer>
        </ModalDoPainel>, document.body,
      )}
      {(podePublicar || publicando || (pronta && publicada && !desatualizada)) &&
        <button type="button" className="btn-primary" disabled={!fluxoAtual || !podePublicar || enviando || operando} aria-haspopup="dialog"
          onClick={() => falhaPublicacao ? publicar() : escolherPublicacao(true)}>
          <Store size={16} aria-hidden="true" />{publicada ? "Loja publicada" : gerando || enviando ? "Publicando loja…" : falhaPublicacao ? "Retomar publicação" : "Publicar loja"}
        </button>}
      {escolhendoPublicacao && podePublicar && createPortal(
        <ModalDoPainel title="Como deseja publicar a loja?" tamanho="compacto" onClose={() => escolherPublicacao(false)}>
          <div className="corpo-modal">
            <p>A API usa o app Loja Online. A publicação pelo agente ainda não está disponível.</p>
          </div>
          <footer className="rodape-modal">
            <button type="button" className="btn-secondary" onClick={() => escolherPublicacao(false)}>Cancelar</button>
            <button type="button" className="btn-secondary" disabled>Pelo agente</button>
            <button type="button" className="btn-primary" disabled={!fluxoAtual || enviando || operando}
              onClick={() => { escolherPublicacao(false); void publicar(); }}>Pela API</button>
          </footer>
        </ModalDoPainel>, document.body,
      )}
      {falha && <p role="alert">{falha}</p>}
      {!gerando && !pausada && (!falhaPublicacao || desatualizada) && <button type="button" className="btn-secondary" disabled={!fluxoAtual || cadastrada || enviando || operando}
        title={comErro ? "Tentar novamente" : undefined}
        onClick={acionar}>
        {cadastrada ? <Check size={16} aria-hidden="true" />
          : desatualizada ? <RefreshCw size={16} aria-hidden="true" />
            : <Store size={16} aria-hidden="true" />}
        {criando ? "Criando loja" : !profileId ? "Criar perfil e gerar loja"
          : cadastrada ? "Estilo cadastrado" : falhaPublicacao ? "Atualizar loja" : !pronta ? "Gerar loja"
            : desatualizada ? "Atualizar loja" : "Cadastrar estilo de loja"}
      </button>}
      {criando && <span role="status" className="status-etapa" data-estado={comErro ? "erro" : "em_andamento"}>
        {controle === "apagar" ? "Apagando…" : controle === "pausar" ? "Pausando…"
          : pausada ? "Geração pausada" : comErro ? "Com erro" : "Em andamento"}
      </span>}
      {profileId && geracao?.versao && !geracao.publicando && !publicada && !controle && <>
        {(gerando || pausada) && <button type="button" className="btn-secondary" disabled={operando}
          onClick={() => controlar(pausada ? "retomar" : "pausar")}>
          {pausada ? <Play size={16} aria-hidden="true" /> : <Pause size={16} aria-hidden="true" />}
          {pausada ? "Retomar" : "Pausar"}
        </button>}
        <button type="button" className="btn-secondary" disabled={operando || enviando}
          onClick={() => controlar("apagar")}>
          <Trash2 size={16} aria-hidden="true" />Apagar geração
        </button>
      </>}
      {cadastrada && desatualizada && <button type="button" className="btn-secondary"
        disabled={!fluxoAtual || gerando} onClick={() => onGerar({ ...config, enabled: true })}>
        <RefreshCw size={16} aria-hidden="true" />Atualizar loja
      </button>}
      </div>
      {modal && createPortal(
        <ModalDoPainel title="Cadastrar estilo de loja" tamanho="compacto"
          onClose={() => { if (!salvando) setModal(false); }}>
          <form onSubmit={salvar}>
            <div className="corpo-modal campos-modal">
              <label><span className="label">Nome do estilo</span>
                <input className="input" required maxLength={80} value={nome}
                  onChange={(evento) => setNome(evento.target.value)} />
              </label>
              <p className="text-sm text-slate-400">
                O estilo guarda o tema, as seções e páginas, os produtos com preços e variantes e a ordem dos processos desta loja. Dá para aplicá-lo em outras lojas.
              </p>
              {erro && <p role="alert" className="text-[13px] text-[#bf3854]">{erro}</p>}
            </div>
            <footer className="rodape-modal">
              <button type="button" className="btn-secondary" disabled={salvando}
                onClick={() => setModal(false)}>Cancelar</button>
              <button type="submit" className="btn-primary" disabled={salvando || !nome.trim()}>
                {salvando ? "Cadastrando…" : "Cadastrar estilo"}
              </button>
            </footer>
          </form>
        </ModalDoPainel>,
        document.body,
      )}
    </>
  );
}
