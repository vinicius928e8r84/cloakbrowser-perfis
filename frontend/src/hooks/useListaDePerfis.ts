import { useEffect, useState } from "react";
import type { Profile } from "../lib/api";
import { type LocalGroups } from "../lib/localGroups";

const chaveDosFixados = "cloakbrowser.home.pinned.v1";

function lerFixados(): string[] {
  try {
    const salvos: unknown = JSON.parse(localStorage.getItem(chaveDosFixados) || "[]");
    return Array.isArray(salvos) ? salvos.filter((id): id is string => typeof id === "string") : [];
  } catch { return []; }
}

const regioes = new Intl.DisplayNames("pt-BR", { type: "region" });

function localizacao(perfil: Profile) {
  try {
    const codigo = perfil.locale && new Intl.Locale(perfil.locale.replace("_", "-")).region;
    if (codigo) return regioes.of(codigo) || codigo;
  } catch {
    return "Não definida";
  }
  return "Não definida";
}

export function useListaDePerfis(profiles: Profile[], local: LocalGroups, group: string, subdivision: string | null, escopo: "perfis" | "grupos" | "tudo" = "tudo", trash = false) {
  const [fixados, setFixados] = useState(lerFixados);
  const [aba, setAba] = useState<"todos" | "abertos" | "fechados">("todos");
  const [ordem, setOrdem] = useState(0);
  const [pagina, setPagina] = useState(1);
  const [grade, setGrade] = useState(false);
  const [query, setQuery] = useState("");
  const [escolhida, setTagFilter] = useState<string | null>(null);
  const [batch, setBatch] = useState(false);
  const [checked, setChecked] = useState<string[]>([]);
  const semGrupo = new Set([...(local.ownedPersonalProfiles ?? []), ...(local.sharedPersonalProfiles ?? [])]);
  const integrantes = profiles.filter(p => {
    if (escopo === "perfis" && !trash) return semGrupo.has(p.id);
    if (group) return local.membership[p.id] === group;
    return escopo !== "grupos" || !!local.membership[p.id];
  });
  const active = integrantes.filter(p => !p.archived_at);
  const archived = integrantes.filter(p => p.archived_at);
  const disponiveis = group ? local.tags[group] ?? [] : Object.values(local.tags).flat();
  const tags = Array.from(new Map([...disponiveis, ...(trash ? archived : active).flatMap(p => p.tags)].map(tag => [tag.tag, tag])).values());
  const tagFilter = tags.some(t => t.tag === escolhida) ? escolhida : null;
  const search = query.trim().toLocaleLowerCase("pt-BR");
  const origem = (trash ? archived : active).filter(p => !subdivision || local.subdivisionMembership[p.id] === subdivision);
  const visible = origem.filter(p =>
    (!tagFilter || p.tags.some(({ tag }) => tag === tagFilter)) &&
    [p.name, p.notes, localizacao(p), ...p.tags.map(({ tag }) => tag)].some(value => value?.toLocaleLowerCase("pt-BR").includes(search)),
  );
  const porAba = visible.filter(p => aba === "todos" || (aba === "abertos") === (p.status === "running"));
  if (ordem) porAba.sort((a, b) => ordem * a.name.localeCompare(b.name, "pt-BR", { numeric: true }));
  if (!trash) porAba.sort((a, b) => Number(fixados.includes(b.id)) - Number(fixados.includes(a.id)));
  const porPagina = grade ? 6 : 7;
  const totalDePaginas = Math.max(1, Math.ceil(porAba.length / porPagina));
  const paginaAtual = Math.min(pagina, totalDePaginas);
  const paginaVisivel = porAba.slice((paginaAtual - 1) * porPagina, paginaAtual * porPagina);
  const visibleIds = paginaVisivel.map(p => p.id);
  const selectedProfiles = paginaVisivel.filter(p => checked.includes(p.id));
  const allChecked = paginaVisivel.length > 0 && selectedProfiles.length === paginaVisivel.length;

  useEffect(() => {
    setPagina(1);
  }, [query, tagFilter, aba, group, subdivision, trash, ordem, grade]);
  useEffect(() => {
    setChecked([]);
    setBatch(false);
  }, [paginaAtual, query, tagFilter, aba, group, subdivision, trash, ordem, grade]);
  useEffect(() => {
    if (selectedProfiles.length !== checked.length) setChecked(selectedProfiles.map(p => p.id));
    if (!selectedProfiles.length) setBatch(false);
  }, [selectedProfiles.length, checked.length]);

  function alternarFixado(id: string) {
    const novos = fixados.includes(id) ? fixados.filter(atual => atual !== id) : [...fixados, id];
    localStorage.setItem(chaveDosFixados, JSON.stringify(novos));
    setFixados(novos);
    setPagina(1);
    setChecked([]);
  }

  function limpar() {
    setQuery("");
    setTagFilter(null);
    setAba("todos");
    setPagina(1);
    setChecked([]);
    setBatch(false);
  }
  return {
    fixados, alternarFixado, ordem, setOrdem, aba, setAba, setPagina, grade, setGrade, query, setQuery, tagFilter, setTagFilter,
    batch, setBatch, checked, setChecked, active, archived, tags, search, visible, porAba, porPagina,
    totalDePaginas, paginaAtual, paginaVisivel, visibleIds, selectedProfiles, allChecked, limpar,
  };
}
