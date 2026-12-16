import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { crmApi } from "../lib/crmApi";
import { MenuDaHome } from "./MenuDaHome";

afterEach(() => {
  vi.unstubAllEnvs();
  vi.restoreAllMocks();
});

async function abrir(endereco: string | undefined) {
  vi.stubEnv("VITE_PORTAL_URL", endereco);
  vi.spyOn(crmApi, "listarPessoas").mockResolvedValue({ itens: [] });
  render(<MenuDaHome section="Overview" onSelect={vi.fn()} onSettings={vi.fn()}
    conta={{ nome: "Pessoa de teste", papel: "operador", id: "teste" }} />);
  fireEvent.click(screen.getByRole("button", { name: "Opções da conta" }));
  const menu = within(screen.getByRole("dialog", { name: "Opções da conta" }));
  await menu.findByText("0 membros");
  return menu;
}

it.each(["http://127.0.0.1:19433", "http://localhost:19073", "https://portal.example.test"])(
  "abre a origem %s em outra aba com sessão própria", async origem => {
    const menu = await abrir(origem);
    const link = menu.getByRole("link", { name: /Portal da nuvem/ });
    expect(link).toHaveAttribute("href", origem + "/");
    expect(link).toHaveAttribute("target", "_blank");
    expect(link).toHaveAttribute("rel", "noopener noreferrer");
  },
);

it.each([undefined, "incompleto", "http://portal.example.test", "https://portal.example.test/painel",
  "https://portal.example.test/?perfil=x", "https://portal.example.test/#perfil", "https://teste@portal.example.test"])(
  "oculta o atalho quando não há uma origem adequada (%s)", async endereco => {
    const menu = await abrir(endereco);
    expect(menu.queryByRole("link", { name: /Portal da nuvem/ })).toBeNull();
  },
);
