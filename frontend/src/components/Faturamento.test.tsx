import "@testing-library/jest-dom/vitest";

import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { PlanoDaConta } from "../lib/planoDaConta";
import { Faturamento } from "./Faturamento";

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("Faturamento", () => {
  it.each([
    { plano: "pro", admin: true, nome: "Admin" },
    { plano: "plus", admin: false, nome: "Plus" },
    { plano: "essencial", admin: false, nome: "Essencial" },
  ])("exibe o plano $nome e os gastos da conta", async ({ plano, admin, nome }) => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async url => Response.json(url === "/api/faturamento"
      ? { plano, admin, conta: true }
      : [{ provedor: "openai", chamadas: 2, sem_valor: 1, valor_usd: 1.25 }]));
    render(<PlanoDaConta><Faturamento comparar={admin} abrir={vi.fn()} voltar={vi.fn()} /></PlanoDaConta>);
    expect(await screen.findByText(nome)).toBeVisible();
    const upgrade = screen.queryByRole("button", { name: "Fazer upgrade" });
    expect(Boolean(upgrade)).toBe(!admin);
    const gastos = within(screen.getByRole("region", { name: "Gastos com APIs" }));
    expect(await gastos.findByText("OpenAI")).toBeVisible();
    expect(gastos.getByText("2 chamadas · 1 sem custo informado")).toBeVisible();
    expect(gastos.getAllByText("US$ 1,25")).toHaveLength(2);
  });
});
