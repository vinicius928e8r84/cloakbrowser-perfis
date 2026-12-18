import { useRef, useState } from "react";
import { createPortal } from "react-dom";
import { ShoppingBag, Pencil } from "lucide-react";
import type { StoreBranding } from "../lib/api";
import type { useLojaGerada } from "../lib/useLojaGerada";
import { ModalDoPainel } from "./ModalDoPainel";
import "../styles/editorLocalDaLoja.css";

type Props = {
  chave: string;
  produtos: NonNullable<ReturnType<typeof useLojaGerada>["vitrine"]>;
  marca?: StoreBranding | null;
  nome: string;
  banner?: string;
  moeda?: string;
  fechar: () => void;
};
type Pagina = "Início" | "Catálogo" | "Sobre" | "Carrinho" | "Produto" | "Revisão";
type Rascunho = Record<string, string>;

function carregar(chave: string): Rascunho {
  try {
    const salvo = JSON.parse(localStorage.getItem(chave) ?? "{}");
    if (salvo && typeof salvo === "object" && Object.values(salvo).every(v => typeof v === "string")) return salvo;
  } catch {
    return {};
  }
  return {};
}

export function EditorLocalDaLoja({ chave, produtos, marca, nome, banner, moeda, fechar }: Props) {
  const arquivo = `vitrine-local:1:${chave}`;
  const [salvo, salvar] = useState(() => carregar(arquivo));
  const [edicao, definir] = useState(salvo);
  const [pagina, abrir] = useState<Pagina>("Início");
  const [indice, selecionar] = useState(0);
  const [painel, mostrar] = useState(true);
  const [sair, confirmar] = useState(false);
  const [aviso, avisar] = useState("");
  const [carrinho, atualizar] = useState<Record<number, number>>({});
  const tela = useRef<HTMLDivElement>(null);
  const formato = new Intl.NumberFormat("pt-BR", { style: "currency", currency: moeda && /^[A-Z]{3}$/.test(moeda) ? moeda : "USD" });
  const cor = edicao.cor || (marca?.primary_color?.match(/^#[a-f0-9]{6}$/i)?.[0] ?? "#153a42");
  const titulo = edicao.nome ?? nome;
  const chamada = edicao.chamada ?? (marca?.slogan || nome);
  const resumo = edicao.resumo ?? marca?.short_description ?? "";
  const sobre = edicao.sobre ?? (marca?.long_description || resumo);
  const itens = produtos.map((p, i) => ({ ...p, i, nome: edicao[`nome:${p.id}`] ?? p.nome,
    descricao: edicao[`descricao:${p.id}`] ?? p.descricao, preco: edicao[`preco:${p.id}`] ?? p.preco, qtd: carrinho[i] ?? 0 }));
  const produto = itens[indice];
  if (!produto) return null;
  const escolhidos = itens.filter(p => p.qtd > 0);
  const quantidade = escolhidos.reduce((s, p) => s + p.qtd, 0);
  const total = escolhidos.reduce((s, p) => s + Math.round(Number(p.preco) * 100) * p.qtd, 0) / 100;
  const invalido = !titulo.trim() || itens.some(p => !p.nome.trim() || !/^\d{1,7}(\.\d{1,2})?$/.test(p.preco) || Number(p.preco) <= 0);
  const alterado = edicao !== salvo;

  function navegar(destino: Pagina) {
    abrir(destino);
    if (tela.current) tela.current.scrollTop = 0;
  }
  function guardar() {
    try {
      localStorage.setItem(arquivo, JSON.stringify(edicao));
      salvar(edicao);
      avisar("Rascunho salvo neste dispositivo.");
      confirmar(false);
    } catch {
      avisar("Não foi possível salvar neste dispositivo. Mantenha o editor aberto.");
    }
  }
  function campo(rotulo: string, id: string, valor: string, tipo = "text") {
    const props = { className: "input", value: valor, onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => {
      definir({ ...edicao, [id]: e.target.value });
      avisar("");
    } };
    return <label className="block text-sm">{rotulo}
      {tipo === "area" ? <textarea {...props} rows={5} /> : <input {...props} type={tipo} step={tipo === "number" ? "0.01" : undefined} />}
    </label>;
  }
  const revisao = pagina === "Revisão";
  const catalogo = pagina === "Catálogo" || pagina === "Início";
  return createPortal(<ModalDoPainel title="Editar loja" className="editor-vitrine" onClose={() => alterado ? confirmar(true) : fechar()}>
    <div className="barra-vitrine">
      <span role="status">{aviso || (alterado ? "Alterações não salvas" : "Prévia local · sem publicar na Shopify")}</span>
      <button type="button" className="btn-secondary" aria-pressed={painel} onClick={() => mostrar(!painel)}>
        <Pencil size={15} aria-hidden="true" /> {painel ? "Ocultar edição" : "Mostrar edição"}
      </button>
      <button type="button" className="btn-primary" disabled={!alterado || invalido} onClick={guardar}>Salvar rascunho</button>
    </div>
    {sair && <div role="alert" className="barra-vitrine">Descartar alterações não salvas?
      <button type="button" className="btn-secondary" onClick={() => confirmar(false)}>Continuar editando</button>
      <button type="button" className="btn-secondary" onClick={fechar}>Descartar e fechar</button>
    </div>}
    {invalido && <p role="alert" className="px-5 pb-2">Preencha os nomes e os preços positivos com até duas casas decimais.</p>}
    <div className="area-vitrine">
      {painel && <aside className="campos-vitrine">
        <strong>{pagina === "Produto" ? "Editar produto" : "Identidade da loja"}</strong>
        {pagina === "Produto" ? <>
          {campo("Nome do produto", `nome:${produto.id}`, produto.nome)}
          {campo("Preço", `preco:${produto.id}`, produto.preco, "number")}
          {campo("Descrição do produto", `descricao:${produto.id}`, produto.descricao, "area")}
        </> : <>
          {campo("Nome da loja", "nome", titulo)}
          {campo("Cor principal", "cor", cor, "color")}
          {pagina === "Sobre" ? campo("Sobre a loja", "sobre", sobre, "area") : <>
            {campo("Título do banner", "chamada", chamada)}
            {campo("Texto do banner", "resumo", resumo, "area")}
          </>}
          <small>Abra um produto na vitrine para editar nome, descrição e preço.</small>
        </>}
        <button type="button" disabled={!alterado} className="btn-secondary" onClick={() => { definir(salvo); avisar(""); confirmar(false); }}>Desfazer alterações</button>
      </aside>}
      <div className="loja-local" ref={tela} style={{ "--marca-local": cor } as React.CSSProperties}>
        <nav aria-label="Vitrine local">
          <button type="button" onClick={() => navegar("Início")}><strong>{titulo}</strong></button>
          {(["Início", "Catálogo", "Sobre"] as const).map(p => <button type="button" key={p} aria-current={pagina === p ? "page" : undefined} onClick={() => navegar(p)}>{p}</button>)}
          <button type="button" onClick={() => navegar("Carrinho")}><ShoppingBag size={17} aria-hidden="true" /> Carrinho ({quantidade})</button>
        </nav>
        {pagina === "Início" && <div className="capa-local">
          {banner && <img alt="" src={banner} />}
          <div><h2>{chamada}</h2><p>{resumo}</p>
            <button type="button" className="acao-local" onClick={() => navegar("Catálogo")}>Ver catálogo</button>
          </div>
        </div>}
        <div className="conteudo-local">
          {catalogo && <><h2>{pagina === "Início" ? "Em destaque" : "Catálogo"}</h2>
            <div className="grade-local">{itens.slice(0, pagina === "Início" ? 3 : undefined).map(p =>
              <button type="button" key={p.id} onClick={() => { selecionar(p.i); navegar("Produto"); }}>
                {p.capa && <img src={p.capa} loading="lazy" alt="" />}
                <strong>{p.nome}</strong>{formato.format(Number(p.preco))}
              </button>)}</div></>}
          {pagina === "Sobre" && <><h2>Sobre {titulo}</h2><p>{sobre}</p></>}
          {pagina === "Produto" && <div className="produto-local">
            {produto.capa && <img src={produto.capa} alt={produto.nome} />}
            <div><button type="button" onClick={() => navegar("Catálogo")}>← Voltar ao catálogo</button>
              <h2>{produto.nome}</h2><strong>{formato.format(Number(produto.preco))}</strong><p>{produto.descricao}</p>
              <button type="button" className="acao-local" disabled={invalido} onClick={() => {
                atualizar({ ...carrinho, [indice]: produto.qtd + 1 }); navegar("Carrinho");
              }}>Adicionar ao carrinho</button>
            </div>
          </div>}
          {(pagina === "Carrinho" || revisao) && <>
            <h2>{revisao ? "Revisão do pedido" : "Carrinho"}</h2>
            {!quantidade && <p>Seu carrinho está vazio.</p>}
            {escolhidos.map(p => <div className="item-local" key={p.id}>
              <button type="button" onClick={() => { selecionar(p.i); navegar("Produto"); }}>{p.nome}</button>
              {!revisao && <button type="button" aria-label={`Diminuir ${p.nome}`} onClick={() => atualizar({ ...carrinho, [p.i]: p.qtd - 1 })}>−</button>}
              {p.qtd}
              {!revisao && <button type="button" aria-label={`Aumentar ${p.nome}`} onClick={() => atualizar({ ...carrinho, [p.i]: p.qtd + 1 })}>+</button>}
              <strong>{formato.format(Number(p.preco) * p.qtd)}</strong>
            </div>)}
            <p>Total: {formato.format(total)}</p>
            {revisao ? <p>Simulação local. Nenhum pedido ou pagamento será enviado.</p> : quantidade > 0 &&
              <button type="button" className="acao-local" disabled={invalido} onClick={() => navegar("Revisão")}>Revisar pedido</button>}
            <button type="button" className="block py-4" onClick={() => navegar("Catálogo")}>Continuar comprando</button>
          </>}
        </div>
      </div>
    </div>
  </ModalDoPainel>, document.body);
}
