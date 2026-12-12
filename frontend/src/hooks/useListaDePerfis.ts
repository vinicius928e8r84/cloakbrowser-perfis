import { useEffect, useState } from "react";
import type { Profile } from "../lib/api";
import { general, type LocalGroups } from "../lib/localGroups";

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

export function useListaDePerfis(profiles: Profile[], local: LocalGroups, group: string, subdivision: string | null) {
  const [aba, setAba] = useState<"todos" | "abertos" | "fechados">("todos");
  const [ordem, setOrdem] = useState(0);
  const [pagina, setPagina] = useState(1);
  const [grade, setGrade] = useState(false);
  const [query, setQuery] = useState("");
  const [tagFilter, setTagFilter] = useState<string | null>(null);
  const [pais, setPais] = useState("");
  const [trash, setTrash] = useState(false);
  const [batch, setBatch] = useState(false);
  const [checked, setChecked] = useState<string[]>([]);
  const integrantes = profiles.filter(p => !group || (local.membership[p.id] ?? general) === group);
  const active = integrantes.filter(p => !p.archived_at);
  const archived = integrantes.filter(p => p.archived_at);
  const disponiveis = group ? local.tags[group] ?? [] : Object.values(local.tags).flat();
  const tags = Array.from(new Map([...disponiveis, ...(trash ? archived : active).flatMap(p => p.tags)].map(tag => [tag.tag, tag])).values());
  const search = query.trim().toLocaleLowerCase("pt-BR");
  const origem = (trash ? archived : active).filter(p => !subdivision || local.subdivisionMembership[p.id] === subdivision);
  const paises = [...new Set(origem.map(localizacao))].sort((a, b) => a.localeCompare(b, "pt-BR"));
  const visible = origem.filter(p =>
    (!pais || localizacao(p) === pais) &&
    (!tagFilter || p.tags.some(({ tag }) => tag === tagFilter)) &&
    [p.name, p.notes, localizacao(p), ...p.tags.map(({ tag }) => tag)].some(value => value?.toLocaleLowerCase("pt-BR").includes(search)),
  );
  const porAba = visible.filter(p => aba === "todos" || (aba === "abertos") === (p.status === "running"));
  if (ordem) porAba.sort((a, b) => ordem * a.name.localeCompare(b.name, "pt-BR", { numeric: true }));
  const porPagina = grade ? 6 : 7;
  const totalDePaginas = Math.max(1, Math.ceil(porAba.length / porPagina));
  const paginaAtual = Math.min(pagina, totalDePaginas);
  const paginaVisivel = porAba.slice((paginaAtual - 1) * porPagina, paginaAtual * porPagina);
  const visibleIds = paginaVisivel.map(p => p.id);
  const selectedProfiles = paginaVisivel.filter(p => checked.includes(p.id));
  const allChecked = paginaVisivel.length > 0 && selectedProfiles.length === paginaVisivel.length;

  useEffect(() => {
    setPagina(1);
  }, [query, tagFilter, pais, aba, group, subdivision, trash, ordem, grade]);
  useEffect(() => {
    setChecked([]);
    setBatch(false);
  }, [paginaAtual, query, tagFilter, pais, aba, group, subdivision, trash, ordem, grade]);
  useEffect(() => {
    if (selectedProfiles.length !== checked.length) setChecked(selectedProfiles.map(p => p.id));
    if (!selectedProfiles.length) setBatch(false);
  }, [selectedProfiles.length, checked.length]);

  function limpar() {
    setQuery("");
    setPais("");
    setTagFilter(null);
    setAba("todos");
    setPagina(1);
    setChecked([]);
    setBatch(false);
  }
  return {
    ordem, setOrdem, aba, setAba, setPagina, grade, setGrade, query, setQuery, tagFilter, setTagFilter, pais, setPais, trash, setTrash,
    batch, setBatch, checked, setChecked, active, archived, tags, search, paises, visible, porAba, porPagina,
    totalDePaginas, paginaAtual, paginaVisivel, visibleIds, selectedProfiles, allChecked, limpar,
  };
}
