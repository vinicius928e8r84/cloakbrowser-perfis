import { caminhoConexoes, type CadastroShopify } from "./NovaConexao";
import { useEffect, useState } from "react";
import { useItensPorPerfil } from "../hooks/useItensPorPerfil";
import { api, request, loginFields, type Profile, type StoreGeneration } from "../lib/api";

export const plataformas = ["Shopify", "Site web"] as const;
export const formatos = { checkout: "Checkout", vitrine: "Vitrine" };
type Conexao = { nomeConexao?: string | null; cadastrada?: boolean; versao?: string; plataforma: typeof plataformas[number]; redirect?: boolean; formatoPerfil?: StoreGeneration["format"]; formato?: StoreGeneration["format"]; dominio?: string };

async function conexoesDoPerfil(id: string): Promise<Conexao[]> {
  const { store_generation, logins, nome_conexao, formato_conexao } = await api.getUserInfo(id);
  const loja = store_generation?.enabled ? store_generation : null;
  const conexoes: Conexao[] = [];
  const apps = Object.values(logins?.shopify?.apps ?? {});
  const redirect = logins?.shopify?.apps?.redirect;
  const dominio = redirect?.domain?.trim() || apps.find(app => app?.domain?.trim())?.domain;
  if (loja?.platform === "shopify" || loginFields.some(([campo]) => logins?.shopify?.[campo]?.trim()) ||
    apps.some(app => app && Object.values(app).some(valor => valor?.trim()))) {
    conexoes.push({ nomeConexao: nome_conexao, plataforma: "Shopify", redirect: !!(redirect?.domain?.trim() && redirect.client_id?.trim() && redirect.client_secret?.trim()),
      formatoPerfil: store_generation?.platform === "shopify" ? store_generation.format : formato_conexao ?? undefined, formato: store_generation?.platform === "shopify" ? store_generation.format : formato_conexao ?? undefined, dominio });
  }
  if (loja?.platform === "web") {
    conexoes.push({ plataforma: "Site web", formato: loja.format, dominio: loja.store_info?.marketing_channels?.domain ?? undefined });
  }
  return conexoes;
}

export function useConexoes(perfis: Profile[]) {
  const { itens, carregando, falhas, recarregar } = useItensPorPerfil(perfis, conexoesDoPerfil);
  const [cadastros, setCadastros] = useState<CadastroShopify[]>([]);
  const [desvinculados, setDesvinculados] = useState<string[] | null>(null);
  const [erro, setErro] = useState(false);
  const [revisao, setRevisao] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    request<{ cadastros: CadastroShopify[]; desvinculados: string[] }>(caminhoConexoes + "?incluir_desvinculados=true", { signal: controller.signal }).then(lista => {
      if (!controller.signal.aborted) { setCadastros(lista.cadastros); setDesvinculados(lista.desvinculados); setErro(false); }
    }).catch(() => { if (!controller.signal.aborted) setErro(true); });
    return () => controller.abort();
  }, [revisao]);
  const linhas = perfis.flatMap(perfil => {
    const cadastro = cadastros.find(c => c.perfil === perfil.id);
    const existentes = (itens.get(perfil.id) ?? []).filter(c => !(c.plataforma === "Shopify" && (cadastro || (desvinculados === null ? c.redirect : desvinculados.includes(perfil.id)))));
    if (cadastro) existentes.push({ nomeConexao: itens.get(perfil.id)?.find(c => c.plataforma === "Shopify")?.nomeConexao, cadastrada: true, versao: cadastro.versao, plataforma: "Shopify", formato: cadastro.formato, dominio: cadastro.dominio });
    return existentes.map(c => ({ ...c, id: perfil.id, nome: c.nomeConexao || perfil.name }));
  });
  for (const c of cadastros.filter(c => !c.perfil)) linhas.push({
    cadastrada: true, versao: c.versao, plataforma: "Shopify", formato: c.formato, dominio: c.dominio, id: "", nome: c.nome || c.dominio,
  });
  const opcoes = perfis.flatMap(p => {
    const c = itens.get(p.id)?.find(c => c.redirect);
    return c ? [{ id: p.id, nome: p.name, formato: c.formatoPerfil, cadastrado: cadastros.some(r => r.perfil === p.id) }] : [];
  });
  return { linhas, opcoes, carregando, falhas, recarregar, setCadastros, erro, setRevisao };
}
