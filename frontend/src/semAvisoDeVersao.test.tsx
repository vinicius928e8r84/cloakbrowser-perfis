import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import { SettingsPanel } from "./components/SettingsPanel";
import { useProfiles } from "./hooks/useProfiles";

vi.mock("./hooks/useProfiles", () => ({
  useProfiles: vi.fn(),
}));

const respostas: Record<string, unknown> = {
  "/api/auth/status": { auth_required: false, authenticated: false },
  "/api/config": { sidebar_width: "20rem" },
  "/api/settings": {
    license_key_set: false,
    license_key_masked: null,
    mac_name: "Mac de teste",
    mac_name_default: "Mac de teste",
    data_dir: "/dados/de/teste",
  },
};

let chamadas: string[];

beforeEach(() => {
  chamadas = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      chamadas.push(url);
      const corpo = respostas[url];
      return new Response(JSON.stringify(corpo ?? {}), { status: corpo ? 200 : 404 });
    }),
  );
  (useProfiles as ReturnType<typeof vi.fn>).mockReturnValue({
    profiles: [],
    loading: false,
    error: null,
    refresh: vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
    remove: vi.fn(),
    reorder: vi.fn(),
    launch: vi.fn(),
    stop: vi.fn(),
    reset: vi.fn(),
    duplicate: vi.fn(),
  });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("navegador parado", () => {
  it("o Manager não procura versão nova do Manager do CloakHQ", async () => {
    render(<App />);

    await screen.findByRole("table");
    expect(chamadas).toContain("/api/auth/status");
    expect(chamadas).not.toContain("/api/update-check");
  });

  it("Configurações não oferece a escolha do canal Preview", async () => {
    render(<SettingsPanel onClose={vi.fn()} onSaved={vi.fn()} />);

    await waitFor(() => expect(chamadas).toContain("/api/settings"));
    fireEvent.click(screen.getByRole("button", { name: "Software" }));
    expect(await screen.findByDisplayValue("Mac de teste")).toBeTruthy();
    expect(screen.getByLabelText("Licença do CloakBrowser")).toBeTruthy();
    expect(screen.queryByText(/canal/i)).toBeNull();
    expect(screen.queryByText(/prévia|preview/i)).toBeNull();
  });
});
