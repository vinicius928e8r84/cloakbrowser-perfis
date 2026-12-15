import "@testing-library/jest-dom/vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { api } from "../lib/api";
import { profile } from "./ProfileForm.fixture";
import { LinhaDaHome } from "./LinhaDaHome";

afterEach(() => vi.restoreAllMocks());

const acoes = {
  directIp: "192.0.2.1", checked: false, onCheck: vi.fn(), onEdit: vi.fn(),
  onDescription: vi.fn(), onRename: vi.fn(), onView: vi.fn(), onToggleRun: vi.fn(),
  onTags: vi.fn(), onDuplicate: vi.fn(), onNewTask: vi.fn(), onReset: vi.fn(),
  onArchive: vi.fn(), onRestore: vi.fn(), onWarmup: vi.fn(), onMove: vi.fn(),
};

it("mostra a abertura abaixo do nome, a descrição na quinta célula e a falha real da proxy", async () => {
  vi.spyOn(api, "testProxy").mockResolvedValue({ ok: false });
  const perfil = { ...profile("stopped"), proxy: "http://proxy.test:8080", notes: "Descrição de teste", last_opened_at: "2026-12-10T12:00:00Z" };
  render(<table><tbody><LinhaDaHome {...acoes} profile={perfil} /></tbody></table>);
  await screen.findByRole("img", { name: "Conexão indisponível" });
  const cells = screen.getAllByRole("cell");
  expect(cells).toHaveLength(6);
  expect(cells[1].querySelector("time")).toHaveAttribute("datetime", perfil.last_opened_at);
  expect(within(cells[1]).queryByText(perfil.notes)).toBeNull();
  expect(within(cells[4]).getByText(perfil.notes)).toBeVisible();
  expect(screen.queryByRole("dialog")).toBeNull();
});

it("confere a conexão direta e mostra globo, mesmo quando o perfil tem região", async () => {
  vi.spyOn(api, "directIp").mockResolvedValue({ ip: "192.0.2.1" });
  const perfil = { ...profile("stopped"), proxy: null, locale: "pt-BR" };
  render(<table><tbody><LinhaDaHome {...acoes} profile={perfil} /></tbody></table>);
  const dot = await screen.findByRole("img", { name: "Conexão funcionando" });
  expect(dot).toHaveStyle({ backgroundColor: "#148654" });
  expect(screen.getByRole("button", { name: /Testar conexão direta/ }).querySelector("img")).toBeNull();
  expect(screen.getByText("Sem abertura registrada")).toBeVisible();
  await waitFor(() => expect(api.directIp).toHaveBeenCalledOnce());
});

it("cancela um teste antigo ao mudar a proxy e não exibe os dados de acesso", async () => {
  const teste = vi.spyOn(api, "testProxy").mockImplementationOnce(() => new Promise(() => {}))
    .mockResolvedValue({ ok: true, ip: "192.0.2.2" });
  function linha(proxy: string) {
    return <table><tbody><LinhaDaHome {...acoes} profile={{ ...profile("stopped"), proxy }} /></tbody></table>;
  }
  const tela = render(linha("http://proxy.test:8080"));
  const sinal = teste.mock.calls[0]?.[1];
  const nova = new URL("http://proxy.test:8081");
  nova.username = "teste";
  nova.password = "privado";
  tela.rerender(linha(nova.href));
  expect(sinal?.aborted).toBe(true);
  expect(await screen.findByText("192.0.2.2")).toBeVisible();
  screen.getByRole("button", { name: /Testar proxy/ }).click();
  expect(await screen.findByRole("dialog")).not.toHaveTextContent("privado");
});
