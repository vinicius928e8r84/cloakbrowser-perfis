import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Profile } from "../lib/api";
import { loteApi, type ItemDoLote } from "../lib/loteApi";
import { item } from "../lib/loteFalso";
import { ProfileList } from "./ProfileList";

afterEach(() => vi.restoreAllMocks());

function perfil(id: string, nome: string, extra: Partial<Profile> = {}): Profile {
  return { id, name: nome, tags: [], notes: null, proxy: null, extension_paths: [], archived_at: null, status: "stopped", ...extra } as unknown as Profile;
}

const PERFIS = [
  perfil("a", "Loja 01", { tags: [{ tag: "lojas", color: null }] }),
  perfil("b", "Loja 02", { tags: [{ tag: "lojas", color: null }] }),
  perfil("c", "Anúncios 01", { tags: [{ tag: "anúncios", color: null }] }),
  perfil("z", "Velho", { archived_at: "2026-11-01T00:00:00Z" }),
];

function desenhar(itens: Record<string, ItemDoLote> = {}, iniciar = vi.fn().mockResolvedValue(undefined), ativo = false) {
  const onSelect = vi.fn();
  render(
    <ProfileList
      profiles={PERFIS}
      selectedId={null}
      onSelect={onSelect}
      onNew={() => {}}
      onReorder={() => {}}
      lote={{ itens, ativo, iniciar }}
    />,
  );
  return { iniciar, onSelect };
}

const caixinha = (nome: string) => screen.getByRole("checkbox", { name: new RegExp(nome) });

describe("ProfileList com lote de aquecimento", () => {
  it("mostra o estado de cada perfil na lista", () => {
    desenhar({
      a: item({ perfil_id: "a", estado: "aquecendo" }),
      b: item({ perfil_id: "b", estado: "pulado" }),
      c: item({ perfil_id: "c", estado: "esperando_vaga" }),
    });

    expect(within(screen.getByText("Loja 01").closest("button") as HTMLElement).getByText("aquecendo")).toBeTruthy();
    expect(within(screen.getByText("Loja 02").closest("button") as HTMLElement).getByText("pulado")).toBeTruthy();
    expect(within(screen.getByText("Anúncios 01").closest("button") as HTMLElement).getByText("esperando vaga")).toBeTruthy();
  });

  it("mostra todos os estados do lote com o texto em português", () => {
    const estados = ["na_fila", "aquecendo", "contou", "nao_contou", "pulado", "erro", "esperando_vaga", "pausado"] as const;
    const itens = Object.fromEntries(estados.map((estado, i) => [`p${i}`, item({ perfil_id: `p${i}`, estado })]));
    render(
      <ProfileList
        profiles={estados.map((_, i) => perfil(`p${i}`, `Perfil ${i}`))}
        selectedId={null}
        onSelect={() => {}}
        onNew={() => {}}
        onReorder={() => {}}
        lote={{ itens, ativo: true, iniciar: vi.fn() }}
      />,
    );

    for (const texto of ["na fila", "aquecendo", "contou", "não contou", "pulado", "erro", "esperando vaga", "pausado"]) {
      expect(screen.getByText(texto)).toBeTruthy();
    }
  });

  it("escolhe com caixinhas e começa só depois do aviso", async () => {
    const { iniciar, onSelect } = desenhar();

    fireEvent.click(screen.getByRole("button", { name: /Aquecer vários/ }));
    fireEvent.click(caixinha("Loja 01"));
    fireEvent.click(caixinha("Anúncios 01"));

    expect(caixinha("Loja 01").getAttribute("aria-checked")).toBe("true");
    expect(caixinha("Loja 02").getAttribute("aria-checked")).toBe("false");
    expect(onSelect).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Aquecer 2" }));
    expect(screen.getByText(/Vai aquecer 2 perfis, um por vez, por trás/)).toBeTruthy();
    expect(iniciar).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Começar" }));
    await waitFor(() => expect(iniciar).toHaveBeenCalledWith(["a", "c"]));
    expect(screen.getByRole("button", { name: /Aquecer vários/ })).toBeTruthy();
  });

  it("marca por etiqueta", () => {
    desenhar();

    fireEvent.click(screen.getByRole("button", { name: /Aquecer vários/ }));
    fireEvent.change(screen.getByLabelText("Marcar por etiqueta"), { target: { value: "lojas" } });

    expect(caixinha("Loja 01").getAttribute("aria-checked")).toBe("true");
    expect(caixinha("Loja 02").getAttribute("aria-checked")).toBe("true");
    expect(caixinha("Anúncios 01").getAttribute("aria-checked")).toBe("false");
  });

  it("marca os não aquecidos há 7 dias e deixa de fora os arquivados", async () => {
    vi.spyOn(loteApi, "frios").mockResolvedValue({ dias: 7, perfis: ["b", "z"] });
    const { iniciar } = desenhar();

    fireEvent.click(screen.getByRole("button", { name: /Aquecer vários/ }));
    fireEvent.click(screen.getByRole("button", { name: "Não aquecidos há 7 dias" }));

    await waitFor(() => expect(caixinha("Loja 02").getAttribute("aria-checked")).toBe("true"));
    expect(caixinha("Loja 01").getAttribute("aria-checked")).toBe("false");
    fireEvent.click(screen.getByRole("button", { name: "Aquecer 1" }));
    fireEvent.click(screen.getByRole("button", { name: "Começar" }));
    await waitFor(() => expect(iniciar).toHaveBeenCalledWith(["b"]));
  });

  it("não deixa começar sem escolher e cancelar sai das caixinhas", () => {
    desenhar();

    fireEvent.click(screen.getByRole("button", { name: /Aquecer vários/ }));
    expect((screen.getByRole("button", { name: "Aquecer 0" }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Cancelar" }));

    expect(screen.queryAllByRole("checkbox")).toHaveLength(0);
  });

  it("mostra o motivo quando o lote recusa e mantém a escolha", async () => {
    desenhar({}, vi.fn().mockRejectedValue(new Error("Perfil arquivado não entra no lote.")));

    fireEvent.click(screen.getByRole("button", { name: /Aquecer vários/ }));
    fireEvent.click(caixinha("Loja 01"));
    fireEvent.click(screen.getByRole("button", { name: "Aquecer 1" }));
    fireEvent.click(screen.getByRole("button", { name: "Começar" }));

    expect((await screen.findByRole("alert")).textContent).toContain("Perfil arquivado não entra no lote.");
    expect(caixinha("Loja 01").getAttribute("aria-checked")).toBe("true");
  });

  it("avisa que entra na fila quando já há lote andando", () => {
    desenhar({}, vi.fn(), true);

    fireEvent.click(screen.getByRole("button", { name: /Aquecer vários/ }));
    fireEvent.click(caixinha("Loja 01"));
    fireEvent.click(screen.getByRole("button", { name: "Aquecer 1" }));

    expect(screen.getByText(/Entra na fila do lote que já está andando/)).toBeTruthy();
  });
});
