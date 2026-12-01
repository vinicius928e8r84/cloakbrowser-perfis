import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { emprestimoApi, rotuloDoEnvioAoSair } from "../lib/emprestimoApi";
import type { Profile } from "../lib/api";
import { EnviandoPerfis } from "./EnviandoPerfis";
import { EnviosDoEmprestimo } from "./EnviosDoEmprestimo";

afterEach(() => vi.restoreAllMocks());

const perfis = [{ id: "p1", name: "Loja BR 07" }] as Profile[];
const vazio = { pendentes: [], enviando: [], encerrando: null, avisos: [] };

describe("rotuloDoEnvioAoSair", () => {
  it("fala no singular e no plural", () => {
    expect(rotuloDoEnvioAoSair(1)).toBe("Enviando 1 perfil…");
    expect(rotuloDoEnvioAoSair(3)).toBe("Enviando 3 perfis…");
  });
});

describe("EnviosDoEmprestimo", () => {
  it("mostra o perfil não enviado e deixa mandar agora", async () => {
    const estado = vi.spyOn(emprestimoApi, "estado").mockResolvedValue({ ...vazio, pendentes: ["p1"] });
    const enviar = vi.spyOn(emprestimoApi, "enviarAgora").mockResolvedValue({ enviado: true });
    render(<EnviosDoEmprestimo profiles={perfis} />);

    expect(await screen.findByText(/Loja BR 07: Não enviado — tentando de novo/)).toBeTruthy();
    estado.mockResolvedValue(vazio);
    fireEvent.click(screen.getByRole("button", { name: "Enviar agora" }));

    expect(enviar).toHaveBeenCalledWith("p1");
    await waitFor(() => expect(screen.queryByText(/Não enviado/)).toBeNull());
  });

  it("mostra o motivo quando o envio agora não deu certo", async () => {
    vi.spyOn(emprestimoApi, "estado").mockResolvedValue({ ...vazio, pendentes: ["p1"] });
    vi.spyOn(emprestimoApi, "enviarAgora").mockRejectedValue(new Error("Não consegui enviar agora."));
    render(<EnviosDoEmprestimo profiles={perfis} />);

    fireEvent.click(await screen.findByRole("button", { name: "Enviar agora" }));

    expect(await screen.findByText("Não consegui enviar agora.")).toBeTruthy();
    expect(screen.getByText(/Não enviado — tentando de novo/)).toBeTruthy();
  });

  it("avisa o perfil que não abriu sozinho e deixa fechar o aviso", async () => {
    vi.spyOn(emprestimoApi, "estado").mockResolvedValue({
      ...vazio,
      avisos: ["Não abri Loja BR 07: está com Mac do escritório."],
    });
    render(<EnviosDoEmprestimo profiles={perfis} />);

    expect(await screen.findByText("Não abri Loja BR 07: está com Mac do escritório.")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Fechar" }));

    expect(screen.queryByText(/Não abri/)).toBeNull();
  });

  it("sem nada a dizer (compartilhamento desligado) não mostra nada", async () => {
    const estado = vi.spyOn(emprestimoApi, "estado").mockResolvedValue(vazio);
    const { container } = render(<EnviosDoEmprestimo profiles={perfis} />);

    await waitFor(() => expect(estado).toHaveBeenCalled());
    expect(container.innerHTML).toBe("");
  });
});

describe("EnviandoPerfis", () => {
  it("mostra quantos perfis envia e avisa quando o Manager já saiu", async () => {
    vi.spyOn(emprestimoApi, "estado").mockRejectedValue(new TypeError("Failed to fetch"));
    const terminou = vi.fn();
    render(<EnviandoPerfis quantos={2} onTerminou={terminou} />);

    expect(screen.getByText("Enviando 2 perfis…")).toBeTruthy();
    await waitFor(() => expect(terminou).toHaveBeenCalled(), { timeout: 3000 });
  });
});
