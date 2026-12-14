import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { type Profile, ApiError } from "../lib/api";
import { crmApi } from "../lib/crmApi";
import { simularGrupos } from "../lib/gruposDeTeste";
import { gruposApi, importarGrupos, limparGrupos, readGroups, saveGroups } from "../lib/localGroups";
import { ProfileWarmupDialog } from "./ProfileWarmupDialog";
import { useIndicadorDeAvisos } from "../hooks/useIndicadorDeAvisos";
import { NotificacoesDoPainel } from "./NotificacoesDoPainel";
import { EntrarNaConta } from "./EntrarNaConta";

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  limparGrupos();
  localStorage.clear();
});

it("só confirma o grupo depois da resposta e recupera a versão mais recente em conflito", async () => {
  await simularGrupos();
  const estado = readGroups();
  vi.mocked(gruposApi.salvar).mockRejectedValueOnce(new ApiError(409, "Atualize os grupos"));
  vi.mocked(gruposApi.ler).mockResolvedValueOnce({ versao: "2", dados: { ...estado, groups: ["Geral", "Remoto"] } });
  await expect(saveGroups({ ...estado, groups: ["Geral", "Local"] })).rejects.toThrow("Atualize os grupos");
  expect(readGroups().groups).toEqual(["Geral", "Remoto"]);
});

it("mescla grupos antigos sem sobrescrever vínculos existentes nem mandar perfis inexistentes", async () => {
  await simularGrupos({ groups: ["Geral", "Equipe"], membership: { a: "Equipe" } });
  const antigos = { ...readGroups(), groups: ["Geral", "Loja"], membership: { a: "Loja", b: "Loja", c: "Loja" },
    subdivisions: { Loja: ["Sul"] }, subdivisionMembership: { b: "Sul" } };
  await importarGrupos(antigos, [{ id: "a" }, { id: "b" }] as Profile[]);
  expect(readGroups().membership).toEqual({ a: "Equipe", b: "Loja" });
  expect(readGroups().subdivisionMembership.b).toBe("Sul");
});

it("envia as opções mostradas na janela do lote", async () => {
  vi.stubGlobal("fetch", vi.fn(async (url: string) => Response.json(url.endsWith("/contas") ? { perfis: ["a"] } : { urls: ["a", "b", "c"] })));
  const iniciar = vi.fn().mockResolvedValue(undefined);
  render(<ProfileWarmupDialog selectedProfiles={[{ id: "a", name: "Teste" } as Profile]} batch setBatch={vi.fn()}
    hidden={false} iniciar={iniciar} onStarted={vi.fn()} />);
  await screen.findByText("3 endereços");
  fireEvent.click(screen.getByText("Intensidade do aquecimento", { exact: true }));
  fireEvent.click(screen.getByRole("button", { name: "Manual" }));
  fireEvent.click(screen.getByLabelText("Aumentar Profundidade"));
  fireEvent.click(screen.getByLabelText("Aumentar Tempo por URL (s)"));
  await waitFor(() => expect(screen.getByLabelText(/Entrar no e-mail cadastrado e preenchê-lo nos sites/)).toBeChecked());
  fireEvent.click(screen.getByText("Começar"));
  await waitFor(() => expect(iniciar).toHaveBeenCalledWith(["a"], {
    total_urls: 3, segundos_por_url: 4, profundidade: 2, urls_padrao: true, usar_email: true,
  }));
});

it("mantém a conta atual e mostra o erro ao não conseguir trocar", async () => {
  vi.spyOn(crmApi, "entrar").mockRejectedValue(new Error("Confira os dados."));
  const sair = vi.spyOn(crmApi, "sair");
  render(<EntrarNaConta primeira={false} trocar fechar={vi.fn()} />);
  fireEvent.change(screen.getByLabelText("E-mail"), { target: { value: "teste@example.test" } });
  fireEvent.change(screen.getByLabelText("Senha"), { target: { value: crypto.randomUUID() } });
  fireEvent.click(screen.getByText("Entrar"));
  expect(await screen.findByRole("alert")).toHaveTextContent("Confira os dados.");
  expect(sair).not.toHaveBeenCalled();
});

it("o indicador acompanha a lista e só muda após o servidor confirmar a leitura", async () => {
  vi.spyOn(crmApi, "notificacoes").mockResolvedValue({ proximo: "agora", itens: [{
    id: "n", tipo: "atribuida", task_id: "t", titulo_da_tarefa: "Nova", criado_em: "2026-12-01", texto: null,
  }] });
  vi.spyOn(crmApi, "marcarLidas").mockRejectedValueOnce(new Error()).mockResolvedValue({ lida_ate: "agora" });
  function Painel() {
    const avisos = useIndicadorDeAvisos("pessoa");
    return <><output>{avisos.total}</output><NotificacoesDoPainel aviso={null} onTotal={avisos.receber} podeMarcar onFechar={vi.fn()} /></>;
  }
  render(<Painel />);
  fireEvent.click(await screen.findByText("Marcar como lidas"));
  await screen.findByRole("alert");
  expect(screen.getByRole("status")).toHaveTextContent("1");
  fireEvent.click(screen.getByText("Marcar como lidas"));
  await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("0"));
});
