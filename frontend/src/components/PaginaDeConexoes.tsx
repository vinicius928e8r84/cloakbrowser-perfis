import { TabelaConexoes } from "./TabelaConexoes";
import { Plus } from "lucide-react";
import { NovaConexao } from "./NovaConexao";
import { useState } from "react";
import type { Profile } from "../lib/api";
import type { AbaDoPerfil } from "../lib/perfilEmEdicao";
import { tema } from "../lib/temaClocap";
import { useConexoes, formatos } from "./useConexoes";
import { usePlano } from "../lib/planoDaConta";

export function PaginaDeConexoes({ perfis, onEdit }: {
  perfis: Profile[];
  onEdit: (id: string, aba: AbaDoPerfil) => void;
}) {
  const [plataforma, setPlataforma] = useState("");
  const [formato, setFormato] = useState("");
  const [nova, setNova] = useState(false);
  const [perfilInicial, setPerfilInicial] = useState("");
  const [aviso, setAviso] = useState("");
  const limite = usePlano().limites?.conexoes;
  const { linhas: disponiveis, opcoes, carregando, falhas, recarregar, setCadastros, erro, setRevisao } = useConexoes(perfis);
  const linhas = disponiveis.filter(c => c.plataforma === "Shopify" && (c.cadastrada || c.redirect));
  const total = linhas.filter(conexao => conexao.cadastrada).length;
  const cotaOcupada = limite != null && total >= limite;
  const visiveis = linhas.filter(c => (!plataforma || c.plataforma === plataforma) && (!formato || c.formato === formato));
  return <section className="pagina-painel">
    <header className="titulo-painel flex items-center justify-between"><h1>Conexões</h1>
      <button className={tema.botaoPrimario} disabled={cotaOcupada} onClick={() => { setPerfilInicial(""); setNova(true); setAviso(""); }}><Plus size={16} />Nova Conexão</button></header>
    {limite != null && <p className="mb-4 text-sm text-[#697180]">{total} de {limite} conexões{cotaOcupada && " · Desvincule uma conexão para liberar espaço. O perfil será preservado."}</p>}
    {nova && <NovaConexao perfilInicial={perfilInicial} perfis={opcoes} carregando={carregando} falhas={!!falhas.length} recarregar={recarregar}
      fechar={() => setNova(false)} salvar={c => {
        if (!c.pendente) setCadastros(atuais => [...atuais.filter(a => a.dominio !== c.dominio), c]);
        setNova(false); setPlataforma(""); setFormato(""); setAviso(c.pendente ? "Conexão restaurada. Autorize a loja para usar a API Shopify." : "Conexão Shopify cadastrada.");
        setRevisao(r => r + 1);
      }} />}
    {aviso && <p role="status">{aviso}</p>}
    {erro && <p role="alert">Não foi possível carregar as conexões cadastradas. <button className="underline" onClick={() => setRevisao(r => r + 1)}>Tentar novamente</button></p>}
    <div className="mb-5 grid grid-cols-[repeat(2,minmax(0,10rem))] items-end gap-x-3 gap-y-2 sm:grid-cols-[repeat(2,minmax(0,10rem))_auto] sm:justify-start">
      <label><span className="label">Plataforma</span>
        <select className="input h-10" value={plataforma} onChange={e => setPlataforma(e.target.value)}>
          <option value="">Todas</option>
          <option>Shopify</option>
        </select>
      </label>
      <label><span className="label">Formato</span>
        <select className="input h-10" value={formato} onChange={e => setFormato(e.target.value)}>
          <option value="">Todos</option>
          {Object.entries(formatos).map(([valor, nome]) => <option key={valor} value={valor}>{nome}</option>)}
        </select>
      </label>
      {(plataforma || formato) && <button className={tema.botaoSecundario + " justify-self-start whitespace-nowrap"} onClick={() => { setPlataforma(""); setFormato(""); }}>Limpar filtros</button>}
    </div>
    {carregando && <p role="status">Carregando conexões…</p>}
    {!!falhas.length && <p role="alert">Alguns perfis não puderam ser consultados. <button className="underline" onClick={recarregar}>Tentar novamente</button></p>}
    <TabelaConexoes linhas={visiveis} onEdit={onEdit} atualizar={() => { setRevisao(r => r + 1); recarregar(); }}
      autorizar={id => { if (!cotaOcupada) { setPerfilInicial(id); setNova(true); } }} />
    {!carregando && !visiveis.length && (!falhas.length || linhas.length > 0) && <p className="texto-vazio">{linhas.length ? "Nenhuma conexão corresponde aos filtros." : "Nenhuma conexão cadastrada."}</p>}
  </section>;
}
