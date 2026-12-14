import { ArrowRight, ArrowUpRight, Globe, Package, Palette, Plus, Search, Store } from "lucide-react";
import { useEffect, useState } from "react";
import { api, type GeracaoLoja, type Profile } from "../lib/api";
import type { RascunhoLoja } from "../lib/rascunhoLoja";
import type { AbaDoPerfil } from "../lib/perfilEmEdicao";
import { useItensPorPerfil } from "../hooks/useItensPorPerfil";
import { tema } from "../lib/temaClocap";
import { GrupoSemPerfis } from "./GrupoSemPerfis";

const etapas = { idle: "Rascunho", running: "Em geração", ready: "Pronta", error: "Falha na geração" };
const opcoes = [
  ["platform", "Plataforma", [["shopify", "Shopify"], ["web", "Web"]]],
  ["category", "Categoria", [["info", "Infoproduto"], ["nutra", "Nutra"], ["fisico", "Físico"]]],
  ["format", "Formato", [["checkout", "Checkout"], ["vitrine", "Vitrine"]]],
] as const;

type Loja = { perfil: Profile; estado?: GeracaoLoja; indice: number };
type Abrir = (id: string, aba: AbaDoPerfil) => void;

function nome(loja: Loja) { return loja.estado?.marca || loja.perfil.name; }
function situacao(loja: Loja) { return loja.estado?.etapa ? etapas[loja.estado.etapa] : "Não consultada"; }
function paisagem(indice: number) { return "/lojas/paisagem-" + (indice % 8) + ".svg"; }

function Cartoes({ lojas, editar }: { lojas: Loja[]; editar: Abrir }) {
  const [filtro, setFiltro] = useState("Todas");
  const [busca, setBusca] = useState("");
  const termo = busca.trim().toLocaleLowerCase("pt-BR");
  const visiveis = lojas.filter(l => {
    if (filtro === "Prontas" && l.estado?.etapa !== "ready") return false;
    if (filtro === "Rascunhos" && l.estado?.etapa !== "idle") return false;
    return [nome(l), l.perfil.name, l.estado?.nicho].some(valor => valor?.toLocaleLowerCase("pt-BR").includes(termo));
  });
  return <>
    <div className="barra-painel">
      <div className="segmentos">
        {["Todas", "Prontas", "Rascunhos"].map(f => <button key={f} aria-pressed={filtro === f} onClick={() => setFiltro(f)}>{f}</button>)}
      </div>
      <label className="busca-painel"><Search size={16} />
        <input type="search" aria-label="Buscar lojas" placeholder="Buscar lojas" value={busca} onChange={e => setBusca(e.target.value)} />
      </label>
    </div>
    <div className="grade-comercio">
      {visiveis.map(loja => <article key={loja.perfil.id} className="cartao-loja">
        <img src={paisagem(loja.indice)} alt="" loading="lazy" />
        <div>
          <div className="linha-painel">
            <span className="flex-1">{nome(loja)}<small>{loja.estado?.marca ? loja.perfil.name : loja.estado?.nicho || "Perfil da loja"}</small></span>
            <button className={tema.botaoIcone} aria-label={"Editar loja " + nome(loja)} onClick={() => editar(loja.perfil.id, "Loja")}><ArrowUpRight size={18} /></button>
          </div>
          <div className="linha-painel justify-between">
            <span className="estado-loja" data-etapa={loja.estado?.etapa}>{situacao(loja)}</span>
            <button className={tema.botaoSecundario} onClick={() => editar(loja.perfil.id, "Produtos")}><Package size={16} />Produtos</button>
          </div>
        </div>
      </article>)}
    </div>
    {!visiveis.length && <p className="texto-vazio">Nenhuma loja corresponde aos filtros.</p>}
  </>;
}

function Fabrica({ lojas, editar }: { lojas: Loja[]; editar: Abrir }) {
  const [id, setId] = useState(lojas[0]?.perfil.id);
  const [opcao, setOpcao] = useState<RascunhoLoja>({});
  const perfil = lojas.find(l => l.perfil.id === id)?.perfil ?? lojas[0]?.perfil;
  const recentes = [...lojas].sort((a,b) => Date.parse(b.perfil.updated_at) - Date.parse(a.perfil.updated_at)).slice(0,3);
  const etapasLoja = [[Globe, "Conta e mercado"], [Palette, "Marca e imagens"], [Store, "Catálogo e marketing"]] as const;
  return <div className="divisao-painel">
    <form className="bloco-painel campos-modal" onSubmit={event => {
      event.preventDefault();
      if (perfil && !perfil.trava) editar(perfil.id, { loja: { ...opcao, brand: opcao.brand?.trim(), niche: opcao.niche?.trim() } });
    }}>
      <h2>Criar uma loja</h2>
      <label><span className="label">Perfil</span>
        <select className="input" value={perfil?.id ?? ""} required onChange={e => { setId(e.target.value); setOpcao({}); }}>
          {lojas.map(l => <option key={l.perfil.id} value={l.perfil.id}>{l.perfil.name}</option>)}
        </select>
      </label>
      <div className="tres-campos">
        {opcoes.map(([chave, titulo, lista]) => <label key={chave}><span className="label">{titulo}</span>
          <select className="input" value={opcao[chave] ?? lista[0][0]} onChange={event => setOpcao({ ...opcao, [chave]: event.target.value })}>
            {lista.map(([valor, nome]) => <option key={valor} value={valor}>{nome}</option>)}
          </select>
        </label>)}
      </div>
      <div className="dupla-campos">
        <label><span className="label">Nome da marca</span>
          <input className="input" placeholder={perfil?.name} value={opcao.brand ?? ""} onChange={e => setOpcao({ ...opcao, brand: e.target.value })} />
        </label>
        <label><span className="label">Nicho</span>
          <input className="input" placeholder="Ex. Design e organização" value={opcao.niche ?? ""} onChange={e => setOpcao({ ...opcao, niche: e.target.value })} />
        </label>
      </div>
      <label className="linha-painel">
        <span className="flex-1">Usar os dados do perfil<small>Preencher as informações da conta.</small></span>
        <input type="checkbox" className="chave-membro" role="switch" aria-label="Usar os dados do perfil"
          checked={opcao.use_profile_info ?? true} onChange={e => setOpcao({ ...opcao, use_profile_info: e.target.checked })} />
      </label>
      {perfil?.trava && <p className="info-painel">O perfil está em uso em outro Mac.</p>}
      <button className={tema.botaoPrimario + " ml-auto"} disabled={!perfil || !!perfil.trava}>Configurar loja<ArrowRight size={17} /></button>
    </form>
    <aside className="space-y-[18px]">
      <section className="bloco-painel linhas-ajustes">
        <h2>Criações recentes</h2>
        {recentes.map(l => <button key={l.perfil.id} className="linha-painel" onClick={() => editar(l.perfil.id, "Loja")}>
          <img src={paisagem(l.indice)} className="size-10 rounded-[10px] object-cover" alt="" />
          <span>{nome(l)}<small>{situacao(l)}</small></span>
        </button>)}
      </section>
      <section className="bloco-painel linhas-ajustes"><h2>Etapas</h2>
        {etapasLoja.map(([Icon, rotulo], i) => <div key={rotulo} className="linha-painel"><span className="icone-tile" data-cor={i}><Icon size={19} /></span>{rotulo}</div>)}
      </section>
    </aside>
  </div>;
}

export function PaginasDeLoja({ perfis, fabrica, editar, trocar, novo }: {
  perfis: Profile[]; fabrica: boolean; editar: Abrir; trocar: () => void; novo: () => void;
}) {
  const { itens, falhas, carregando, recarregar } = useItensPorPerfil(perfis, api.statusGeracaoLoja);
  const lojas = perfis.map((perfil, indice) => ({ perfil, estado: itens.get(perfil.id), indice }));
  const gerando = lojas.some(l => l.estado?.etapa === "running");
  useEffect(() => {
    if (!gerando || carregando) return;
    const timer = setTimeout(recarregar, 6000);
    return () => clearTimeout(timer);
  }, [gerando, carregando, itens]);
  return <div className="pagina-painel">
    <header className="titulo-painel">
      <h1>{fabrica ? "Store Factory" : <>Lojas <span className="contagem">{lojas.length}</span></>}</h1>
      <button className={fabrica ? tema.botaoSecundario : tema.botaoPrimario} onClick={trocar}>
        {fabrica ? <><Store size={17} />Minhas lojas</> : <><Plus size={17} />Nova loja</>}
      </button>
    </header>
    {carregando && !itens.size && !!perfis.length && <p role="status" className="mb-4 text-sm text-[#697180]">Consultando lojas…</p>}
    {!!falhas.length && <p role="alert" className="mb-4 text-red-700">Alguns estados não carregaram. <button className="underline" onClick={recarregar}>Tentar novamente</button></p>}
    {!perfis.length ? <GrupoSemPerfis titulo="Nenhum perfil neste grupo" descricao="Crie um perfil para começar a configurar a loja."
      icone={Store} acao={{ rotulo: "Novo perfil", onClick: novo }} /> :
      fabrica ? <Fabrica key={perfis.map(p => p.id).join(",")} lojas={lojas} editar={editar} /> : <Cartoes lojas={lojas} editar={editar} />}
  </div>;
}
