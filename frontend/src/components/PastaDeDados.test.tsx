import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api, type DataFolder } from "../lib/api";
import { PastaBloqueada } from "./PastaBloqueada";
import { PastaDeDados } from "./PastaDeDados";

const free: DataFolder = {
  path: "/Users/x/Library/Application Support/CloakBrowser Manager",
  standard_path: "/Users/x/Library/Application Support/CloakBrowser Manager",
  blocked: false,
  reason: null,
  message: null,
  pinned_by_env: false,
  next_path: null,
  moving: false,
};

const blocked: DataFolder = {
  ...free,
  path: "/Users/x/Library/Mobile Documents/com~apple~CloudDocs/Manager",
  blocked: true,
  reason: "icloud",
  message: "A pasta de dados está no iCloud Drive.",
};

const moved = {
  from_path: blocked.path,
  to_path: free.path,
  files: 12,
  needs_restart: true,
  message: "Pronto: copiei e conferi 12 arquivos. A pasta antiga continua intacta.",
};

afterEach(() => vi.restoreAllMocks());

describe("PastaBloqueada", () => {
  it("não aparece com a pasta de dados num lugar comum", async () => {
    const get = vi.spyOn(api, "getDataFolder").mockResolvedValue(free);
    render(<PastaBloqueada />);
    await waitFor(() => expect(get).toHaveBeenCalled());
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("explica em português que abrir, aquecer e compartilhar ficam parados", async () => {
    vi.spyOn(api, "getDataFolder").mockResolvedValue(blocked);
    render(<PastaBloqueada />);
    expect(await screen.findByText("A pasta de dados está no iCloud Drive.")).toBeTruthy();
    expect(screen.getByText(/abrir, aquecer e compartilhar ficam parados/)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Mover a pasta de dados" })).toBeTruthy();
  });

  it("move para a pasta padrão e avisa que a antiga continua", async () => {
    vi.spyOn(api, "getDataFolder").mockResolvedValue(blocked);
    const move = vi.spyOn(api, "moveDataFolder").mockResolvedValue(moved);
    render(<PastaBloqueada />);
    fireEvent.click(await screen.findByRole("button", { name: "Mover a pasta de dados" }));
    expect(await screen.findByText(moved.message)).toBeTruthy();
    expect(move).toHaveBeenCalledWith(undefined);
    expect(screen.queryByRole("button", { name: "Mover a pasta de dados" })).toBeNull();
  });

  it("mostra a recusa do Manager quando há perfil aberto", async () => {
    vi.spyOn(api, "getDataFolder").mockResolvedValue(blocked);
    vi.spyOn(api, "moveDataFolder").mockRejectedValue(
      new Error("Feche todos os perfis antes de mover a pasta de dados."),
    );
    render(<PastaBloqueada />);
    fireEvent.click(await screen.findByRole("button", { name: "Mover a pasta de dados" }));
    expect(
      await screen.findByText("Feche todos os perfis antes de mover a pasta de dados."),
    ).toBeTruthy();
    expect(screen.getByRole("button", { name: "Mover a pasta de dados" })).toBeTruthy();
  });

  it("trava o botão quando a pasta está fixada por variável de ambiente", async () => {
    vi.spyOn(api, "getDataFolder").mockResolvedValue({ ...blocked, pinned_by_env: true });
    render(<PastaBloqueada />);
    const button = await screen.findByRole("button", { name: "Mover a pasta de dados" });
    expect((button as HTMLButtonElement).disabled).toBe(true);
  });
});

describe("PastaDeDados", () => {
  it("manda a pasta escolhida na tela, sem variável de ambiente", async () => {
    vi.spyOn(api, "getDataFolder").mockResolvedValue(free);
    const move = vi.spyOn(api, "moveDataFolder").mockResolvedValue(moved);
    render(<PastaDeDados />);
    fireEvent.change(await screen.findByLabelText("Escolher outra pasta"), {
      target: { value: " /Users/x/Meus dados " },
    });
    fireEvent.click(screen.getByRole("button", { name: "Mover para esta pasta" }));
    expect(await screen.findByText(moved.message)).toBeTruthy();
    expect(move).toHaveBeenCalledWith("/Users/x/Meus dados");
  });

  it("sem escrever nada, o botão leva para a pasta padrão", async () => {
    vi.spyOn(api, "getDataFolder").mockResolvedValue(blocked);
    const move = vi.spyOn(api, "moveDataFolder").mockResolvedValue(moved);
    render(<PastaDeDados />);
    expect(await screen.findByText("A pasta de dados está no iCloud Drive.")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Mover a pasta de dados" }));
    await waitFor(() => expect(move).toHaveBeenCalledWith(undefined));
  });

  it("lembra a pasta já escolhida que vale depois de reiniciar", async () => {
    vi.spyOn(api, "getDataFolder").mockResolvedValue({ ...free, next_path: "/Users/x/Meus dados" });
    render(<PastaDeDados />);
    expect(await screen.findByText("/Users/x/Meus dados")).toBeTruthy();
    expect(screen.getByText(/Feche\s+e abra o Manager de novo/)).toBeTruthy();
  });

  it("não mostra nada se o Manager não responde", async () => {
    const get = vi.spyOn(api, "getDataFolder").mockRejectedValue(new Error("fora"));
    const { container } = render(<PastaDeDados />);
    await waitFor(() => expect(get).toHaveBeenCalled());
    expect(container.textContent).toBe("");
  });
});
