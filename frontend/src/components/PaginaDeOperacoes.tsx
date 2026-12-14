import { createPortal } from "react-dom";
import { demonstracao, segundaDemo, useOperacoes, SeletorDeOperacoes, type Operacao } from "./SeletorDeOperacoes";
import { useRef, useState, type FormEvent } from "react";
import { ArrowRight, Clock3, CreditCard, Pencil, Plus, Settings, Trash2, Store, Zap } from "lucide-react";
import type { Profile } from "../lib/api";
import { tema } from "../lib/temaClocap";
import { ModalDoPainel } from "./ModalDoPainel";
import { useConexoes } from "./useConexoes";

import { useConfirmacao } from "./useConfirmacao";

function CartaoDaOperacao({ operacao, ativa, alternar, editar, excluir }: {
  operacao: Operacao; ativa: boolean; alternar: () => void; editar: () => void; excluir: () => void;
}) {
  const menu = useRef<HTMLDetailsElement>(null);
  function acionar(acao: () => void) {
    if (menu.current) {
      menu.current.open = false;
      menu.current.querySelector("summary")?.focus();
    }
    acao();
  }
  const demo = operacao.id === demonstracao.id || operacao.id === segundaDemo.id;
  const etapas = [
    { rotulo: "Vitrine", nome: operacao.vitrine?.nome || "Site externo", Icone: Store },
    { rotulo: "Checkout", nome: operacao.checkout.nome, Icone: CreditCard },
  ];
  return <li aria-label={operacao.nome} className={tema.cartao + " min-w-0 p-4 shadow-sm"}>
    <header className="flex items-start gap-3">
      <span aria-hidden="true" className="grid size-9 shrink-0 place-items-center rounded-full bg-[#e7f1ff] font-semibold text-[#1269d6]">{operacao.nome.slice(0, 1).toUpperCase()}</span>
      <div className="min-w-0">
        <h2 className="break-words text-base font-semibold text-[#191d26]">{operacao.nome}</h2>
        <div className="mt-1 flex flex-wrap gap-1.5 text-xs font-medium">
          <span className="rounded-full bg-[#e7f1ff] px-2 py-0.5 text-[#1269d6]">{demo ? "Teste" : operacao.tipo}</span>
          <span className="rounded-full bg-[#f1f3f6] px-2 py-0.5 text-[#586170]">Sem sincronização</span>
        </div>
      </div>
      <details name="acoes-operacao" ref={menu} className="relative ml-auto shrink-0"
        onBlur={e => { if (!e.currentTarget.contains(e.relatedTarget)) e.currentTarget.open = false; }}
        onKeyDown={e => { if (e.key === "Escape") { e.currentTarget.open = false; e.currentTarget.querySelector("summary")?.focus(); } }}>
        <summary aria-label={`Opções de ${operacao.nome}`} title="Opções da operação"
          className={tema.botaoIcone + " cursor-pointer list-none [&::-webkit-details-marker]:hidden"}><Settings size={17} /></summary>
        <div className="absolute right-0 z-10 mt-1 grid w-44 rounded-[10px] border border-[#e4e7ed] bg-white p-1 text-sm shadow-lg">
          <button className="flex items-center gap-2 rounded-md px-3 py-2 hover:bg-[#f6f7fa]" onClick={() => acionar(editar)}><Pencil size={15} />Editar</button>
          <button className="flex items-center gap-2 rounded-md px-3 py-2 text-[#ba2831] hover:bg-[#fff1f2]" onClick={() => acionar(excluir)}><Trash2 size={15} />Excluir operação</button>
        </div>
      </details>
    </header>
    <div className="my-4 flex items-center gap-2">
      {etapas.map(({ rotulo, nome, Icone }, indice) => <div key={rotulo} className="contents">
        {indice === 1 && <ArrowRight size={17} className="shrink-0 text-[#0672ea]" aria-hidden="true" />}
        <div className="min-w-0 flex-1 rounded-[10px] border border-[#e4e7ed] bg-[#f6f7fa] px-3 py-2">
          <div className="flex items-center gap-1 text-xs font-medium text-[#586170]"><Icone size={13} />{rotulo}</div>
          <div className="mt-1 break-words text-sm font-semibold text-[#303643]">{nome}</div>
        </div>
      </div>)}
    </div>
    {operacao.id === demonstracao.id && <p className="mb-3 text-xs text-[#586170]">+1 checkout na rotação de teste</p>}
    <footer className="flex flex-wrap items-center justify-between gap-2 border-t border-[#eaecf0] pt-3 text-xs">
      <span className="flex items-center gap-1.5 text-[#586170]"><Clock3 size={14} />Última sincronização: —</span>
      <button type="button" aria-pressed={ativa} onClick={alternar} title={ativa ? "Desativar operação" : "Ativar operação"}
        className={`flex h-9 items-center gap-1.5 rounded-[10px] border px-3 font-semibold focus-visible:outline-2 focus-visible:outline-[#0672ea] ${ativa
          ? "border-[#bce7d0] bg-[#e2f6ec] text-[#08794c] hover:bg-[#d0efde]"
          : "border-[#ecd89b] bg-[#fff1c7] text-[#785419] hover:bg-[#ffe8a6]"}`}>
        <Zap size={14} />{ativa ? "Ativa" : "Ativar"}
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
    <form className="grid gap-4 p-5" onSubmit={enviar}>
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
      <footer className="flex justify-end gap-2"><button type="button" className={tema.botaoSecundario} onClick={fechar}>Cancelar</button>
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
    {limite != null && <p className="mb-4 text-sm text-[#697180]">{todas.length} de {limite} operações{cotaOcupada && " · Exclua uma operação para criar outra."}</p>}
    {(nova || edicao) && <FormularioOperacao inicial={edicao} perfis={perfis} fechar={fechar} salvar={async operacao => { await estado.salvar(operacao); if (nova) selecionar(""); fechar(); }} />}
    {dialogo}
    {(erro || estado.erro) && <p role="alert">{erro || estado.erro}</p>}
    <ul className="grid grid-cols-[repeat(auto-fill,minmax(min(100%,22rem),1fr))] items-start gap-4">
      {(selecionada ? [selecionada] : todas).map(o => <CartaoDaOperacao key={o.id} operacao={o} ativa={ativa === o.id} editar={() => setEdicao(o)} excluir={() => excluir(o)} alternar={() => selecionar(ativa === o.id ? "" : o.id)} />)}
    </ul>
  </section>;
}
