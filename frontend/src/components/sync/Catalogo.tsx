import { Segmentado } from "../Segmentado";
import { CampoBusca } from "../CampoBusca";
import { useRef, useState } from "react";
import { ArrowRight, Package, Plus, Trash2 } from "lucide-react";
import { tema } from "../../lib/temaClocap";
import { ModalDoPainel } from "../ModalDoPainel";
import { Bloco, Campo, Metricas, RodapeSync, Selo, TabelaOperacao } from "./ui";
import { moeda, type Produto, type TelaProps } from "./modelo";

function Editor({ p, fechar, gravar }: { p: Produto; fechar: () => void; gravar: (p: Produto) => void }) {
  const [draft, set] = useState(p),
    [aba, tab] = useState("Geral"),
    [url, imagem] = useState("");
  function campo(k: keyof Omit<Produto, "imagens" | "preco">, label: string) {
    return (
      <Campo key={k} label={label}>
        <input
          className={tema.campo}
          required={k === "titulo"}
          value={draft[k]}
          onChange={(e) => set({ ...draft, [k]: e.target.value })}
        />
      </Campo>
    );
  }
  return (
    <ModalDoPainel title="Editar produto" onClose={fechar} tamanho="amplo">
      <div className="corpo-modal grid gap-5">
        <Segmentado rotulo="Detalhes do produto" className="ui-abas-operacao" itens={["Geral", "Variantes", "Imagens"]} valor={aba} alterar={tab} />
        {aba === "Geral" && (
          <>
            {campo("titulo", "Título")}
            <Campo label="Descrição">
              <textarea
                className={tema.campo + " min-h-20 py-2"}
                value={draft.descricao}
                onChange={(e) => set({ ...draft, descricao: e.target.value })}
              />
            </Campo>
            <div className="grid gap-3 sm:grid-cols-2">
              {campo("marca", "Fornecedor")}
              {campo("tipo", "Tipo de produto")}
              {campo("handle", "Handle")}
              {campo("tags", "Tags")}
            </div>
          </>
        )}
        {aba === "Variantes" && (
          <Bloco titulo={"Variante padrão · " + p.id}>
            <div className="grid gap-3 sm:grid-cols-2">
              <Campo label="Preço">
                <input
                  className={tema.campo}
                  type="number"
                  min="0"
                  step=".01"
                  value={draft.preco}
                  onChange={(e) => set({ ...draft, preco: Math.max(0, Number(e.target.value)) })}
                />
              </Campo>
              {campo("comparar", "Preço de comparação")}
              {campo("sku", "SKU")}
              {campo("codigo", "Código de barras")}
            </div>
          </Bloco>
        )}
        {aba === "Imagens" && (
          <>
            <div className="flex flex-wrap gap-3">
              {draft.imagens.map((src, i) => (
                <img className="h-20 rounded-lg" key={i} src={src} alt={draft.titulo} />
              ))}
            </div>
            <Campo label="URL da imagem">
              <input className={tema.campo} value={url} onChange={(e) => imagem(e.target.value)} />
            </Campo>
            <button
              className={tema.botaoSecundario}
              disabled={!/^https?:\/\/\S+$/i.test(url.trim())}
              onClick={() => {
                set({ ...draft, imagens: [...draft.imagens, url.trim()] });
                imagem("");
              }}
            >
              Adicionar imagem
            </button>
          </>
        )}
      </div>
      <RodapeSync fechar={fechar}>
        <button
          disabled={!draft.titulo.trim()}
          className={tema.botaoPrimario}
          onClick={() => gravar(draft)}
        >
          Salvar
        </button>
      </RodapeSync>
    </ModalDoPainel>
  );
}
export function Produtos({ dados, salvar, op }: TelaProps) {
  const [lado, trocar] = useState("Vitrine"),
    [q, buscar] = useState(""),
    [edit, editar] = useState<Produto | null>(null);
  const origem = lado === "Vitrine",
    lista = origem ? dados.vitrine : (dados.catalogos[dados.ativo] ?? []);
  const filtrados = lista.filter((p) => (p.titulo + " " + p.handle).toLowerCase().includes(q.toLowerCase()));
  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Segmentado rotulo="Origem dos produtos" className="ui-abas-operacao" itens={["Vitrine", "Checkout"]} valor={lado} alterar={trocar} />
        <CampoBusca rotulo="Buscar produto" valor={q} alterar={buscar} />
      </div>
      <p className="text-sm text-[#687080]">
        {origem ? op.vitrine?.nome || "Site externo" : dados.ativo} · {filtrados.length} produtos
      </p>
      <div className="ui-produtos-sync grid grid-cols-[repeat(auto-fill,minmax(min(100%,220px),1fr))] gap-4">
        {filtrados.map((p) => (
          <button
            key={p.id}
            onClick={() => editar(p)}
            className={tema.cartao + " overflow-hidden text-left transition-shadow hover:shadow-md"}
          >
            {p.imagens[0] ? (
              <img src={p.imagens[0]} className="h-32 w-full object-cover" alt="" />
            ) : (
              <Package className="m-4" />
            )}
            <div>
              <span className="text-xs text-[#687080]">{p.tipo}</span>
              <h2 className="font-semibold">{p.titulo}</h2>
              <div className="flex justify-between text-sm">
                <small>1 variante</small>
                <strong className="ml-auto text-right">{moeda(p.preco)}</strong>
              </div>
            </div>
          </button>
        ))}
      </div>
      {!filtrados.length && <p>Nenhum produto encontrado.</p>}
      {edit && (
        <Editor
          p={edit}
          fechar={() => editar(null)}
          gravar={(p) => {
            const nova = lista.map((x) => (x.id === p.id ? p : x));
            salvar(
              origem
                ? { ...dados, vitrine: nova }
                : { ...dados, catalogos: { ...dados.catalogos, [dados.ativo]: nova } },
            );
            editar(null);
          }}
        />
      )}
    </>
  );
}
export function Mapeamento({ dados, salvar }: TelaProps) {
  const [q, buscar] = useState(""),
    [modal, abrir] = useState(""),
    [origem, v] = useState(""),
    [destino, c] = useState("");
  const arquivo = useRef<HTMLInputElement>(null),
    [mensagem, avisar] = useState("");
  const lista = dados.mapas[dados.ativo] ?? [],
    nome = (id: string) => dados.vitrine.find((p) => p.id === id)?.titulo ?? "Variante " + id;
  const filtrados = lista.filter((m) =>
    [nome(m.origem), m.origem, m.destino].join(" ").toLowerCase().includes(q.toLowerCase()),
  );
  function alterar(nova: typeof lista) {
    salvar({ ...dados, mapas: { ...dados.mapas, [dados.ativo]: nova } });
    abrir("");
  }
  function exportar() {
    const linhas = lista.map((m) =>
      ['"' + nome(m.origem).replaceAll('"', '""') + '"', m.origem, m.destino].join(","),
    );
    const url = URL.createObjectURL(
      new Blob([["produto,vitrineId,checkoutId", ...linhas].join("\n")], { type: "text/csv;charset=utf-8" }),
    );
    const link = document.createElement("a");
    link.href = url;
    link.download = "mapeamento.csv";
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  async function importar(file: File) {
    try {
      const nova = [...lista];
      for (const linha of (await file.text()).split(/\r?\n/)) {
        const ids = linha.match(/,\s*"?(\d+)"?\s*,\s*"?(\d+)"?\s*$/);
        if (ids && !nova.some((m) => m.origem === ids[1])) nova.push({ origem: ids[1]!, destino: ids[2]! });
      }
      alterar(nova);
      avisar(nova.length - lista.length + " vínculo(s) importado(s).");
    } catch {
      avisar("Não foi possível ler o CSV.");
    }
  }
  return (
    <>
      <div className="flex flex-wrap justify-between gap-2">
        <CampoBusca rotulo="Buscar por título ou ID" valor={q} alterar={buscar} />
        <button
          className={tema.botaoPrimario}
          onClick={() => {
            v("");
            c("");
            abrir("novo");
          }}
        >
          <Plus size={16} />
          Novo mapeamento
        </button>
        <button className={tema.botaoSecundario} onClick={exportar}>
          Exportar CSV
        </button>
        <button className={tema.botaoSecundario} onClick={() => arquivo.current?.click()}>
          Importar CSV
        </button>
        <input
          ref={arquivo}
          type="file"
          accept=".csv,text/csv"
          hidden
          onChange={(e) => {
            const file = e.target.files?.[0];
            e.target.value = "";
            if (file) void importar(file);
          }}
        />
      </div>
      {mensagem && <p role="status">{mensagem}</p>}
      <Bloco titulo={"Variantes mapeadas · " + lista.length}>
        <TabelaOperacao nome="Mapeamentos de variantes">
          <table className="w-full text-right">
            <thead>
              <tr>
                <th scope="col" className="text-left">Produto</th>
                <th scope="col" className="text-right">Vitrine ID</th>
                <th scope="col" className="text-right">Checkout ID</th>
                <th scope="col" className="text-right">Ações</th>
              </tr>
            </thead>
            <tbody>
              {filtrados.map((m) => (
                <tr key={m.origem} className="border-t border-[#eaecf0]">
                  <th scope="row" className="text-left font-medium">{nome(m.origem)}</th>
                  <td>{m.origem}</td>
                  <td>{m.destino}</td>
                  <td className="w-px">
                    <button
                      className={tema.botaoIcone + " ml-auto"}
                      aria-label={"Excluir vínculo " + m.origem}
                      onClick={() => abrir(m.origem)}
                    >
                      <Trash2 size={15} />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </TabelaOperacao>
        {!filtrados.length && <p>Nenhum vínculo encontrado.</p>}
      </Bloco>
      {modal && (
        <ModalDoPainel
          title={modal === "novo" ? "Novo mapeamento" : "Excluir mapeamento"}
          tamanho="compacto"
          onClose={() => abrir("")}
        >
          {modal === "novo" ? (
            <>
              <div className="corpo-modal grid gap-4">
                {[
                  ["ID da variante na vitrine", origem, v],
                  ["ID da variante no checkout", destino, c],
                ].map(([label, val, set]) => (
                  <Campo key={String(label)} label={String(label)}>
                    <input
                      className={tema.campo}
                      inputMode="numeric"
                      value={String(val)}
                      onChange={(e) => (set as typeof v)(e.target.value.trim())}
                    />
                  </Campo>
                ))}
                {lista.some((m) => m.origem === origem) && <p>Esta variante já tem um vínculo.</p>}
              </div>
              <RodapeSync fechar={() => abrir("")}>
                <button
                  className={tema.botaoPrimario}
                  disabled={
                    !/^\d+$/.test(origem) || !/^\d+$/.test(destino) || lista.some((m) => m.origem === origem)
                  }
                  onClick={() => alterar([...lista, { origem, destino }])}
                >
                  Salvar mapeamento
                </button>
              </RodapeSync>
            </>
          ) : (
            <>
              <div className="corpo-modal grid gap-4">
                <p>Excluir o vínculo de {nome(modal)} nesta prévia?</p>
              </div>
              <RodapeSync fechar={() => abrir("")}>
                <button
                  className={tema.botaoPerigo}
                  onClick={() => alterar(lista.filter((m) => m.origem !== modal))}
                >
                  Confirmar exclusão
                </button>
              </RodapeSync>
            </>
          )}
        </ModalDoPainel>
      )}
    </>
  );
}
export function Comparacao({ dados }: TelaProps) {
  const [q, buscar] = useState("");
  const checkout = dados.catalogos[dados.ativo] ?? [],
    mapas = dados.mapas[dados.ativo] ?? [];
  const pares = dados.vitrine.map((p) => ({
    p,
    c: checkout.find((c) => mapas.some((m) => m.origem === p.id && m.destino === c.id)),
  }));
  const ligados = pares.filter((x) => x.c),
    filtrados = pares.filter(({ p, c }) =>
      (p.titulo + " " + (c?.titulo ?? "")).toLowerCase().includes(q.toLowerCase()),
    );
  return (
    <>
      <Metricas
        valores={[
          ["Vitrine", pares.length],
          ["Checkout", checkout.length],
          ["Mapeados", ligados.length],
          ["Sem mapa", pares.length - ligados.length],
          ["Preço diferente", ligados.filter((x) => x.c?.preco !== x.p.preco).length],
        ]}
      />
      <CampoBusca rotulo="Buscar produto" valor={q} alterar={buscar} />
      {filtrados.map(({ p, c }) => (
        <div key={p.id} className={tema.cartao + " p-4"}>
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <strong>{p.titulo}</strong>
            <Selo cor={!c ? "cinza" : c.preco !== p.preco ? "amarelo" : "verde"}>
              {!c ? "Sem mapa" : c.preco !== p.preco ? "Preço diferente" : "Mapeado"}
            </Selo>
          </div>
          <div className="ui-comparacao grid items-center gap-3">
            {[p, c].map((prod, i) => (
              <div key={i} className="contents">
                {i === 1 && <ArrowRight size={16} />}
                <div className="rounded-lg bg-[#f6f7fa] p-3 text-sm">
                  <small>{i ? "Checkout" : "Vitrine"}</small>
                  <p>{prod?.titulo ?? "Sem correspondência"}</p>
                  {prod && <b className="block text-right tabular-nums">{moeda(prod.preco)}</b>}
                </div>
              </div>
            ))}
          </div>
        </div>
      ))}
      {!filtrados.length && <p>Nenhum produto encontrado.</p>}
    </>
  );
}
