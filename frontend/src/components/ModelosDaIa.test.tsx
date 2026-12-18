import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { request } from "../lib/api";
import { ModelosDaIa } from "./ModelosDaIa";

vi.mock("../lib/api", () => ({ request: vi.fn() }));

it("recolhe os dois níveis e distingue o mesmo modelo direto e via Venice", async () => {
  const id = "venice:gpt-image-2";
  vi.mocked(request).mockResolvedValueOnce([{ id: "imagem", nome: "Imagem", selecionado: null, opcoes: [
    { id: "gpt-image-2", nome: "GPT Image", provedor: "openai" },
    { id, nome: "GPT Image", provedor: "venice" },
    { id: "venice:nano-banana-2", nome: "Nano Banana", provedor: "venice" },
    { id: "venice:novo", nome: "Novo", provedor: "venice" },
  ] }]).mockResolvedValueOnce({ selecionado: id });
  render(<ModelosDaIa />);
  const campo = await screen.findByRole("button", { name: "Imagem: Escolher modelo" });
  fireEvent.click(campo);
  const painel = () => within(screen.getByRole("group", { name: "Opções de Imagem" }));
  expect(painel().queryByText("GPT Image")).toBeNull();
  expect(painel().queryByText("Google")).toBeNull();
  fireEvent.click(painel().getByText("OpenAI"));
  expect(painel().getByText("GPT Image")).toBeVisible();
  fireEvent.click(painel().getByText("OpenAI"));
  fireEvent.click(painel().getByText("Venice AI"));
  expect(painel().getByText("Google")).toBeVisible();
  expect(painel().getByText("Outros")).toBeVisible();
  expect(painel().queryByText("GPT Image")).toBeNull();
  fireEvent.click(painel().getAllByText("OpenAI")[1]!);
  expect(painel().queryByText("Nano Banana")).toBeNull();
  expect(request).toHaveBeenCalledTimes(1);
  fireEvent.click(painel().getByText("GPT Image"));
  expect(request).toHaveBeenLastCalledWith("/api/modelos/imagem", { method: "PUT", body: JSON.stringify({ modelo: id }) });
  fireEvent.click(await screen.findByRole("button", { name: "Imagem: GPT Image" }));
  expect(painel().queryByText("Google")).toBeNull();
  expect(painel().queryByText("GPT Image")).toBeNull();
  fireEvent.keyDown(campo, { key: "Escape" });
  expect(campo).toHaveAttribute("aria-expanded", "false");
});
