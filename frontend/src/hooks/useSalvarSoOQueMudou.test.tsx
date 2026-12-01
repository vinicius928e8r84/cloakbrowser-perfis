import { act, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Profile } from "../lib/api";
import { useProfiles } from "./useProfiles";
import { useSalvarSoOQueMudou } from "./useSalvarSoOQueMudou";

const ANTES = {
  id: "p1",
  name: "Loja",
  proxy: null,
  notes: null,
  tags: [],
  launch_args: [],
  screen_width: 1920,
} as unknown as Profile;

const FORMULARIO = { name: "Loja", proxy: null, notes: null, tags: [], launch_args: [], screen_width: 1920 };

afterEach(() => vi.unstubAllGlobals());

describe("salvar só o que o usuário mudou", () => {
  it("não desfaz o que o outro Mac mudou enquanto o formulário estava aberto", async () => {
    const update = vi.fn().mockResolvedValue(ANTES);
    const { result, rerender } = renderHook(({ selected }) => useSalvarSoOQueMudou("p1", selected, update), {
      initialProps: { selected: ANTES },
    });

    rerender({ selected: { ...ANTES, name: "Loja nova", proxy: "http://p:1" } });
    await act(async () => {
      await result.current({ ...FORMULARIO, notes: "nota de B" });
    });

    expect(update).toHaveBeenCalledWith("p1", { notes: "nota de B" });
  });

  it("manda no PUT só o campo mudado", async () => {
    const corpos: unknown[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string, opcoes?: RequestInit) => {
        if (opcoes?.method === "PUT") corpos.push(JSON.parse(String(opcoes.body)));
        const corpo = url.includes("catalogo") ? { ligado: false, servidor: false, mensagem: null } : [];
        return new Response(JSON.stringify(opcoes?.method === "PUT" ? ANTES : corpo), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }),
    );
    const { result } = renderHook(() => {
      const { update } = useProfiles();
      return useSalvarSoOQueMudou("p1", ANTES, update);
    });

    await act(async () => {
      await result.current({ ...FORMULARIO, notes: "nota de B" });
    });

    expect(corpos).toEqual([{ notes: "nota de B" }]);
  });

  it("não chama o servidor quando nada mudou e compara listas pelo conteúdo", async () => {
    const update = vi.fn();
    const { result } = renderHook(() => useSalvarSoOQueMudou("p1", ANTES, update));

    const ok = await result.current({ ...FORMULARIO, tags: [], launch_args: [] });

    expect(ok).toBe(true);
    expect(update).not.toHaveBeenCalled();
  });

  it("depois de salvar, o campo salvo vira a nova base e não é mandado de novo", async () => {
    const update = vi.fn().mockResolvedValue(ANTES);
    const { result } = renderHook(() => useSalvarSoOQueMudou("p1", ANTES, update));

    await act(async () => {
      await result.current({ ...FORMULARIO, notes: "a" });
    });
    await act(async () => {
      await result.current({ ...FORMULARIO, notes: "a", proxy: "http://p:1" });
    });

    expect(update.mock.calls).toEqual([
      ["p1", { notes: "a" }],
      ["p1", { proxy: "http://p:1" }],
    ]);
  });
});
