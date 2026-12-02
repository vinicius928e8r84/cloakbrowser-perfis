import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { rotuloDaSubida, subidaApi } from "../lib/subidaApi";
import { SubidaDosPerfis } from "./SubidaDosPerfis";
import { EstadoNaLista } from "./EstadoDoCatalogo";
import type { Profile } from "../lib/api";

afterEach(() => vi.restoreAllMocks());

const parado = { ativo: false, posicao: 0, total: 0, atual: null, aguardando: 0, erro: null };

describe("SubidaDosPerfis", () => {
  it("mostra 'Enviando perfis: 3 de 12' no topo enquanto sobe", async () => {
    vi.spyOn(subidaApi, "estado").mockResolvedValue({ ...parado, ativo: true, posicao: 3, total: 12, atual: "Loja 3" });
    render(<SubidaDosPerfis />);

    expect(await screen.findByText(/Enviando perfis: 3 de 12/)).toBeTruthy();
    expect(rotuloDaSubida(3, 12)).toBe("Enviando perfis: 3 de 12");
  });

  it("com o servidor fora, diz que os perfis seguem aguardando", async () => {
    vi.spyOn(subidaApi, "estado").mockResolvedValue({ ...parado, aguardando: 2, erro: "Não consegui falar com o servidor agora." });
    render(<SubidaDosPerfis />);

    expect(await screen.findByText("Não consegui falar com o servidor agora.")).toBeTruthy();
  });

  it("sem nada subindo e sem nada aguardando não mostra nada", async () => {
    const estado = vi.spyOn(subidaApi, "estado").mockResolvedValue(parado);
    const { container } = render(<SubidaDosPerfis />);

    await vi.waitFor(() => expect(estado).toHaveBeenCalled());
    expect(container.textContent).toBe("");
  });
});

describe("EstadoNaLista", () => {
  it("marca o perfil que ainda não foi enviado", () => {
    render(<EstadoNaLista profile={{ id: "p1", name: "Loja", aguardando_envio: true } as Profile} />);

    expect(screen.getByText("Aguardando envio")).toBeTruthy();
  });
});
