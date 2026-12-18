import "@testing-library/jest-dom/vitest";
import { render, screen } from "@testing-library/react";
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
  const link = screen.getByRole("link", { name: "Abrir loja em nova aba" });
  expect(link).toHaveAttribute("href", "https://aurora.myshopify.com/?preview_theme_id=123");
  expect(link).toHaveAttribute("target", "_blank");
  rerender(<PreviaDaLoja {...props} geracao={{ ...pronta, shopify: "publicado" }} />);
  expect(link).toHaveAttribute("href", "https://aurora.myshopify.com/");
});

it("não oferece um link antes da geração ou sem tema válido", () => {
  const { rerender } = render(<PreviaDaLoja {...props} gerada={{}} geracao={null} />);
  expect(screen.queryByRole("link")).toBeNull();
  rerender(<PreviaDaLoja {...props} geracao={{ ...pronta, tema_url: "https://example.org" }} />);
  expect(screen.queryByRole("link")).toBeNull();
});
