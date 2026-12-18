import { storeBrandingColors, storeBrandingGroups, type CampoGeravelBranding, type StoreBranding, type StoreProduct } from "../lib/api";
import type { ImagemSocial, Post } from "../lib/useLojaGerada";
import { ImagensSociais } from "./ImagensSociais";
import { CampoComAcoes, EntradaComAcoes } from "./CampoComAcoes";

export function Dado({ rotulo, valor, mudar, longo, ...props }: {
  rotulo: string; valor: string; mudar: (valor: string) => void; longo?: boolean;
  onBlur?: () => void; pattern?: string; required?: boolean; type?: string; maxLength?: number; placeholder?: string;
}) {
  return longo ? <CampoComAcoes rotulo={rotulo} valor={valor}>{id =>
    <textarea id={id} className="input" rows={3} value={valor} required={props.required} onChange={e => mudar(e.target.value)} />}
  </CampoComAcoes> : <EntradaComAcoes {...props} className="input" autoComplete="off" rotulo={rotulo} value={valor}
    onChange={e => mudar(e.target.value)} />;
}

export function MarcaGerada({ marca, alterar }: {
  marca: StoreBranding; alterar: (campo: CampoGeravelBranding, valor: string | string[]) => void;
}) {
  const cores = marca.secondary_colors?.length ? marca.secondary_colors : [""];
  function cor(rotulo: string, valor: string, mudar: (novo: string) => void) {
    return <div key={rotulo} className="flex items-end gap-2">
      <input type="color" aria-label={`Escolher cor ${rotulo}`} value={/^#[\da-f]{6}$/i.test(valor) ? valor : "#000000"}
        className="mb-1 size-8 shrink-0 cursor-pointer" onChange={e => mudar(e.target.value)} />
      <div className="min-w-0 flex-1"><Dado rotulo={rotulo} valor={valor} mudar={mudar} pattern="#[0-9a-fA-F]{6}" maxLength={7} required /></div>
    </div>;
  }
  return <div className="space-y-4">
    <section className="bloco-painel"><h3>Cores da marca</h3>
      <div className="grid gap-3 sm:grid-cols-2">
        {storeBrandingColors.map(([campo, rotulo]) => cor(rotulo, marca[campo] ?? "", v => alterar(campo, v)))}
        {cores.map((valor, i) => cor(`Secundária ${i + 1}`, valor, v => alterar("secondary_colors", cores.map((c, n) => n === i ? v : c))))}
      </div>
    </section>
    {storeBrandingGroups.map(([grupo, campos]) => <section key={grupo} className="bloco-painel">
      <h3>{grupo}</h3><div className="grid gap-3 sm:grid-cols-2">
        {campos.map(([campo, rotulo, tipo]) => <div key={campo} className={tipo === "textarea" ? "sm:col-span-2" : ""}>
          <Dado rotulo={rotulo} valor={marca[campo] ?? ""} longo={tipo === "textarea"} mudar={v => alterar(campo, v)} />
        </div>)}
      </div>
    </section>)}
  </div>;
}

export function CatalogoGerado({ itens, moeda, alterar }: {
  itens: StoreProduct[]; moeda: string; alterar: (itens: StoreProduct[]) => void;
}) {
  return <div className="space-y-3">{itens.map((item, i) => {
    const mudar = (novo: Partial<StoreProduct>) => alterar(itens.map((p, n) => n === i ? { ...p, ...novo } : p));
    const tipo = item.kind === "guide" ? "Guia" : item.kind === "combo" ? "Combo" : item.kind;
    return <section className="grid gap-3 rounded-xl border border-border p-3 sm:grid-cols-3" key={item.id}>
      <div className="sm:col-span-3"><Dado rotulo={`Nome do produto ${i + 1}`} valor={item.name} mudar={name => mudar({ name })} /></div>
      <Dado rotulo={`Tipo do produto ${i + 1}`} valor={tipo} required mudar={v => mudar({ kind: v.toLowerCase() === "guia" ? "guide" : v.toLowerCase() === "combo" ? "combo" : v })} />
      <Dado rotulo={`Preço (${moeda}) · ${i + 1}`} valor={item.price} required pattern="[0-9]+([.,][0-9]{1,2})?" mudar={v => mudar({ price: v.replace(",", ".") })} />
      <Dado rotulo={`Quantidade · ${i + 1}`} valor={String(item.quantity ?? "")} required pattern="[1-9][0-9]?" mudar={v => { if (/^\d{0,2}$/.test(v)) mudar({ quantity: v ? Number(v) : null }); }} />
      <button className="btn-secondary" type="button" onClick={() => alterar(itens.filter((_, n) => i !== n))}>Remover produto {i + 1}</button>
    </section>;
  })}</div>;
}

const prefixo = "plano-redes-v1:";
export function PlanoGerado({ posts, salvo, alterar, perfilId, versao, imagens }: {
  posts: Post[]; salvo?: string; alterar: (v: string) => void;
  perfilId?: string; versao?: string; imagens?: ImagemSocial[];
}) {
  let plano = posts;
  if (salvo?.startsWith(prefixo)) {
    try {
      const lista = JSON.parse(salvo.slice(prefixo.length));
      if (Array.isArray(lista) && lista.length === posts.length && lista.every(p => Array.isArray(p?.hashtags))) plano = lista;
    } catch { /* Mantém o plano original. */ }
  }
  return <ImagensSociais perfilId={perfilId} versao={versao} plano={plano} imagens={imagens}>
    {plano.map((post, i) => {
      const mudar = (novo: Partial<Post>) => alterar(prefixo + JSON.stringify(plano.map((p, n) => n === i ? { ...p, ...novo } : p)));
      return <section className="space-y-2 rounded-lg border border-border p-3" key={i}>
        <Dado rotulo={`Título da publicação ${i + 1}`} valor={post.titulo} mudar={titulo => mudar({ titulo })} />
        <Dado rotulo={`Legenda ${i + 1}`} valor={post.legenda ?? ""} longo mudar={legenda => mudar({ legenda })} />
        <Dado rotulo={`Hashtags ${i + 1}`} valor={post.hashtags.join(" ")} mudar={v => mudar({ hashtags: v.split(" ") })} />
        <Dado rotulo={`Imagem ${i + 1}`} valor={post.imagem ?? ""} longo mudar={imagem => mudar({ imagem })} />
      </section>;
    })}
  </ImagensSociais>;
}
