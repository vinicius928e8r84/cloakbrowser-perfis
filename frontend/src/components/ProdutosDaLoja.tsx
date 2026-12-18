import { CatalogoGerado } from "./DadosGerados";
import { EditorDeProduto } from "./EditorDeProduto";
import { Pencil, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import type { StoreInfo, StoreProduct } from "../lib/api";

const tipos = {
  guide: "Guia (individual)",
  combo: "Combo (inclui guias)",
};

const produtosPadrao: StoreProduct[] = [
  [20, 40, 40, 60, 80].map((price, index): StoreProduct => ({
    id: index === 2 ? "guide-40-2" : `guide-${price}`, name: "", kind: "guide", price: String(price), quantity: 1,
  })),
  [100, 150, 200].map((price): StoreProduct => ({
    id: `combo-${price}`, name: "", kind: "combo", price: String(price), quantity: 1,
  })),
].flat();

type DadosProdutos = Pick<StoreInfo, "use_default_products" | "product_catalog" | "product_types" | "products">;

interface Props {
  pronta?: boolean;
  gerados?: StoreProduct[];
  titulos?: string[];
  dados?: DadosProdutos | null;
  disabled: boolean;
  moeda: string;
  onChange: (alteracao: DadosProdutos) => void;
}

export function ProdutosDaLoja({ pronta, gerados, titulos, dados, disabled, moeda, onChange }: Props) {
  const [adicionar, setAdicionar] = useState<"menu" | "tipo" | null>(null);
  const [nomeTipo, setNomeTipo] = useState("");
  const [sync, setSync] = useState(false);
  const [edicao, editarProduto] = useState<StoreProduct>();
  const padrao = dados?.use_default_products ?? true;
  const catalogo = dados?.product_catalog;
  const itens = padrao ? gerados ?? produtosPadrao : catalogo ?? produtosPadrao;
  const [editados, setEditados] = useState<Set<string>>(new Set());
  let posicao = 0;
  const nomes = itens.map(item => {
    const inicio = posicao;
    posicao += item.quantity ?? 0;
    return titulos?.slice(inicio, posicao) ?? [];
  });
  const exibidos = itens.flatMap((item, i) => {
    const lista = nomes[i] ?? [];
    if (item.name || editados.has(item.id) || !lista.length || lista.length !== item.quantity) return [item];
    return lista.map((name, n) => ({ ...item, name, quantity: 1, id: lista.length === 1 ? item.id : `${item.id}-${n}` }));
  });
  const tiposExtras = dados?.product_types ?? [];
  const formatar = /^[A-Z]{3}$/.test(moeda)
    ? new Intl.NumberFormat("pt-BR", { style: "currency", currency: moeda, minimumFractionDigits: 0 })
    : null;
  const opcoesTipo = new Map(Object.entries(tipos));
  for (const tipo of [...tiposExtras, ...(catalogo ?? []).map(({ kind }) => kind)]) {
    if (!opcoesTipo.has(tipo)) opcoesTipo.set(tipo, tipo);
  }
  const novoTipo = nomeTipo.trim();
  const tipoExiste = Array.from(opcoesTipo).some(([id, nome]) =>
    [id, nome].some((valor) => valor.toLocaleLowerCase("pt-BR") === novoTipo.toLocaleLowerCase("pt-BR")));

  function editar(id: string, campos: Partial<StoreProduct>) {
    onChange({ product_catalog: itens.map((item) => item.id === id ? { ...item, ...campos } : item) });
  }

  function criarTipo() {
    if (disabled || !novoTipo || tipoExiste) return;
    onChange({ product_types: [...tiposExtras, novoTipo] });
    setNomeTipo("");
    setAdicionar(null);
  }

  return (
    <>
      <section className="bloco-painel catalogo-loja">
        <div className="cabecalho-catalogo">
          <h2>Produtos</h2>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" role="switch" aria-label="Padrão de produtos" checked={padrao}
              onChange={(event) => {
                setAdicionar(null);
                onChange({
                  use_default_products: event.target.checked,
                  product_catalog: event.target.checked ? catalogo : catalogo ?? gerados ?? produtosPadrao,
                });
              }} />
            Padrão
          </label>
        </div>
        {pronta ? <CatalogoGerado moeda={moeda} itens={exibidos} alterar={product_catalog => {
          setEditados(new Set(product_catalog.map(p => p.id)));
          onChange({ use_default_products: false, product_catalog });
        }} /> :
        <div className="lista-catalogo">
          <table aria-label="Produtos da loja" data-padrao={padrao} className="w-full text-left tabular-nums">
            <thead>
              <tr>
                <th scope="col" className="px-2.5 py-1">Nome</th>
                <th scope="col" className="px-2.5 py-1">Tipo</th>
                <th scope="col" className="px-2.5 py-1 text-right">Preço ({moeda})</th>
                <th scope="col" className="px-2.5 py-1 text-right">Produtos neste preço</th>
                <th scope="col" className="px-2.5 py-1 text-right">Ações</th>
              </tr>
            </thead>
            <tbody>
              {itens.map((item, indice) => (
                <tr key={item.id}>
                  <td className="px-2.5 py-1" data-campo="Nome">
                    {padrao ? <span className="break-words">{item.name || nomes[indice]?.[0] || "A gerar"}</span> : (
                      <input className="input min-w-28" aria-label={`Nome do produto ${indice + 1}`}
                        placeholder="A gerar" value={item.name || (!editados.has(item.id) && item.quantity === 1 ? nomes[indice]?.[0] ?? "" : "")}
                        onChange={event => {
                          setEditados(anteriores => new Set(anteriores).add(item.id));
                          editar(item.id, { name: event.target.value });
                        }} />
                    )}
                    {!padrao && titulos && (item.quantity ?? 0) > 1 && <ul className="mt-1 text-xs">
                      {nomes[indice]?.map(nome => <li key={nome}>{nome}</li>)}
                    </ul>}
                  </td>
                  <td className="px-2.5 py-1" data-campo="Tipo" aria-label={padrao ? opcoesTipo.get(item.kind) : undefined}>
                    {padrao ? <>
                      <span className="tipo-completo">{opcoesTipo.get(item.kind)}</span>
                      <span className="tipo-resumido" aria-hidden="true">{item.kind === "guide" ? "Guia individual" : "Combo de guias"}</span>
                    </> : (
                      <select className="input min-w-36" aria-label={`Tipo do produto ${indice + 1}`}
                        value={item.kind} onChange={(event) => editar(item.id, { kind: event.target.value })}>
                        {Array.from(opcoesTipo, ([id, nome]) => <option key={id} value={id}>{nome}</option>)}
                      </select>
                    )}
                  </td>
                  <td className="px-2.5 py-1 text-right" data-campo={`Preço (${moeda})`}>
                    {padrao ? <>
                      <span className="valor-tabela">{item.price}</span>
                      <span className="valor-resumido">{formatar?.format(Number(item.price)) ?? moeda + " " + item.price}</span>
                    </> : (
                      <input className="input min-w-20 text-right tabular-nums" aria-label={`Preço do produto ${indice + 1}`}
                        type="number" min="0" step="0.01" value={item.price}
                        onChange={(event) => editar(item.id, { price: event.target.value })} />
                    )}
                  </td>
                  <td className="px-2.5 py-1 text-right" data-campo="Quantidade">
                    {padrao ? <>
                      {item.quantity}<span className="unidade-resumida">{item.quantity === 1 ? " unidade" : " unidades"}</span>
                    </> : (
                      <input className="input min-w-16 text-right tabular-nums" aria-label={`Quantidade do produto ${indice + 1}`}
                        type="number" min="1" step="1" value={item.quantity ?? ""}
                        onChange={(event) => editar(item.id, { quantity: event.target.value ? event.target.valueAsNumber : null })} />
                    )}
                  </td>
                  <td className="acoes-produto text-right">
                    <button type="button" aria-label={"Editar produto " + (indice + 1)} className="ui-icone"
                      disabled={disabled} onClick={() => editarProduto(item)}><Pencil size={15} /></button>
                    {!padrao && <button type="button" aria-label={`Remover produto ${indice + 1}`} className="ui-icone remover-produto"
                        onClick={() => onChange({ product_catalog: itens.filter(({ id }) => id !== item.id) })}>
                        <Trash2 aria-hidden="true" className="h-4 w-4" />
                      </button>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {edicao && <EditorDeProduto produto={edicao} tipos={opcoesTipo} moeda={moeda}
            fechar={() => editarProduto(undefined)} salvar={novo => onChange({
              use_default_products: false,
              product_catalog: itens.map(item => item.id === novo.id ? novo : item),
            })} />}
          {!itens.length && <p className="px-2.5 py-3 text-sm text-gray-400">Nenhum produto adicionado.</p>}
        </div>}
        {(!padrao || pronta) && (
          <div className="mt-3 space-y-2">
            <button type="button" className="btn-secondary inline-flex items-center gap-2" aria-expanded={adicionar !== null}
              onClick={() => setAdicionar(adicionar ? null : "menu")}>
              <Plus aria-hidden="true" className="h-4 w-4" />
              Adicionar
            </button>
            {adicionar === "menu" && (
              <div data-expansao="" className="flex flex-wrap gap-2">
                <button type="button" className="btn-secondary" onClick={() => {
                  onChange({ use_default_products: false, product_catalog: [...(pronta ? exibidos : itens), { id: crypto.randomUUID(), name: "", kind: "guide", price: "", quantity: 1 }] });
                  setAdicionar(null);
                }}>
                  Adicionar produto
                </button>
                <button type="button" className="btn-secondary" onClick={() => setAdicionar("tipo")}>Adicionar tipo</button>
              </div>
            )}
            {adicionar === "tipo" && (
              <div data-expansao="" className="flex flex-wrap items-end gap-2">
                <label className="min-w-36 flex-1">
                  <span className="label">Nome do tipo</span>
                  <input autoFocus className="input" value={nomeTipo} onChange={(evento) => setNomeTipo(evento.target.value)}
                    onKeyDown={(evento) => {
                      if (evento.key === "Enter") {
                        evento.preventDefault();
                        criarTipo();
                      }
                    }} />
                </label>
                <button type="button" className="btn-secondary" disabled={!novoTipo || tipoExiste} onClick={criarTipo}>
                  Criar tipo
                </button>
                {tipoExiste && <p role="status" className="w-full text-xs text-gray-400">Esse tipo já existe.</p>}
              </div>
            )}
          </div>
        )}
      </section>
      <label className="mt-3 flex items-center gap-2 text-sm text-slate-200">
        <input type="checkbox" role="switch" checked={sync}
          onChange={(evento) => setSync(evento.target.checked)} />
        Sync
      </label>
      {dados?.products && <p className="mt-3 whitespace-pre-wrap text-sm text-gray-400">{dados.products}</p>}
    </>
  );
}
