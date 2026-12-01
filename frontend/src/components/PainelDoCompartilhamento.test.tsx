import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  compartilhamentoApi,
  type SituacaoDoCompartilhamento,
} from "../lib/compartilhamentoApi";
import { PainelDoCompartilhamento } from "./PainelDoCompartilhamento";

const DOIS_MACS: SituacaoDoCompartilhamento = {
  ligado: true,
  servidor: true,
  filevault: "ligado",
  disco: { percentual: 40, aviso: null },
  senha_refeita: null,
  macs: [
    { id: "aaa", nome: "Mac do escritório", desde: "2026-11-20T10:00:00+00:00", este: true, fora: false, fora_em: null },
    { id: "bbb", nome: "Mac de casa", desde: "2026-11-25T10:00:00+00:00", este: false, fora: false, fora_em: null },
  ],
};

function abrir(situacao: SituacaoDoCompartilhamento = DOIS_MACS) {
  const conferir = vi.spyOn(compartilhamentoApi, "conferir").mockResolvedValue(situacao);
  render(<PainelDoCompartilhamento />);
  return conferir;
}

afterEach(() => vi.restoreAllMocks());

describe("PainelDoCompartilhamento", () => {
  it("lista os Macs que entraram, com nome e data, e marca este Mac", async () => {
    abrir();

    const escritorio = (await screen.findByText("Mac do escritório")).closest("li")!;
    const casa = screen.getByText("Mac de casa").closest("li")!;

    expect(escritorio.textContent).toContain("este Mac");
    expect(escritorio.textContent).toContain("entrou em 20/11/2026");
    expect(casa.textContent).toContain("entrou em 25/11/2026");
    expect(screen.getByRole("heading", { name: "Macs que entraram" })).toBeTruthy();
  });

  it("só oferece Tirar um Mac nos outros Macs", async () => {
    abrir();
    await screen.findByText("Mac de casa");

    const botoes = screen.getAllByRole("button", { name: /Tirar um Mac/ });

    expect(botoes).toHaveLength(1);
    expect(botoes[0].getAttribute("aria-label")).toBe("Tirar um Mac: Mac de casa");
  });

  it("Tirar um Mac pede confirmação, marca como fora e mostra qual aparelho tirar na rede privada", async () => {
    const conferir = abrir();
    const tirar = vi.spyOn(compartilhamentoApi, "tirar").mockResolvedValue({
      id: "bbb",
      nome: "Mac de casa",
      instrucao:
        'O Manager só marcou Mac de casa como fora. Agora, no painel da rede privada, procure "mac-de-casa" e remova-o.',
    });
    fireEvent.click(await screen.findByRole("button", { name: /Tirar um Mac/ }));

    expect(screen.getByText(/Nenhum perfil é apagado/)).toBeTruthy();
    expect(tirar).not.toHaveBeenCalled();
    conferir.mockResolvedValue({
      ...DOIS_MACS,
      macs: DOIS_MACS.macs!.map((m) =>
        m.id === "bbb" ? { ...m, fora: true, fora_em: "2026-12-01T12:00:00+00:00" } : m,
      ),
    });
    fireEvent.click(screen.getByRole("button", { name: "Marcar como fora" }));

    expect(await screen.findByText(/procure "mac-de-casa" e remova-o/)).toBeTruthy();
    expect(tirar).toHaveBeenCalledWith("bbb");
    await waitFor(() => expect(screen.getByText(/Fora desde 01\/12\/2026/)).toBeTruthy());
    expect(screen.queryByRole("button", { name: /Tirar um Mac/ })).toBeNull();
  });

  it("Cancelar na confirmação não tira nada", async () => {
    abrir();
    const tirar = vi.spyOn(compartilhamentoApi, "tirar");
    fireEvent.click(await screen.findByRole("button", { name: /Tirar um Mac/ }));

    fireEvent.click(screen.getByRole("button", { name: "Cancelar" }));

    expect(tirar).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: /Tirar um Mac/ })).toBeTruthy();
  });

  it("mostra a linha do FileVault só enquanto ele estiver desligado", async () => {
    abrir({ ...DOIS_MACS, filevault: "desligado" });
    expect(await screen.findByText("O FileVault deste Mac está desligado.")).toBeTruthy();
  });

  it("com o FileVault ligado, a linha não aparece", async () => {
    abrir();
    await screen.findByText("Mac de casa");
    expect(screen.queryByText(/FileVault/)).toBeNull();
  });

  it("avisa quando o disco do servidor passou de 80%", async () => {
    abrir({
      ...DOIS_MACS,
      disco: { percentual: 85, aviso: "O disco do servidor está com 85% de uso. Libere espaço." },
    });
    expect((await screen.findByRole("alert")).textContent).toContain("85% de uso");
  });

  it("mostra que a senha no servidor foi refeita e deixa dispensar o aviso", async () => {
    const aviso = { mensagem: "A senha no servidor foi refeita a partir deste Mac.", quando: "2026-12-01T10:00:00+00:00" };
    const conferir = abrir({ ...DOIS_MACS, senha_refeita: aviso });
    const dispensar = vi.spyOn(compartilhamentoApi, "dispensarAvisoDaSenha").mockResolvedValue({ ok: true });
    expect(await screen.findByText(aviso.mensagem)).toBeTruthy();
    conferir.mockResolvedValue(DOIS_MACS);

    fireEvent.click(screen.getByRole("button", { name: "Entendi" }));

    await waitFor(() => expect(screen.queryByText(aviso.mensagem)).toBeNull());
    expect(dispensar).toHaveBeenCalledTimes(1);
  });

  it("sem servidor, diz o motivo em português e não inventa lista de Macs", async () => {
    abrir({
      ligado: true,
      servidor: false,
      motivo: "Não consegui falar com o servidor, então nada foi feito.",
      filevault: "desligado",
      macs: [],
      disco: null,
      senha_refeita: null,
    });

    expect(await screen.findByText(/Não consegui falar com o servidor/)).toBeTruthy();
    expect(screen.queryByText(/Nenhum Mac concluiu/)).toBeNull();
  });

  it("Imprimir a folha pede a senha do Mac e só então monta a folha", async () => {
    abrir();
    const folha = vi.spyOn(compartilhamentoApi, "folha").mockResolvedValue({
      senha_do_restic: "senha-de-teste",
      endereco: "servidor-de-teste",
      conta: "conta-de-teste",
    });
    const imprimir = vi.spyOn(window, "print").mockImplementation(() => undefined);
    fireEvent.click(await screen.findByRole("button", { name: "Imprimir a folha" }));
    expect(folha).not.toHaveBeenCalled();
    expect((screen.getByRole("button", { name: "Continuar" }) as HTMLButtonElement).disabled).toBe(true);

    fireEvent.change(screen.getByLabelText("Senha deste Mac"), { target: { value: "senha-do-mac" } });
    fireEvent.click(screen.getByRole("button", { name: "Continuar" }));

    expect(await screen.findByText("senha-de-teste")).toBeTruthy();
    expect(folha).toHaveBeenCalledWith("senha-do-mac");
    await waitFor(() => expect(imprimir).toHaveBeenCalled());
    expect(screen.queryByLabelText("Senha deste Mac")).toBeNull();
  });

  it("senha do Mac errada mostra o aviso e não monta a folha", async () => {
    abrir();
    vi.spyOn(compartilhamentoApi, "folha").mockRejectedValue(new Error("A senha do Mac não confere."));
    const imprimir = vi.spyOn(window, "print").mockImplementation(() => undefined);
    fireEvent.click(await screen.findByRole("button", { name: "Imprimir a folha" }));
    fireEvent.change(screen.getByLabelText("Senha deste Mac"), { target: { value: "errada" } });

    fireEvent.click(screen.getByRole("button", { name: "Continuar" }));

    expect((await screen.findByRole("alert")).textContent).toBe("A senha do Mac não confere.");
    expect(imprimir).not.toHaveBeenCalled();
    expect(screen.queryByText("senha-de-teste")).toBeNull();
    expect((screen.getByLabelText("Senha deste Mac") as HTMLInputElement).value).toBe("");
  });

  it("não mostra nada com o compartilhamento desligado", async () => {
    const conferir = abrir({ ligado: false });
    await waitFor(() => expect(conferir).toHaveBeenCalled());
    expect(screen.queryByText("Macs que entraram")).toBeNull();
  });
});
