import { createPortal } from "react-dom";
import { demonstracao, segundaDemo, useOperacoes, SeletorDeOperacoes, type Operacao } from "./SeletorDeOperacoes";
import { useState, type FormEvent } from "react";
import { Check, Clock3, CreditCard, Pencil, Plus, Trash2, Store } from "lucide-react";
import type { Profile } from "../lib/api";
import { tema } from "../lib/temaClocap";
import { ModalDoPainel } from "./ModalDoPainel";
import { useConexoes } from "./useConexoes";
import { MenuDeAcoes } from "./MenuDeAcoes";
import { useConfirmacao } from "./useConfirmacao";

function CartaoDaOperacao({ operacao, ativa, alternar, editar, excluir }: {
  operacao: Operacao; ativa: boolean; alternar: () => void; editar: () => void; excluir: () => void;
}) {
  const demo = operacao.id === demonstracao.id || operacao.id === segundaDemo.id;
  const etapas = [
    { rotulo: "Vitrine", nome: operacao.vitrine?.nome || "Site externo", Icone: Store },
    { rotulo: "Checkout", nome: operacao.checkout.nome, Icone: CreditCard },
  ];
  return <li aria-label={operacao.nome} className={tema.cartao + " cartao-operacao"}>
    <header className="flex items-start gap-3">
      <div className="min-w-0 flex-1">
        <h2 className="text-base font-semibold">{operacao.nome}</h2>
        <p className="auxiliar-equipe mt-0.5 text-[13px]">{demo ? "Teste" : operacao.tipo}</p>
      </div>
      <MenuDeAcoes rotulo={`Opções de ${operacao.nome}`} itens={[
        { title: "Editar", icon: Pencil, action: editar },
        { title: "Excluir operação", icon: Trash2, action: excluir, perigo: true, separador: true },
      ]} />
    </header>
    <dl>
      {etapas.map(({ rotulo, nome, Icone }) => <div key={rotulo} className="ui-linha">
        <dt><Icone size={16} aria-hidden="true" />{rotulo}</dt>
        <dd>{nome}</dd>
      </div>)}
    </dl>
    {operacao.id === demonstracao.id && <p className="auxiliar-equipe text-xs">+1 checkout na rotação de teste</p>}
    <footer>
      <span className="flex items-center gap-1.5 text-xs auxiliar-equipe"><Clock3 size={14} aria-hidden="true" />Sem sincronização</span>
      <button type="button" aria-pressed={ativa} onClick={alternar} title={ativa ? "Desativar operação" : "Ativar operação"}
        className={tema.botaoSecundario}>
        {ativa && <Check size={16} aria-hidden="true" />}{ativa ? "Ativa" : "Ativar"}
      </button>
    </footer>
  </li>;
}

function incluirAtual(lojas: Operacao["checkout"][], atual?: Operacao["vitrine"]) {
  return atual && !lojas.some(loja => loja.id === atual.id) ? [atual, ...lojas] : lojas;
}

function FormularioOperacao({ perfis, inicial, fechar, salvar }: {
  perfis: Profile[]; inicial?: Operacao; fechar: () => void; salvar: (operacao: Operacao) => Promise<void>;
}) {
  const { linhas, carregando, falhas, erro, recarregar, setRevisao } = useConexoes(perfis);
  const [tipo, setTipo] = useState(inicial?.tipo ?? "Shopify");
  const [id] = useState(() => inicial?.id ?? crypto.randomUUID());
  const [mensagem, setMensagem] = useState("");
  const [salvando, setSalvando] = useState(false);
  const lojas = linhas.map(c => ({
    id: c.plataforma + ":" + (c.id || c.dominio), nome: c.dominio || c.nome,
    formato: c.formato, plataforma: c.plataforma,
  }));
  const externas = tipo === "Site externo";
  const vitrines = lojas.filter(l => l.plataforma === (externas ? "Site web" : "Shopify") && l.formato !== "checkout");
  const checkouts = lojas.filter(l => l.formato === "checkout");

  const vitrineInicial = tipo === inicial?.tipo ? inicial.vitrine : null;
  const opcoesVitrine = incluirAtual(vitrines, vitrineInicial);
  const opcoesCheckout = incluirAtual(checkouts, inicial?.checkout);

  async function enviar(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (salvando) return;
    const dados = new FormData(event.currentTarget);
    const nome = String(dados.get("nome") ?? "").trim();
    const checkout = opcoesCheckout.find(l => l.id === dados.get("checkout"));
    const vitrine = opcoesVitrine.find(l => l.id === dados.get("vitrine")) ?? null;
    if (!nome || !checkout || (!externas && !vitrine)) {
      setMensagem("Preencha os campos obrigatórios.");
      return;
    }
    setSalvando(true);
    try {
      await salvar({ id, nome, tipo, vitrine, checkout });
    } catch (falha) {
      setMensagem(falha instanceof Error ? falha.message : "Não foi possível salvar a operação.");
    } finally { setSalvando(false); }
  }

  return <ModalDoPainel title={inicial ? "Editar operação" : "Nova operação"} onClose={fechar}>
    <form onSubmit={enviar}>
      <div className="corpo-modal campos-modal">
        <label><span className="label">Tipo da vitrine</span>
          <select className="input w-full" value={tipo} onChange={e => setTipo(e.target.value)}>
            <option>Shopify</option><option disabled>Site externo</option>
          </select></label>
        <label><span className="label">Nome da operação</span><input name="nome" defaultValue={inicial?.nome} className="input" required /></label>
        <label><span className="label">Loja vitrine</span>
          <select key={tipo} className="input" name="vitrine" defaultValue={vitrineInicial?.id ?? ""} required={!externas}>
            <option value="">{externas ? "Site externo sem conexão" : "Selecionar loja vitrine"}</option>
            {opcoesVitrine.map(l => <option key={l.id} value={l.id}>{l.nome}</option>)}
          </select></label>
        <label><span className="label">Loja checkout</span>
          <select className="input" name="checkout" defaultValue={inicial?.checkout.id ?? ""} required>
            <option value="">Selecionar loja checkout</option>
            {opcoesCheckout.map(l => <option key={l.id} value={l.id}>{l.nome}</option>)}
          </select></label>
        {carregando && <p role="status">Carregando lojas…</p>}
        {(erro || !!falhas.length) && <p role="alert">Algumas conexões não puderam ser carregadas. <button type="button" className="underline" onClick={() => { recarregar(); setRevisao(n => n + 1); }}>Tentar novamente</button></p>}
        {!carregando && (!opcoesCheckout.length || (!externas && !opcoesVitrine.length)) && <p>Cadastre a loja que falta em Conexões para criar a operação.</p>}
        {mensagem && <p role="alert">{mensagem}</p>}
      </div>
      <footer className="rodape-modal"><button type="button" className={tema.botaoSecundario} onClick={fechar}>Cancelar</button>
        <button className={tema.botaoPrimario} type="submit" disabled={salvando}>{inicial ? "Salvar alterações" : "Criar operação"}</button></footer>
    </form>
  </ModalDoPainel>;
}

export function PaginaDeOperacoes({ perfis, barra }: { perfis: Profile[]; barra?: HTMLDivElement | null }) {
  const estado = useOperacoes();
  const { todas, selecionada, selecionar, limite } = estado;
  const cotaOcupada = limite != null && todas.length >= limite;
  const ativa = selecionada?.id;
  const [nova, setNova] = useState(false);
  const [edicao, setEdicao] = useState<Operacao>();
  const [erro, setErro] = useState("");
  const { confirmar, dialogo } = useConfirmacao();
  async function excluir(o: Operacao) {
    if (!await confirmar("Excluir operação", `Deseja excluir a operação “${o.nome}”?`, "Excluir operação")) return;
    try {
      await estado.excluir(o.id);
      setErro("");
    } catch { setErro("Não foi possível excluir a operação neste navegador."); }
  }
  function fechar() { setNova(false); setEdicao(undefined); }
  return <section className="pagina-painel">
    {barra && createPortal(<SeletorDeOperacoes {...estado} />, barra)}
    <header className="titulo-painel flex items-center justify-between"><h1>Operações</h1>
      <button className={tema.botaoPrimario} disabled={cotaOcupada} onClick={() => setNova(true)}><Plus size={16} />Nova operação</button></header>
    {limite != null && <p className="mb-4 text-sm auxiliar-equipe">{todas.length} de {limite} operações{cotaOcupada && " · Exclua uma operação para criar outra."}</p>}
    {(nova || edicao) && <FormularioOperacao inicial={edicao} perfis={perfis} fechar={fechar} salvar={async operacao => { await estado.salvar(operacao); if (nova) selecionar(""); fechar(); }} />}
    {dialogo}
    {(erro || estado.erro) && <p role="alert">{erro || estado.erro}</p>}
    <ul className="grid grid-cols-[repeat(auto-fill,minmax(min(100%,22rem),1fr))] gap-4">
      {(selecionada ? [selecionada] : todas).map(o => <CartaoDaOperacao key={o.id} operacao={o} ativa={ativa === o.id} editar={() => setEdicao(o)} excluir={() => excluir(o)} alternar={() => selecionar(ativa === o.id ? "" : o.id)} />)}
    </ul>
  </section>;
}
