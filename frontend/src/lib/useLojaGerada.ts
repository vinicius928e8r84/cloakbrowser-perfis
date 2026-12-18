import { useEffect, useState } from "react";
import { api, camposGeraveisBranding, imagensDeBranding, request, urlGeracaoLoja,
  type GeracaoLoja, type ImagemBranding, type StoreBranding, type StoreProduct } from "./api";

type Produto = { handle: string; titulo: string; descricao?: string[]; kind: string; variantes: [{ preco: number }] };
export type Post = { titulo: string; legenda: string; hashtags: string[]; imagem: string };
export type ImagemSocial = { nome: string; id: string };
type Loja = {
  marca?: StoreBranding;
  imagens?: Partial<Record<ImagemBranding, string>>;
  produtos?: StoreProduct[];
  vitrine?: { id: string; nome: string; preco: string; capa?: string; descricao: string }[];
  chaveLocal?: string;
  titulos?: string[];
  posts?: Post[];
  sociais?: ImagemSocial[];
  aviso?: string;
};

async function carregar(id: string, nome: string, handles: string, signal: AbortSignal): Promise<Loja> {
  const arquivos = await api.arquivosDaLoja(id, signal);
  const pastas = [...new Set(arquivos.map(a => a.pastas[0]).filter(p => p?.startsWith(`Loja · ${nome} · `)))];
  for (const pasta of pastas) {
    const itens = arquivos.filter(a => a.pastas[0] === pasta && a.pastas.length === 2);
    function url(secao: string, arquivo: string | RegExp) {
      const item = itens.find(a => a.pastas[1] === secao && (typeof arquivo === "string" ? a.nome === arquivo : arquivo.test(a.nome)));
      return item && urlGeracaoLoja(id, `/arquivos/${encodeURIComponent(item.id)}`);
    }
    const ler = <T,>(grupo: string, arquivo: string) => {
      const caminho = url(grupo, arquivo);
      return caminho ? request<T>(caminho, { signal, cache: "no-store" }).catch(() => undefined) : undefined;
    };
    const catalogo = await ler<{ produtos: Produto[] }>("Produtos", "produtos.json");
    if (handles && catalogo && JSON.stringify(catalogo.produtos.map(p => p.handle)) !== handles) continue;
    if (pastas.length > 1 && (!handles || !catalogo)) continue;
    const [dados, posts] = await Promise.all([ler<StoreBranding>("Marca", "marca.json"), ler<Post[]>("Redes Sociais", "plano.json")]);
    const campos: (keyof StoreBranding)[] = [...camposGeraveisBranding, "generated_brand", "generated_niche"];
    const marca: StoreBranding | undefined = dados && Object.fromEntries(campos.filter(c => dados[c] != null).map(c => [c, dados[c]]));
    const imagens: Loja["imagens"] = {};
    for (const [chave] of imagensDeBranding) {
      const base = chave === "hero-desktop" ? "hero" : chave;
      imagens[chave] = url("Marca", new RegExp(`^${base}\\.(png|jpe?g|webp)$`, "i"));
    }
    const capas = arquivos.filter(a => a.pastas[0] === pasta && a.pastas[1] === "Produtos" && a.pastas[2] === "Imagens" && a.nome === "capa.png");
    const vitrine = catalogo?.produtos.map((p, i) => {
      const capa = capas.find(a => a.pastas[3]?.startsWith(`${String(i + 1).padStart(2, "0")} - `));
      return { id: p.handle, nome: p.titulo, preco: String(p.variantes[0].preco),
        descricao: p.descricao?.join("\n\n") ?? "", capa: capa && urlGeracaoLoja(id, `/arquivos/${encodeURIComponent(capa.id)}`) };
    });
    const produtos = catalogo?.produtos.map(p => ({ id: p.handle, name: p.titulo, quantity: 1,
      kind: p.kind === "guia" ? "guide" : p.kind, price: String(p.variantes[0].preco) }));
    const sociais = itens.filter(a => a.pastas[1] === "Redes Sociais" && /^publicacao-\d{2}-[a-f0-9]+\.png$/.test(a.nome));
    return { vitrine, chaveLocal: url("Produtos", "produtos.json"), marca, posts, sociais, imagens, produtos, aviso: !marca || !posts || !produtos ? "Alguns arquivos da loja não estão disponíveis." : undefined };
  }
  throw new Error("Pacote não identificado");
}

export function useLojaGerada(id: string | undefined, status: GeracaoLoja | null): Loja {
  const [atual, definir] = useState<{ chave: string; loja: Loja }>();
  const nome = status?.marca;
  const handles = status?.produtos?.length ? JSON.stringify(status.produtos.map(p => p.handle)) : "";
  const chave = status && (status.etapa === "ready" || status.pacote && status.etapa === "error")
    ? JSON.stringify([id, status.versao, nome, handles]) : "";
  useEffect(() => {
    if (!chave || !id || !nome) return;
    const controle = new AbortController();
    carregar(id, nome, handles, controle.signal).catch(() => ({ aviso: "Não consegui carregar os arquivos desta loja." }))
      .then(loja => { if (!controle.signal.aborted) definir({ chave, loja }); });
    return () => controle.abort();
  }, [chave, id, nome, handles]);
  if (!chave) return {};
  const loja = atual?.chave === chave ? atual.loja : {};
  return { ...loja, titulos: status?.produtos?.map(p => p.titulo), marca: { generated_brand: nome, generated_niche: status?.nicho, ...loja.marca } };
}
