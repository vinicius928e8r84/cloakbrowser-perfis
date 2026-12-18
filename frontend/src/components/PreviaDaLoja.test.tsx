import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { PreviaDaLoja } from "./PreviaDaLoja";

const props = {
  config: { enabled: true, platform: "shopify", category: "info", format: "checkout" },
  gerada: { imagens: { "hero-desktop": "/arquivos/hero.png" } },
  conteudo: false, onChange: vi.fn(), setAba: vi.fn(),
} as const;
const pronta = { etapa: "ready", marca: "Aurora", pacote: true, shopify: "pronto",
  tema_url: "https://aurora.myshopify.com/admin/themes/123/editor" } as const;

it("mostra o banner gerado e abre a vitrine do tema, não o editor", () => {
  const { rerender } = render(<PreviaDaLoja {...props} geracao={pronta} />);
  expect(screen.getByRole("heading", { name: "Prévia da loja" })).toBeVisible();
  expect(screen.getByAltText("Banner da loja Aurora")).toHaveAttribute("src", "/arquivos/hero.png");
  expect(screen.getByRole("button", { name: "Editar loja" })).toBeDisabled();
  const link = screen.getByRole("link", { name: "Ver loja" });
  expect(link).toHaveAttribute("href", "https://aurora.myshopify.com/?preview_theme_id=123");
  expect(link).toHaveAttribute("target", "_blank");
  rerender(<PreviaDaLoja {...props} geracao={{ ...pronta, shopify: "publicado" }} />);
  expect(link).toHaveAttribute("href", "https://aurora.myshopify.com/");
});

it("copia a senha digitada sem incluí-la no perfil nem levá-la para outra loja", async () => {
  const copiar = vi.fn().mockResolvedValue(undefined);
  vi.stubGlobal("navigator", Object.assign(Object.create(navigator), { clipboard: { writeText: copiar } }));
  try {
    const { rerender } = render(<PreviaDaLoja {...props} geracao={pronta} />);
    const senha = screen.getByLabelText("Senha da loja");
    const botao = screen.getByRole("button", { name: "Copiar Senha da loja" });
    expect(botao).toBeDisabled();
    expect(senha).toHaveAttribute("type", "password");
    expect(screen.queryByText("Colar")).toBeNull();
    fireEvent.change(senha, { target: { value: "exemplo" } });
    fireEvent.click(botao);
    expect(copiar).toHaveBeenCalledWith("exemplo");
    expect(await screen.findByText("Copiado.")).toBeInTheDocument();
    expect(props.onChange).not.toHaveBeenCalled();
    rerender(<PreviaDaLoja {...props} geracao={null} />);
    expect(screen.getByLabelText("Senha da loja")).toHaveValue("");
  } finally {
    vi.unstubAllGlobals();
  }
});

it("edita o pacote sem Shopify, simula a compra e reabre o rascunho local", () => {
  const gerada = { chaveLocal: "teste-local", vitrine: [{ id: "p1", nome: "Mapa", descricao: "Guia", preco: "10" }] };
  const chave = "vitrine-local:1:teste-local";
  const clicar = (name: string) => fireEvent.click(screen.getByRole("button", { name }));
  try {
    render(<PreviaDaLoja {...props} gerada={gerada} geracao={{ ...pronta, tema_url: undefined }} />);
    clicar("Editar loja");
    clicar("Ver catálogo");
    fireEvent.click(screen.getByRole("button", { name: /^Mapa/ }));
    fireEvent.change(screen.getByLabelText("Nome do produto"), { target: { value: "Mapa novo" } });
    clicar("Salvar rascunho");
    clicar("Adicionar ao carrinho");
    clicar("Aumentar Mapa novo");
    expect(screen.getByText(/Total: .*20,00/)).toBeVisible();
    clicar("Revisar pedido");
    expect(screen.getByText(/Simulação local/)).toBeVisible();
    clicar("Fechar");
    clicar("Editar loja");
    expect(screen.getByText("Mapa novo")).toBeVisible();
    expect(props.onChange).not.toHaveBeenCalled();
  } finally {
    localStorage.removeItem(chave);
  }
});

it("não oferece um link antes da geração ou sem tema válido", () => {
  const { rerender } = render(<PreviaDaLoja {...props} gerada={{}} geracao={null} />);
  expect(screen.queryByRole("link")).toBeNull();
  expect(screen.getByRole("button", { name: "Ver loja" })).toBeDisabled();
  rerender(<PreviaDaLoja {...props} geracao={{ ...pronta, tema_url: "https://example.org" }} />);
  expect(screen.queryByRole("link")).toBeNull();
});
