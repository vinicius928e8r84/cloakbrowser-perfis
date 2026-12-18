import { ChevronRight, ExternalLink, Pencil } from "lucide-react";
import { useState } from "react";
import { EntradaComAcoes } from "./CampoComAcoes";
import type { GeracaoLoja, StoreBranding, StoreGeneration } from "../lib/api";
import type { useLojaGerada } from "../lib/useLojaGerada";
import { VerificacaoDaLoja } from "./VerificacaoDaLoja";

type Props = {
  geracao: GeracaoLoja | null;
  config: StoreGeneration;
  gerada: ReturnType<typeof useLojaGerada>;
  marca?: StoreBranding | null;
  conteudo: boolean;
  setAba: (aba: "Produtos" | "Contato") => void;
  onChange: (config: StoreGeneration) => void;
};

function linkDaLoja(geracao: GeracaoLoja | null) {
  const tema = geracao?.tema_url?.match(/^(https:\/\/[a-z0-9-]+\.myshopify\.com)\/admin\/themes\/(\d+)\/editor$/i);
  if (!tema) return;
  if (geracao?.shopify === "publicado") return `${tema[1]}/`;
  if (geracao?.shopify === "pronto") return `${tema[1]}/?preview_theme_id=${tema[2]}`;
}

function SenhaDaLoja() {
  const [senha, definir] = useState("");
  const [erro, avisar] = useState(false);
  async function colar() {
    try {
      definir((await navigator.clipboard.readText()).replace(/[\r\n]/g, ""));
      avisar(false);
    } catch {
      avisar(true);
    }
  }
  return (
    <div className="relative mb-4">
      <EntradaComAcoes rotulo="Senha da loja" className="input" type="password" value={senha}
        placeholder="Opcional · não será salva" autoComplete="new-password" spellCheck={false}
        onChange={event => { definir(event.target.value); avisar(false); }} onKeyDown={event => {
          if (event.key === "Enter") event.preventDefault();
        }} />
      <button type="button" className="absolute right-0 top-0 text-xs font-medium hover:underline"
        aria-label="Colar senha da loja" onClick={colar}>Colar</button>
      {erro && <p role="status" className="mt-1 text-xs">Clique no campo e cole com ⌘ V ou Ctrl V.</p>}
    </div>
  );
}

export function PreviaDaLoja({ geracao, gerada, config, marca, conteudo, setAba, onChange }: Props) {
  const info = config.store_info;
  const { imagens } = gerada;
  const nome = (!info?.random_brand && info?.brand?.trim()) || marca?.generated_brand || geracao?.marca || "Nome a definir";
  const nicho = (!info?.random_niche && info?.niche) || marca?.generated_niche || geracao?.nicho;
  const paleta = [marca?.primary_color || "#103776", marca?.accent_color || "#387ef2",
    marca?.secondary_colors?.[0] || "#aad8fc", marca?.background_color || "#f6f7fa"];
  const total = info?.use_default_products === false ? info.product_catalog?.length ?? 0 : gerada.produtos?.length;
  const link = linkDaLoja(geracao);
  const banner = imagens?.["hero-desktop"] || imagens?.["hero-mobile"] || imagens?.colecao;
  return (
    <aside className="grid min-w-0 content-start gap-4">
    <VerificacaoDaLoja info={info} onChange={verification => onChange({
      ...config, store_info: { ...info, verification, verification_count: verification.verified.count },
    })} />
    <section className="bloco-painel">
      <h3>Prévia da loja</h3>
      <div className="relative my-4 h-[120px] w-full overflow-hidden rounded-xl bg-surface-2">
        <img key={banner} className="size-full object-cover" alt={banner ? `Banner da loja ${nome}` : ""}
          src={banner || "/lojas/paisagem-0.svg"} onError={event => { event.currentTarget.hidden = true; }} />
      </div>
      <div className="mb-4 grid grid-cols-2 gap-2">
        <button type="button" className="btn-secondary inline-flex items-center justify-center gap-2" disabled>
          <Pencil size={16} aria-hidden="true" /> Editar loja
        </button>
        {link ? <a href={link} target="_blank" rel="noopener noreferrer" title="Abrir loja em nova aba"
          className="btn-primary inline-flex items-center justify-center gap-2">
          <ExternalLink size={16} aria-hidden="true" /> Ver loja
        </a> : <button type="button" className="btn-primary" disabled>Ver loja</button>}
      </div>
      <SenhaDaLoja key={geracao?.tema_url} />
      <strong>{nome}</strong>
      <p className="mt-1 text-[13px] text-[#717885]">{nicho}</p>
      <div className="mt-4 flex gap-3" aria-label="Paleta de cores">{paleta.map((cor, i) =>
        <span key={i} className="size-7 rounded-full border border-border" style={{ backgroundColor: cor }} title={cor} />)}</div>
    </section>
    {conteudo && <section className="bloco-painel">
      <h3>Conteúdo</h3>
      <button type="button" className="linha-painel" aria-label="Ver catálogo de produtos" onClick={() => setAba("Produtos")}>
        <span>Produtos<small>{total === undefined ? "Padrão" : `${total} no catálogo`}</small></span>
        <ChevronRight size={15} />
      </button>
      <button type="button" className="linha-painel" aria-label="Ver canais de contato" onClick={() => setAba("Contato")}>
        <span>Contato<small>Canais de contato</small></span><ChevronRight size={15} />
      </button>
    </section>}
    </aside>
  );
}
