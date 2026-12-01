import { act, render, renderHook, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useProfiles } from "../hooks/useProfiles";
import type { Profile } from "../lib/api";
import { textoDaTrava } from "../lib/catalogoApi";
import { AvisoSoLeitura, EmUso, EstadoNaLista } from "./EstadoDoCatalogo";
import { ProfileList } from "./ProfileList";

function perfil(extra: Partial<Profile> = {}): Profile {
  return {
    id: "p1",
    name: "Loja",
    fingerprint_seed: 1,
    proxy: null,
    timezone: null,
    locale: null,
    screen_width: 1920,
    screen_height: 1080,
    gpu_family: "auto",
    humanize: false,
    human_preset: "default",
    geoip: false,
    clipboard_sync: true,
    auto_launch: false,
    color_scheme: null,
    launch_args: [],
    extension_paths: [],
    allow_3p_cookies: true,
    search_engine: "google",
    capture_preview: true,
    restore_session: true,
    notes: null,
    user_data_dir: "/data/profiles/p1",
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
    sort_order: 0,
    archived_at: null,
    tags: [],
    status: "stopped",
    runtime_mode: "docker",
    viewer_mode: "vnc",
    vnc_ws_port: null,
    cdp_url: null,
    last_error: null,
    ...extra,
  } as Profile;
}

const DESDE = new Date(2026, 4, 10, 14, 32).toISOString();

describe("cadeado, selo e nome repetido na lista", () => {
  it("mostra com quem está o perfil, desde quando e há quanto tempo", () => {
    const agora = new Date(2026, 4, 10, 16, 40);
    expect(textoDaTrava({ mac: "Mac do escritório", desde: DESDE }, agora)).toBe(
      "Com Mac do escritório desde 14:32 (há 2 h)",
    );
  });

  it("põe o cadeado na linha do perfil travado pelo outro Mac", () => {
    render(
      <ProfileList
        profiles={[perfil({ trava: { mac: "Mac do escritório", desde: DESDE } })]}
        selectedId={null}
        onSelect={vi.fn()}
        onNew={vi.fn()}
        onReorder={vi.fn()}
      />,
    );

    expect(screen.getByText(/^Com Mac do escritório desde 14:32 \(há /)).toBeTruthy();
  });

  it("põe o selo Novo com o Mac em que o perfil nasceu e o aviso de nome repetido", () => {
    render(<EstadoNaLista profile={perfil({ novo: true, criado_em_mac: "Mac do escritório", nome_repetido: true })} />);

    expect(screen.getByText("Novo · criado em Mac do escritório")).toBeTruthy();
    expect(screen.getByText("Nome repetido, renomeie um")).toBeTruthy();
  });

  it("não mostra nada num perfil comum", () => {
    const { container } = render(<EstadoNaLista profile={perfil()} />);

    expect(container.textContent).toBe("");
  });

  it("deixa o botão Em uso desativado", () => {
    render(<EmUso />);

    expect((screen.getByRole("button", { name: "Em uso" }) as HTMLButtonElement).disabled).toBe(true);
  });

  it("avisa que a tela é só leitura e mostra o Mac em que o perfil nasceu", () => {
    render(<AvisoSoLeitura profile={perfil({ trava: { mac: "Mac do escritório", desde: DESDE }, criado_em_mac: "Mac do escritório" })} />);

    expect(screen.getByRole("status").textContent).toContain("Só leitura");
    expect(screen.getByText("Criado em Mac do escritório")).toBeTruthy();
  });
});

describe("conferência do catálogo", () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it("confere ao abrir e a cada 30 segundos", async () => {
    const chamadas: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string) => {
        chamadas.push(url);
        const corpo = url.includes("catalogo") ? { ligado: true, servidor: true, mensagem: null } : [];
        return new Response(JSON.stringify(corpo), { status: 200, headers: { "Content-Type": "application/json" } });
      }),
    );

    const { unmount } = renderHook(() => useProfiles());
    await act(async () => {
      await vi.advanceTimersByTimeAsync(0);
    });
    expect(chamadas.filter((c) => c.includes("catalogo"))).toHaveLength(1);

    await act(async () => {
      await vi.advanceTimersByTimeAsync(30_000);
    });
    expect(chamadas.filter((c) => c.includes("catalogo"))).toHaveLength(2);
    unmount();
  });
});
