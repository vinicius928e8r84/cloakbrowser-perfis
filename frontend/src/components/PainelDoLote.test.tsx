import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { EstadoDoLote } from "../lib/loteApi";
import { item, lote } from "../lib/loteFalso";
import { PainelDoLote } from "./PainelDoLote";

function painel(estado: EstadoDoLote, extra: Partial<Parameters<typeof PainelDoLote>[0]> = {}) {
  const props = {
    estado,
    onFechar: vi.fn(),
    onPararDepois: vi.fn().mockResolvedValue(undefined),
    onPararAgora: vi.fn().mockResolvedValue(undefined),
    onAquecerDeNovo: vi.fn().mockResolvedValue(undefined),
    onEditarProxy: vi.fn(),
    onDispensar: vi.fn(),
    ...extra,
  };
  render(<PainelDoLote {...props} />);
  return props;
}

const linha = (nome: string) => screen.getByText(nome).closest("li") as HTMLElement;

describe("PainelDoLote", () => {
  it("mostra cada perfil com estado, mensagem e andamento", () => {
    painel(
      lote([
        item({ perfil_id: "a", nome: "Loja 01", estado: "aquecendo", andamento: { fase: "aquecendo", site: 2, de: 6, visitados: 1 } }),
        item({ perfil_id: "b", nome: "Loja 02", estado: "esperando_vaga", mensagem: "Licença sem vaga: 2 abertos neste Mac e 1 no outro." }),
        item({ perfil_id: "c", nome: "Loja 03" }),
        item({ perfil_id: "d", nome: "Loja 04", estado: "contou", mensagem: "Contou." }),
      ]),
    );

    expect(within(linha("Loja 01")).getByText("aquecendo")).toBeTruthy();
    expect(within(linha("Loja 01")).getByText("site 2 de 6")).toBeTruthy();
    expect(within(linha("Loja 02")).getByText("esperando vaga")).toBeTruthy();
    expect(within(linha("Loja 02")).getByText(/2 abertos neste Mac e 1 no outro/)).toBeTruthy();
    expect(within(linha("Loja 03")).getByText("na fila")).toBeTruthy();
    expect(within(linha("Loja 04")).getByText("contou")).toBeTruthy();
  });

  it("para depois deste e para agora", async () => {
    const props = painel(lote([item({ perfil_id: "a", estado: "aquecendo" })]));

    fireEvent.click(screen.getByRole("button", { name: "Parar depois deste" }));
    fireEvent.click(screen.getByRole("button", { name: "Parar agora" }));

    await waitFor(() => expect(props.onPararDepois).toHaveBeenCalled());
    expect(props.onPararAgora).toHaveBeenCalled();
  });

  it("depois de pedir para parar depois deste, diz que vai parar e some o botão", () => {
    painel(lote([item({ perfil_id: "a", estado: "aquecendo" })], { parar_depois: true }));

    expect(screen.getByText("Vai parar depois deste perfil.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Parar depois deste" })).toBeNull();
    expect(screen.getByRole("button", { name: "Parar agora" })).toBeTruthy();
  });

  it("perfil pulado por proxy oferece Editar proxy e Aquecer de novo", () => {
    const props = painel(
      lote([
        item({ perfil_id: "a", nome: "Loja 01", estado: "pulado", motivo: "proxy", mensagem: "O proxy não respondeu." }),
      ]),
    );

    fireEvent.click(within(linha("Loja 01")).getByRole("button", { name: "Editar proxy" }));
    fireEvent.click(within(linha("Loja 01")).getByRole("button", { name: /Aquecer de novo/ }));

    expect(props.onEditarProxy).toHaveBeenCalledWith("a");
    expect(props.onAquecerDeNovo).toHaveBeenCalledWith(["a"]);
  });

  it("perfil pulado por outro usuário não oferece Editar proxy", () => {
    painel(lote([item({ perfil_id: "a", nome: "Loja 01", estado: "pulado", motivo: "outro_usuario" })]));

    expect(screen.queryByRole("button", { name: "Editar proxy" })).toBeNull();
  });

  it("no fim mostra o resumo e aquece de novo só os que não contaram", async () => {
    const props = painel(
      lote(
        [
          item({ perfil_id: "a", estado: "contou" }),
          item({ perfil_id: "b", estado: "nao_contou" }),
          item({ perfil_id: "c", estado: "pulado", motivo: "proxy" }),
          item({ perfil_id: "d", estado: "erro" }),
        ],
        { ativo: false, terminou: true, resumo: "Lote terminou: 1 contaram, 1 não contaram, 1 pulado, 1 com erro" },
      ),
    );

    expect(screen.getByText(/Lote terminou: 1 contaram/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Parar agora" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Aquecer de novo os que não contaram" }));

    await waitFor(() => expect(props.onAquecerDeNovo).toHaveBeenCalledWith(["b", "c", "d"]));
  });

  it("mostra o motivo quando aquecer de novo é recusado", async () => {
    painel(lote([item({ perfil_id: "a", nome: "Loja 01", estado: "erro" })]), {
      onAquecerDeNovo: vi.fn().mockRejectedValue(new Error("Este perfil está em uso por outro Mac.")),
    });

    fireEvent.click(screen.getByRole("button", { name: /Aquecer de novo/ }));

    expect((await screen.findByRole("alert")).textContent).toContain("em uso por outro Mac");
  });

  it("tira o resumo do topo e fecha o painel", () => {
    const props = painel(lote([item({ perfil_id: "a", estado: "contou" })], { ativo: false, terminou: true }));

    fireEvent.click(screen.getByRole("button", { name: "Tirar o resumo do topo" }));

    expect(props.onDispensar).toHaveBeenCalled();
    expect(props.onFechar).toHaveBeenCalled();
  });

  it("no fim do lote mostra as linhas de aviso agrupadas e que abrem com os perfis", () => {
    const itens = [item({ perfil_id: "a", nome: "Loja 01", estado: "contou" }), item({ perfil_id: "b", nome: "Loja 02", estado: "contou" })];
    painel(
      lote(itens, {
        ativo: false,
        terminou: true,
        avisos: [
          {
            tipo: "gostos_nao_descobertos",
            titulo: "gostos não descobertos: sem chave da IA em Configurações",
            perfis: [
              { perfil_id: "a", nome: "Loja 01" },
              { perfil_id: "b", nome: "Loja 02" },
            ],
          },
        ],
      }),
    );

    const resumo = screen.getByText(/gostos não descobertos: sem chave da IA em Configurações \(2 perfis\)/);
    const grupo = resumo.closest("details") as HTMLDetailsElement;
    expect(grupo.open).toBe(false);
    expect(within(grupo).getAllByRole("listitem").map((li) => li.textContent)).toEqual(["Loja 01", "Loja 02"]);
  });

  it("com o lote andando não mostra as linhas de aviso", () => {
    painel(
      lote([item({ perfil_id: "a", estado: "aquecendo" })], {
        avisos: [{ tipo: "sem_busca_com_cidade", titulo: "sem busca com cidade: x", perfis: [{ perfil_id: "a", nome: "A" }] }],
      }),
    );

    expect(screen.queryByText(/sem busca com cidade/)).toBeNull();
  });
});
