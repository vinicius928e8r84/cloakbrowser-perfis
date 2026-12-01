import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { item, lote } from "../lib/loteFalso";
import { BotaoDoLote } from "./BotaoDoLote";

describe("BotaoDoLote", () => {
  it("mostra o andamento no topo e a barrinha", () => {
    const atual = item({
      perfil_id: "p4",
      nome: "Loja 01",
      estado: "aquecendo",
      andamento: { fase: "aquecendo", site: 4, de: 6, visitados: 3 },
    });
    const itens = [
      item({ perfil_id: "p1", estado: "contou" }),
      item({ perfil_id: "p2", estado: "contou" }),
      item({ perfil_id: "p3", estado: "contou" }),
      atual,
      ...["p5", "p6", "p7"].map((perfil_id) => item({ perfil_id })),
    ];

    render(<BotaoDoLote estado={lote(itens, { atual })} onAbrir={() => {}} />);

    expect(screen.getByRole("button", { name: /🔥 4 de 7 · Loja 01 · site 4 de 6/ })).toBeTruthy();
    expect(screen.getByRole("progressbar").getAttribute("aria-valuenow")).toBe("43");
  });

  it("conta os avisos enquanto o lote anda", () => {
    const itens = [
      item({ perfil_id: "p1", estado: "pulado", motivo: "proxy" }),
      item({ perfil_id: "p2", estado: "erro" }),
      item({ perfil_id: "p3", estado: "aquecendo" }),
    ];

    render(<BotaoDoLote estado={lote(itens)} onAbrir={() => {}} />);

    expect(screen.getByText("⚠ 2")).toBeTruthy();
  });

  it("diz quantos contaram quando o lote termina e abre o painel ao clicar", () => {
    const itens = [item({ perfil_id: "p1", estado: "contou" }), item({ perfil_id: "p2", estado: "erro" })];
    const abrir = vi.fn();

    render(<BotaoDoLote estado={lote(itens, { ativo: false, terminou: true })} onAbrir={abrir} />);
    fireEvent.click(screen.getByRole("button", { name: /Lote terminou · 1 de 2 contaram/ }));

    expect(abrir).toHaveBeenCalled();
    expect(screen.queryByRole("progressbar")).toBeNull();
  });
});
