import { act, renderHook, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { loteApi } from "../lib/loteApi";
import { item, lote } from "../lib/loteFalso";
import { useLote } from "./useLote";

afterEach(() => vi.restoreAllMocks());

const TERMINADO = lote([item({ perfil_id: "a", estado: "contou" })], { ativo: false, terminou: true });

describe("useLote", () => {
  it("fica invisível sem lote", async () => {
    vi.spyOn(loteApi, "ler").mockResolvedValue({ existe: false, ativo: false, itens: [] });

    const { result } = renderHook(() => useLote());

    await waitFor(() => expect(loteApi.ler).toHaveBeenCalled());
    expect(result.current.visivel).toBe(false);
    expect(result.current.avisoAoSair).toBe("");
  });

  it("tira o resumo do topo ao dispensar, e um lote novo volta a aparecer", async () => {
    vi.spyOn(loteApi, "ler").mockResolvedValue(TERMINADO);
    vi.spyOn(loteApi, "iniciar").mockResolvedValue(lote([item({ perfil_id: "b", estado: "aquecendo" })]));
    const { result } = renderHook(() => useLote());
    await waitFor(() => expect(result.current.visivel).toBe(true));

    act(() => result.current.dispensar());
    expect(result.current.visivel).toBe(false);

    await act(() => result.current.iniciar(["b"]));
    expect(result.current.visivel).toBe(true);
    expect(result.current.avisoAoSair).toContain("lote de aquecimento andando");
  });

  it("repassa o estado de cada perfil para a lista", async () => {
    vi.spyOn(loteApi, "ler").mockResolvedValue(TERMINADO);

    const { result } = renderHook(() => useLote());

    await waitFor(() => expect(result.current.paraALista.itens.a?.estado).toBe("contou"));
  });
});
