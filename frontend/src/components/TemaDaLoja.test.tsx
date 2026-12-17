import "@testing-library/jest-dom/vitest";

import { fireEvent, render, screen, within } from "@testing-library/react";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";
import type { StoreGeneration } from "../lib/api";
import { resumoDoTema, temasDaCombinacao } from "../lib/temasDaLoja";
import { ConfiguracaoLoja } from "./ConfiguracaoLoja";

function Editor({ inicial, aoMudar }: {
  inicial: StoreGeneration;
  aoMudar?: (valor: StoreGeneration) => void;
}) {
  const [valor, setValor] = useState(inicial);
  return <ConfiguracaoLoja perfil={{}} imagensPendentes={{}} onImagemPendente={() => {}}
    valor={valor} disabled={false} geracao={null}
    onChange={(novo) => { setValor(novo); aoMudar?.(novo); }} onGerar={() => {}} />;
}

const inicio: StoreGeneration = {
  enabled: false, platform: "shopify", category: "info", format: "checkout",
};

describe("Estilo da loja", () => {
  it("agrupa os temas cadastrados pela combinação de plataforma, categoria e formato", () => {
    expect(temasDaCombinacao(inicio).map((tema) => tema.nome)).toEqual(["Premium", "Editorial"]);
    expect(temasDaCombinacao({ platform: "shopify", category: "fisico", format: "vitrine" }).map((tema) => tema.nome))
      .toEqual(["Omaze Cotswolds", "BOTB", "Raffle House"]);
    expect(temasDaCombinacao({ platform: "web", category: "fisico", format: "vitrine" })).toEqual([]);
    expect(resumoDoTema(undefined, inicio)).toBe("Padrão");
    expect(resumoDoTema("premium", inicio)).toBe("Premium");
    expect(resumoDoTema("aleatorio", inicio)).toBe("Aleatório");
  });

  it("mostra Padrão como escolha inicial e os demais temas no mesmo estilo de botão", () => {
    const aoMudar = vi.fn();
    render(<Editor inicial={inicio} aoMudar={aoMudar} />);

    expect(screen.getByRole("button", { name: "Estilo da loja: Padrão" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Estilo da loja: Padrão" }));
    const grupo = screen.getByRole("group", { name: "Opções de Estilo da loja" });
    expect(within(grupo).queryByRole("radio")).toBeNull();
    expect(within(grupo).getByRole("button", { name: "Padrão" })).toHaveAttribute("aria-pressed", "true");
    expect(within(grupo).getByRole("button", { name: "Aleatório" })).toHaveAttribute("aria-pressed", "false");
    expect(within(grupo).getByText("Estilos cadastrados")).toBeTruthy();
    expect(within(grupo).getByRole("button", { name: "Premium" })).toBeTruthy();
    expect(within(grupo).getByRole("button", { name: "Editorial" })).toBeTruthy();
    expect(within(grupo).queryByRole("button", { name: "Sea Moss" })).toBeNull();
    expect(within(grupo).queryByRole("button", { name: "Omaze Cotswolds" })).toBeNull();

    fireEvent.click(within(grupo).getByRole("button", { name: "Premium" }));
    expect(screen.queryByRole("group", { name: "Opções de Estilo da loja" })).toBeNull();
    expect(screen.getByRole("button", { name: "Estilo da loja: Premium" })).toBeTruthy();
    expect(aoMudar).toHaveBeenLastCalledWith(expect.objectContaining({
      store_info: expect.objectContaining({ store_theme: "premium" }),
    }));

    fireEvent.click(screen.getByRole("button", { name: "Estilo da loja: Premium" }));
    const aberto = screen.getByRole("group", { name: "Opções de Estilo da loja" });
    expect(within(aberto).getByRole("button", { name: "Premium" })).toHaveAttribute("aria-pressed", "true");
    fireEvent.click(within(aberto).getByRole("button", { name: "Aleatório" }));
    expect(aoMudar).toHaveBeenLastCalledWith(expect.objectContaining({
      store_info: expect.objectContaining({ store_theme: "aleatorio" }),
    }));
    expect(screen.getByRole("button", { name: "Estilo da loja: Aleatório" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Estilo da loja: Aleatório" }));
    fireEvent.click(within(screen.getByRole("group", { name: "Opções de Estilo da loja" })).getByRole("button", { name: "Padrão" }));
    expect(aoMudar).toHaveBeenLastCalledWith(expect.objectContaining({
      store_info: expect.objectContaining({ store_theme: "padrao" }),
    }));
    expect(screen.getByRole("button", { name: "Estilo da loja: Padrão" })).toBeTruthy();
  });

  it("troca a lista junto com a combinação e descarta um tema que não pertence a ela", () => {
    const aoMudar = vi.fn();
    render(<Editor inicial={{ ...inicio, store_info: { store_theme: "premium" } }} aoMudar={aoMudar} />);

    fireEvent.change(screen.getByLabelText("Categoria"), { target: { value: "fisico" } });
    expect(screen.getByRole("button", { name: "Estilo da loja: Padrão" })).toBeTruthy();
    expect(aoMudar).toHaveBeenLastCalledWith(expect.objectContaining({
      store_info: expect.objectContaining({ store_theme: "padrao" }),
    }));
    fireEvent.change(screen.getByLabelText("Formato"), { target: { value: "vitrine" } });

    fireEvent.click(screen.getByRole("button", { name: "Estilo da loja: Padrão" }));
    const grupo = screen.getByRole("group", { name: "Opções de Estilo da loja" });
    expect(within(grupo).getByRole("button", { name: "Omaze Cotswolds" })).toBeTruthy();
    expect(within(grupo).getByRole("button", { name: "BOTB" })).toBeTruthy();
    expect(within(grupo).getByRole("button", { name: "Raffle House" })).toBeTruthy();
    expect(within(grupo).queryByRole("button", { name: "Premium" })).toBeNull();
    fireEvent.click(within(grupo).getByRole("button", { name: "BOTB" }));
    expect(screen.getByRole("button", { name: "Estilo da loja: BOTB" })).toBeTruthy();
    expect(aoMudar).toHaveBeenLastCalledWith(expect.objectContaining({
      store_info: expect.objectContaining({ store_theme: "botb" }),
    }));

    fireEvent.change(screen.getByLabelText("Categoria"), { target: { value: "nutra" } });
    expect(screen.getByRole("button", { name: "Estilo da loja: Padrão" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Estilo da loja: Padrão" }));
    const outro = screen.getByRole("group", { name: "Opções de Estilo da loja" });
    expect(within(outro).getByRole("button", { name: "Sea Moss" })).toBeTruthy();
    expect(within(outro).queryByRole("button", { name: "BOTB" })).toBeNull();
    fireEvent.click(within(outro).getByRole("button", { name: "Aleatório" }));
    expect(screen.getByRole("button", { name: "Estilo da loja: Aleatório" })).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Categoria"), { target: { value: "info" } });
    expect(screen.getByRole("button", { name: "Estilo da loja: Aleatório" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Estilo da loja: Aleatório" }));
    expect(within(screen.getByRole("group", { name: "Opções de Estilo da loja" }))
      .getByText("Nenhum estilo cadastrado para esta combinação.")).toBeTruthy();
  });

  it("avisa quando a combinação ainda não tem estilo cadastrado", () => {
    render(<Editor inicial={{ ...inicio, category: "info", format: "vitrine" }} />);
    fireEvent.click(screen.getByRole("button", { name: "Estilo da loja: Padrão" }));
    expect(within(screen.getByRole("group", { name: "Opções de Estilo da loja" }))
      .getByText("Nenhum estilo cadastrado para esta combinação.")).toBeTruthy();
  });
});
