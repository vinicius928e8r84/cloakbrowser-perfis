import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { aberturaApi, rotuloDaAbertura } from "../lib/aberturaApi";
import { LaunchButton } from "./LaunchButton";

const MB = 1024 * 1024;

afterEach(() => vi.restoreAllMocks());

describe("rotuloDaAbertura", () => {
  it("diz cada etapa em português", () => {
    expect(rotuloDaAbertura({ etapa: "trava", baixado: 0, total: 0 })).toBe("Pegando a trava…");
    expect(rotuloDaAbertura({ etapa: "baixando", baixado: 12 * MB, total: 30 * MB })).toBe("Baixando (12 de 30 MB)…");
    expect(rotuloDaAbertura({ etapa: "abrindo", baixado: 0, total: 0 })).toBe("Abrindo…");
  });

  it("sem compartilhamento não há etapa e o botão segue como era", () => {
    expect(rotuloDaAbertura({ etapa: null, baixado: 0, total: 0 })).toBeNull();
    expect(rotuloDaAbertura(null)).toBeNull();
  });
});

describe("LaunchButton", () => {
  it("mostra a etapa da abertura e deixa cancelar no download", async () => {
    vi.spyOn(aberturaApi, "ler").mockResolvedValue({ etapa: "baixando", baixado: 12 * MB, total: 30 * MB });
    const cancelar = vi.spyOn(aberturaApi, "cancelar").mockResolvedValue({ cancelado: true });
    let terminar: () => void = () => {};
    const onLaunch = () => new Promise<void>((resolve) => (terminar = resolve));
    render(<LaunchButton profileId="p1" status="stopped" onLaunch={onLaunch} onStop={async () => {}} />);

    fireEvent.click(screen.getByRole("button", { name: /Launch/ }));

    expect(await screen.findByText("Baixando (12 de 30 MB)…")).toBeTruthy();
    fireEvent.click(await screen.findByRole("button", { name: "Cancelar" }));
    expect(cancelar).toHaveBeenCalledWith("p1");
    await act(async () => terminar());
    await waitFor(() => expect(screen.getByRole("button", { name: /Launch/ })).toBeTruthy());
  });

  it("sem etapa (compartilhamento desligado) mostra o rótulo de sempre e nenhum Cancelar", async () => {
    vi.spyOn(aberturaApi, "ler").mockResolvedValue({ etapa: null, baixado: 0, total: 0 });
    const onLaunch = () => new Promise<void>(() => {});
    render(<LaunchButton profileId="p1" status="stopped" onLaunch={onLaunch} onStop={async () => {}} />);

    fireEvent.click(screen.getByRole("button", { name: /Launch/ }));

    expect(await screen.findByText("Launching...")).toBeTruthy();
    await new Promise((resolve) => setTimeout(resolve, 700));
    expect(screen.queryByRole("button", { name: "Cancelar" })).toBeNull();
  });
});
