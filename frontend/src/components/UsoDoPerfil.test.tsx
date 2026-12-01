import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { usoApi, type UsoDoPerfil as Uso } from "../lib/usoApi";
import { UsoDoPerfil } from "./UsoDoPerfil";

afterEach(() => vi.restoreAllMocks());

const LIVRE: Uso = { ligado: true, trava: null, perdida: null, separadas: [] };
const TRAVA = { mac: "Mac de casa", desde: "2026-12-01T09:10:00-03:00", deste_mac: false, mensagem: "Com Mac de casa desde 9:10 (há 3 h)" };

function montar(uso: Uso) {
  vi.spyOn(usoApi, "ler").mockResolvedValue(uso);
  return render(<UsoDoPerfil profileId="p1" status="stopped" />);
}

describe("UsoDoPerfil", () => {
  it("compartilhamento desligado ou perfil livre não mostra nada", async () => {
    const { container } = montar({ ...LIVRE, ligado: false });
    await waitFor(() => expect(usoApi.ler).toHaveBeenCalled());
    expect(container.textContent).toBe("");
  });

  it("perfil com outro Mac mostra Em uso e um menu com Forçar liberação", async () => {
    montar({ ...LIVRE, trava: TRAVA });

    expect(await screen.findByText("Em uso")).toBeTruthy();
    expect(screen.getByText("Com Mac de casa desde 9:10 (há 3 h)")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Mais opções do perfil em uso" }));
    expect(screen.getByRole("menuitem", { name: "Forçar liberação" })).toBeTruthy();
  });

  it("a confirmação diz com quem e desde quando, e só força depois de confirmar", async () => {
    montar({ ...LIVRE, trava: TRAVA });
    const forcar = vi.spyOn(usoApi, "forcar").mockResolvedValue({ ok: true });
    fireEvent.click(await screen.findByRole("button", { name: "Mais opções do perfil em uso" }));

    fireEvent.click(screen.getByRole("menuitem", { name: "Forçar liberação" }));

    const confirmacao = screen.getByRole("alertdialog");
    expect(confirmacao.textContent).toContain("Com Mac de casa desde 9:10 (há 3 h).");
    expect(confirmacao.textContent).toContain("Nada é apagado");
    expect(forcar).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Forçar liberação" }));
    await waitFor(() => expect(forcar).toHaveBeenCalledWith("p1", TRAVA));
  });

  it("Voltar na confirmação não força nada", async () => {
    montar({ ...LIVRE, trava: TRAVA });
    const forcar = vi.spyOn(usoApi, "forcar").mockResolvedValue({ ok: true });
    fireEvent.click(await screen.findByRole("button", { name: "Mais opções do perfil em uso" }));
    fireEvent.click(screen.getByRole("menuitem", { name: "Forçar liberação" }));

    fireEvent.click(screen.getByRole("button", { name: "Voltar" }));

    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(forcar).not.toHaveBeenCalled();
  });

  it("se a trava mudou enquanto a pessoa decidia, mostra o recado do servidor", async () => {
    montar({ ...LIVRE, trava: TRAVA });
    vi.spyOn(usoApi, "forcar").mockRejectedValue(new Error("A trava deste perfil mudou enquanto você decidia."));
    fireEvent.click(await screen.findByRole("button", { name: "Mais opções do perfil em uso" }));
    fireEvent.click(screen.getByRole("menuitem", { name: "Forçar liberação" }));

    fireEvent.click(screen.getByRole("button", { name: "Forçar liberação" }));

    expect(await screen.findByText("A trava deste perfil mudou enquanto você decidia.")).toBeTruthy();
  });

  it("quem perdeu a trava vê o aviso com o navegador aberto", async () => {
    const mensagem =
      "A trava deste perfil foi liberada à força por Mac de casa às 9:10. Ao fechar, o que você fizer vira uma versão separada.";
    vi.spyOn(usoApi, "ler").mockResolvedValue({ ...LIVRE, perdida: { por: "Mac de casa", quando: null, mensagem } });
    render(<UsoDoPerfil profileId="p1" status="running" />);

    expect((await screen.findByRole("alert")).textContent).toBe(mensagem);
  });

  it("versão separada oferece Usar esta versão e Deixar como está", async () => {
    const separada = {
      versao: "ab12cd34",
      quando: "2026-11-30T21:40:00-03:00",
      mac: "Mac do escritório",
      mensagem: "Há uma versão separada, de Mac do escritório, de ontem às 21:40",
    };
    montar({ ...LIVRE, separadas: [separada] });
    const usar = vi.spyOn(usoApi, "usar").mockResolvedValue({ ok: true });
    const deixar = vi.spyOn(usoApi, "deixar").mockResolvedValue({ ok: true });

    expect(await screen.findByText(separada.mensagem)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Usar esta versão" }));
    await waitFor(() => expect(usar).toHaveBeenCalledWith("p1", "ab12cd34"));
    fireEvent.click(screen.getByRole("button", { name: "Deixar como está" }));
    await waitFor(() => expect(deixar).toHaveBeenCalledWith("p1", "ab12cd34"));
  });

  it("Usar esta versão recusado mostra o motivo e a escolha continua à espera", async () => {
    const separada = { versao: "ab12cd34", quando: "", mac: "Mac A", mensagem: "Há uma versão separada, de Mac A" };
    montar({ ...LIVRE, separadas: [separada] });
    vi.spyOn(usoApi, "usar").mockRejectedValue(new Error("Este perfil está aberto neste Mac. Feche-o antes de usar outra versão."));

    fireEvent.click(await screen.findByRole("button", { name: "Usar esta versão" }));

    expect(await screen.findByText(/Feche-o antes de usar outra versão/)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Deixar como está" })).toBeTruthy();
  });
});
