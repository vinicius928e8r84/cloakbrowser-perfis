import { Check, RefreshCw, Store } from "lucide-react";
import { useState, type FormEvent } from "react";
import { createPortal } from "react-dom";
import { ApiError, type EstiloDeLoja, type GeracaoLoja, type StoreGeneration } from "../lib/api";
import { apiEstilosDeLoja } from "../lib/estilosDeLojaApi";
import { ModalDoPainel } from "./ModalDoPainel";

interface Props {
  profileId?: string;
  config: StoreGeneration;
  fluxoAtual: boolean;
  geracao: GeracaoLoja | null;
  editou: boolean;
  cadastradaAgora?: boolean;
  onGerar: (valor: StoreGeneration) => void;
  onEstiloCadastrado: (estilo: EstiloDeLoja) => void;
}

export function AcaoDaLoja({ profileId, config, fluxoAtual, geracao, editou, cadastradaAgora = false, onGerar, onEstiloCadastrado }: Props) {
  const [modal, setModal] = useState(false);
  const [nome, setNome] = useState("");
  const [erro, setErro] = useState("");
  const [salvando, setSalvando] = useState(false);
  const gerando = geracao?.etapa === "running";
  const pronta = geracao?.etapa === "ready";
  const desatualizada = pronta && (editou || Boolean(geracao?.desatualizada));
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
      <button type="button" className="btn-secondary" disabled={!fluxoAtual || gerando || cadastrada}
        onClick={acionar}>
        {cadastrada ? <Check size={16} aria-hidden="true" />
          : desatualizada ? <RefreshCw size={16} aria-hidden="true" />
            : <Store size={16} aria-hidden="true" />}
        {gerando ? "Gerando loja…" : !profileId ? "Criar perfil e gerar loja"
          : cadastrada ? "Estilo cadastrado" : !pronta ? "Gerar loja"
            : desatualizada ? "Atualizar loja" : "Cadastrar estilo de loja"}
      </button>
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
