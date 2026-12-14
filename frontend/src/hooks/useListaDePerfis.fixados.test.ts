import { act, renderHook } from "@testing-library/react";
import { afterEach, expect, it } from "vitest";
import { readGroups } from "../lib/localGroups";
import { profile } from "../components/ProfileForm.fixture";
import { useListaDePerfis } from "./useListaDePerfis";

afterEach(() => localStorage.clear());

it("fixa antes de paginar e ordenar, persiste ao reabrir e permite desafixar", () => {
  const perfis = Array.from({ length: 10 }, (_, i) => ({ ...profile("stopped"), id: String(i), name: `Perfil ${i}` }));
  const abrir = () => useListaDePerfis(perfis, readGroups(), "", null);
  const { result, unmount } = renderHook(abrir);
  act(() => result.current.setPagina(2));
  act(() => result.current.alternarFixado("9"));
  expect(result.current.paginaAtual).toBe(1);
  expect(result.current.paginaVisivel[0].id).toBe("9");
  act(() => result.current.setOrdem(1));
  expect(result.current.paginaVisivel[0].id).toBe("9");
  unmount();
  const reaberto = renderHook(abrir);
  expect(reaberto.result.current.paginaVisivel[0].id).toBe("9");
  act(() => reaberto.result.current.alternarFixado("9"));
  expect(reaberto.result.current.paginaVisivel[0].id).toBe("0");
  expect(reaberto.result.current.fixados).toEqual([]);
});

it("mantém os filtros mesmo com perfis fixados", () => {
  const perfis = [{ ...profile("stopped"), id: "a", name: "Aurora" }, { ...profile("stopped"), id: "b", name: "Bossa" }];
  const { result } = renderHook(() => useListaDePerfis(perfis, readGroups(), "", null));
  act(() => result.current.alternarFixado("b"));
  act(() => result.current.setQuery("Aurora"));
  expect(result.current.paginaVisivel.map(p => p.id)).toEqual(["a"]);
});
