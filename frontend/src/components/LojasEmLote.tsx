import { useEffect, useState } from "react";
import { api, type GeracaoLoja, type Profile } from "../lib/api";
import { publicarLoja } from "../lib/publicacaoLoja";
import { ModalDoPainel } from "./ModalDoPainel";

export type OperacaoLoja = "Gerar loja" | "Publicar loja";
type Linha = { id: string; nome: string; dominio?: string; motivo?: string; versao?: string };

function impedimento(g: GeracaoLoja, publicar: boolean) {
  if (g.controle || g.etapa === "running") return "Em andamento";
  if (g.etapa === "paused") return "Geração pausada";
  if (g.shopify === "publicado") return "Já publicada";
  if (g.desatualizada) return "Atualize a loja no perfil";
  if (!publicar) {
    if (g.etapa === "ready") return "Já gerada";
    if (g.publicando) return "Revise a publicação no perfil";
  } else if (!g.versao || !g.pacote || !((g.etapa === "ready" && g.shopify === "pronto") ||
    (g.etapa === "error" && g.publicando))) return "Loja não pronta para publicação";
}

function dominioLoja(dominio?: string | null) {
  const host = dominio?.trim().toLowerCase().replace(/^https:\/\//, "").replace(/\/+$/, "");
  return host && /^[a-z0-9][a-z0-9-]{0,62}\.myshopify\.com$/.test(host) ? host : undefined;
}

async function gerar({ id, dominio }: Linha) {
  const dados = await api.getUserInfo(id);
  const loja = dados.store_generation;
  if (dominioLoja(dados.logins?.shopify?.apps?.online_store?.domain) !== dominio ||
      loja?.platform !== "shopify" || loja.category !== "info" || loja.format !== "checkout") {
    throw new Error("A configuração mudou. Confira o perfil.");
  }
  if (!loja.enabled) await api.saveUserInfo(id, { ...dados, store_generation: { ...loja, enabled: true } });
  return api.gerarLoja(id);
}

async function conferir({ id, name: nome, trava }: Profile, publicar: boolean, signal: AbortSignal): Promise<Linha> {
  if (trava) return { id, nome, motivo: "Perfil bloqueado" };
  try {
    const { store_generation: loja, logins } = await api.getUserInfo(id);
    if (!loja || (publicar && !loja.enabled) || loja.platform !== "shopify" || loja.category !== "info" || loja.format !== "checkout") {
      return { id, nome, motivo: "Salve a configuração Shopify de infoprodutos com Checkout" };
    }
    const dominio = dominioLoja(logins?.shopify?.apps?.online_store?.domain);
    if (!dominio) return { id, nome, motivo: "Configure o aplicativo Loja Online" };
    const g = await api.statusGeracaoLoja(id, signal);
    return { id, nome, dominio, motivo: impedimento(g, publicar), versao: g.versao };
  } catch {
    return { id, nome, motivo: "Não foi possível verificar a loja" };
  }
}

function resultado(g: GeracaoLoja, publicar: boolean) {
  if (g.shopify === "publicado") return "Publicada";
  if (g.etapa === "running") return g.publicando ? "Publicação em andamento" : "Geração em andamento";
  if (!publicar && g.etapa === "ready") return "Gerada";
  return g.erro || "Confira o andamento no perfil";
}

export function LojasEmLote({ perfis, operacao, fechar }: {
  perfis: Profile[]; operacao: OperacaoLoja; fechar: () => void;
}) {
  const publicar = operacao === "Publicar loja";
  const [selecao] = useState(perfis);
  const [linhas, definir] = useState<Linha[]>([]);
  const [fase, mudar] = useState<"verificando" | "revisao" | "enviando" | "fim">("verificando");
  const mudou = selecao.length !== perfis.length || selecao.some(p => !perfis.some(atual => atual.id === p.id && !!atual.trava === !!p.trava));
  useEffect(() => {
    const controle = new AbortController();
    Promise.all(selecao.map(p => conferir(p, publicar, controle.signal))).then(lista => {
      if (controle.signal.aborted) return;
      definir(lista.map(l => !l.motivo && lista.some(o => o !== l && o.dominio === l.dominio)
        ? { ...l, motivo: "Domínio repetido na seleção" } : l));
      mudar("revisao");
    });
    return () => controle.abort();
  }, [selecao, publicar]);
  const aptas = linhas.filter(l => !l.motivo);
  const enviando = fase === "enviando";
  async function iniciar() {
    if (fase !== "revisao" || mudou || !aptas.length) return;
    mudar("enviando");
    await Promise.all(aptas.map(async linha => {
      const { id, versao } = linha;
      let motivo: string;
      try {
        if (publicar && !versao) throw new Error("Versão indisponível");
        const resposta = publicar && versao ? await publicarLoja(id, versao) : await gerar(linha);
        motivo = resultado(resposta, publicar);
      } catch (erro) {
        motivo = erro instanceof Error ? erro.message : "Falha no envio. Confira o perfil.";
      }
      definir(lista => lista.map(l => l.id === id ? { ...l, motivo } : l));
    }));
    mudar("fim");
  }
  return <ModalDoPainel title={operacao} onClose={() => { if (!enviando) fechar(); }}>
    <div className="corpo-modal campos-modal">
      {fase === "verificando" && <p role="status">Verificando lojas…</p>}
      {fase === "revisao" && <>
        <strong>{aptas.length} de {linhas.length} selecionadas para {publicar ? "publicação" : "geração"}</strong>
        {publicar ? <p>A API da Shopify ativará produtos, trocará o tema e substituirá as políticas de reembolso, entrega, termos de serviço e contato. A privacidade continuará sob controle da Shopify. Endereços e contatos ficarão públicos. Uma falha pode deixar alterações parciais. Confirme que revisou os dados e textos, vinculou os PDFs e testou a entrega digital.</p>
          : <p>A geração será ativada com a configuração salva em cada perfil. A geração pode consumir créditos de IA e criar rascunhos na Shopify. Não publica a loja.</p>}
        {mudou && <p role="alert">A seleção mudou. Feche e confira os perfis.</p>}
      </>}
      {fase === "fim" && <p role="status">Envio encerrado. Acompanhe cada loja na aba Loja do perfil.</p>}
      <ul className="grid gap-3" aria-live="polite">
        {linhas.map(l => <li key={l.id}>
          <strong>{l.nome}</strong>{l.dominio && ` · ${l.dominio}`}
          <div>{l.motivo || (enviando ? "Enviando…" : publicar ? "Pronta para publicar" : "Selecionada para gerar")}</div>
        </li>)}
      </ul>
    </div>
    <footer className="rodape-modal">
      <button type="button" className="btn-secondary" disabled={enviando} onClick={fechar}>{fase === "fim" ? "Concluir" : "Cancelar"}</button>
      {fase === "revisao" && <button type="button" className="btn-primary" disabled={mudou || !aptas.length} onClick={iniciar}>
        {publicar ? "Publicar pela API" : "Iniciar geração"} ({aptas.length})
      </button>}
    </footer>
  </ModalDoPainel>;
}
