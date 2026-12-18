import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { atualizacaoApi, emAndamento, type EstadoDaAtualizacao } from "../lib/atualizacaoApi";
import { AtualizacaoAutomatica } from "./AtualizacaoAutomatica";
import { AvisoDeAtualizacao } from "./AvisoDeAtualizacao";

const parado: EstadoDaAtualizacao = {
  ligado: true,
  automatica: true,
  aplicando: false,
  manager: { fase: "em_dia", versao: null, mensagem: "", progresso: null },
  navegador: { fase: "em_dia", versao: null, mensagem: "", progresso: null },
};

const esperando: EstadoDaAtualizacao = {
  ...parado,
  manager: {
    fase: "pronta",
    versao: "1.1.0",
    mensagem: "O Manager 1.1.0 já foi baixado e conferido. Entra quando os perfis fecharem.",
    progresso: null,
  },
};

afterEach(() => vi.restoreAllMocks());

describe("AtualizacaoAutomatica", () => {
  it("vem ligada, mostra o estado das duas peças e grava a escolha", async () => {
    vi.spyOn(atualizacaoApi, "estado").mockResolvedValue(esperando);
    const gravar = vi.spyOn(atualizacaoApi, "gravar").mockResolvedValue({ ...esperando, automatica: false });
    render(<AtualizacaoAutomatica />);

    const caixa = (await screen.findByLabelText("Atualizar este Mac sozinho")) as HTMLInputElement;
    expect(caixa.checked).toBe(true);
    expect(screen.getByText(/Entra quando os perfis fecharem/)).toBeTruthy();
    expect(screen.getByText("Em dia.")).toBeTruthy();
    fireEvent.click(caixa);
    await waitFor(() => expect(gravar).toHaveBeenCalledWith(false));
    await waitFor(() => expect(caixa.checked).toBe(false));
    expect(screen.queryByRole("button", { name: "Conferir agora" })).toBeNull();
  });

  it("Conferir agora pede a conferência ao Manager", async () => {
    vi.spyOn(atualizacaoApi, "estado").mockResolvedValue(parado);
    const conferir = vi.spyOn(atualizacaoApi, "conferir").mockResolvedValue(parado);
    render(<AtualizacaoAutomatica />);

    fireEvent.click(await screen.findByRole("button", { name: "Conferir agora" }));
    await waitFor(() => expect(conferir).toHaveBeenCalledTimes(1));
  });

  it("mostra em português o erro do servidor", async () => {
    vi.spyOn(atualizacaoApi, "estado").mockResolvedValue(parado);
    vi.spyOn(atualizacaoApi, "gravar").mockRejectedValue(new Error("Não consegui guardar."));
    render(<AtualizacaoAutomatica />);

    fireEvent.click(await screen.findByLabelText("Atualizar este Mac sozinho"));
    expect((await screen.findByRole("alert")).textContent).toContain("Não consegui guardar.");
  });
});

describe("AvisoDeAtualizacao", () => {
  it("oferece instalação manual sem Tailscale e envia a versão exibida", async () => {
    const oferta = { versao: "2.0.1", notas: "Novo painel", url: "", obrigatoria: false, beta: false };
    vi.spyOn(atualizacaoApi, "estado").mockResolvedValue({ ...parado, ligado: false, automatica: false, distribuido: true, instalavel: true, oferta });
    const instalar = vi.spyOn(atualizacaoApi, "instalar").mockResolvedValue(parado);
    render(<AvisoDeAtualizacao />);
    fireEvent.click(await screen.findByRole("button", { name: "Atualizar agora" }));
    expect(instalar).toHaveBeenCalledWith("2.0.1");
  });

  it("consulta o Vinicius sem disparar instalação", async () => {
    vi.spyOn(atualizacaoApi, "estado").mockResolvedValue(parado);
    vi.spyOn(atualizacaoApi, "vinicius").mockResolvedValue({ versao: "aaa", notas: "Correção externa", url: "/commits" });
    const instalar = vi.spyOn(atualizacaoApi, "instalar");
    render(<AtualizacaoAutomatica />);
    fireEvent.click(await screen.findByText("Consultar novidades do Vinicius"));
    expect(await screen.findByText("Correção externa")).toBeTruthy();
    expect(instalar).not.toHaveBeenCalled();
  });

  it("avisa quando há atualização baixada esperando ou em andamento", async () => {
    vi.spyOn(atualizacaoApi, "estado").mockResolvedValue(esperando);
    render(<AvisoDeAtualizacao />);
    expect((await screen.findByRole("status")).textContent).toContain("Entra quando os perfis fecharem");
  });

  it("não mostra nada quando está tudo em dia, desligado ou com a automática desligada", async () => {
    const estado = vi.spyOn(atualizacaoApi, "estado").mockResolvedValue(parado);
    render(<AvisoDeAtualizacao />);
    await waitFor(() => expect(estado).toHaveBeenCalled());
    expect(screen.queryByRole("status")).toBeNull();
    expect(emAndamento({ ...esperando, ligado: false })).toBe(false);
    expect(emAndamento({ ...esperando, automatica: false })).toBe(false);
    expect(emAndamento(esperando)).toBe(true);
  });
});
