import { ProfileTagDialog } from "./ProfileTagDialog";
import { readGroups } from "../lib/localGroups";
import { simularGrupos } from "../lib/gruposDeTeste";
import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { api, type UserInfo } from "../lib/api";
import { crmApi } from "../lib/crmApi";
import { aplicarRascunho } from "../lib/rascunhoLoja";
import { profile } from "./ProfileForm.fixture";
import { PaginasDeLoja } from "./PaginasDeLoja";
import { ProfileForm } from "./ProfileForm";
import { NotificacoesDoPainel } from "./NotificacoesDoPainel";
import { DuplicateProfileDialog } from "./DuplicateProfileDialog";
import { PaginaDeDocumentos } from "./PaginaDeDocumentos";

afterEach(() => { localStorage.clear(); vi.restoreAllMocks(); });

it("mantém as informações anteriores ao configurar a loja e não dispara a geração", async () => {
  const info: UserInfo = {
    first_name: "Exemplo", number: "123",
    store_generation: {
      enabled: false, format: "checkout", category: "info", platform: "shopify",
      store_info: { currency: "EUR", random_brand: true, niche: "Design", branding: { seo_title: "Loja" } },
    },
  };
  vi.spyOn(api, "getUserInfo").mockResolvedValue(info);
  vi.spyOn(api, "statusGeracaoLoja").mockResolvedValue({ etapa: "idle" });
  const gerar = vi.spyOn(api, "gerarLoja");
  const salvar = vi.spyOn(api, "saveUserInfo").mockResolvedValue({ ok: true });
  const loja = { brand: "Aurora", use_profile_info: false };
  render(<ProfileForm profile={profile("stopped")} hostOs="macos" viewerMode="vnc" abrirLoja
    rascunhoLoja={loja} onSave={vi.fn().mockResolvedValue(true)} onCancel={vi.fn()} />);
  await screen.findByRole("button", { name: /Nome da marca: Aurora/ });
  expect(salvar).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "Produtos" }));
  fireEvent.click(screen.getByRole("button", { name: "Salvar" }));
  await waitFor(() => expect(salvar).toHaveBeenCalledWith("p1", aplicarRascunho(info, loja)));
  expect(salvar.mock.calls[0]?.[1]).toMatchObject({
    first_name: "Exemplo", number: "123", store_generation: {
      enabled: false, use_profile_info: false,
      store_info: { currency: "EUR", random_brand: false, brand: "Aurora", niche: "Design", branding: { seo_title: "Loja" } },
    },
  });
  expect(gerar).not.toHaveBeenCalled();
});

it("filtra lojas pelo estado e abre o catálogo correto sem ler os dados pessoais", async () => {
  const perfil = profile("stopped");
  const editar = vi.fn();
  vi.spyOn(api, "statusGeracaoLoja").mockImplementation(async id => id === "p1" ? { etapa: "ready", marca: "Sol" } : { etapa: "idle" });
  const ler = vi.spyOn(api, "getUserInfo");
  render(<PaginasDeLoja perfis={[perfil, { ...perfil, id: "p2", name: "Outra" }]}
    editar={editar} novo={vi.fn()} trocar={vi.fn()} fabrica={false} />);
  await screen.findByText("Sol");
  fireEvent.click(screen.getByText("Prontas"));
  expect(screen.queryByText("Outra")).toBeNull();
  fireEvent.click(screen.getByText("Produtos"));
  expect(editar).toHaveBeenCalledWith("p1", "Produtos");
  expect(ler).not.toHaveBeenCalled();
});

it("busca e abre o arquivo usando o perfil que o contém", async () => {
  const perfil = profile("stopped");
  const abrir = vi.fn();
  vi.spyOn(api, "listProfileFiles").mockImplementation(async id => id === "p1" ? [] : [{
    id: "f", name: "Marca.pdf", kind: "file", state: "ready", size: 80, content_type: "application/pdf",
    created_at: "2026-12-03T00:00:00Z",
  } as Awaited<ReturnType<typeof api.listProfileFiles>>[number]]);
  render(<PaginaDeDocumentos perfis={[perfil, { ...perfil, id: "p2", name: "Outra" }]} nativo={false} onEdit={abrir} onNew={vi.fn()} />);
  await screen.findByText("Marca.pdf");
  const busca = screen.getByRole("searchbox");
  fireEvent.change(busca, { target: { value: "ausente" } });
  expect(screen.queryByText("Marca.pdf")).toBeNull();
  fireEvent.change(busca, { target: { value: "MARCA" } });
  fireEvent.click(screen.getByText("Marca.pdf"));
  expect(screen.getByRole("link")).toHaveAttribute("href", "/api/profiles/p2/files/f");
  fireEvent.click(screen.getByRole("button", { name: /perfil/i }));
  expect(abrir).toHaveBeenCalledWith("p2");
});

it("não duplica novamente se a mudança de nome falhar", async () => {
  const perfil = profile("stopped");
  const copiar = vi.fn().mockResolvedValue({ ...perfil, id: "p2", name: "Cópia 1" });
  const renomear = vi.fn().mockResolvedValueOnce(undefined).mockResolvedValueOnce(perfil);
  const sair = vi.fn();
  render(<DuplicateProfileDialog duplicateProfile={perfil} onClose={sair} onCopied={vi.fn()} onDuplicate={copiar} onRename={renomear} />);
  fireEvent.click(screen.getByText("Duplicar"));
  await screen.findByRole("alert");
  expect(copiar).toHaveBeenCalledWith("p1", false);
  fireEvent.click(screen.getByText("Salvar nome"));
  await waitFor(() => expect(sair).toHaveBeenCalledOnce());
  expect(copiar).toHaveBeenCalledOnce();
});

it("marca as notificações exibidas e preserva os lembretes de prazo", async () => {
  const aviso = { id: "1", tipo: "atribuida", criado_em: "2026-01-01", task_id: "a", titulo_da_tarefa: "Primeira", texto: null };
  vi.spyOn(crmApi, "notificacoes").mockResolvedValue({ proximo: aviso.criado_em,
    itens: [aviso, { ...aviso, tipo: "prazo", titulo_da_tarefa: "Vencida", id: "2" }] });
  const marcar = vi.spyOn(crmApi, "marcarLidas").mockResolvedValue({ lida_ate: aviso.criado_em });
  render(<NotificacoesDoPainel aviso={null} podeMarcar onFechar={vi.fn()} />);
  fireEvent.click(await screen.findByText("Marcar como lidas"));
  await waitFor(() => expect(screen.queryByText("Primeira")).toBeNull());
  expect(marcar).toHaveBeenCalledWith(aviso.criado_em);
  expect(screen.getByText("Vencida")).toBeVisible();
});

it("edita só o catálogo da pasta e permite cancelar a exclusão", async () => {
  const perfil = { ...profile("stopped"), tags: [{ tag: "Azul", color: "#0672ea" }] };
  const atualizar = vi.fn().mockResolvedValue(perfil);
  await simularGrupos({ groups: ["Equipe"], subdivisions: { Equipe: ["Norte", "Sul"] },
    tagsPastas: { Equipe: { Norte: perfil.tags, Sul: perfil.tags } } });
  const fechar = vi.fn();
  render(<ProfileTagDialog grupo="Equipe" pasta="Norte" local={readGroups()}
    salvar={atualizar} onAlterar={vi.fn()} onClose={fechar} />);
  fireEvent.click(screen.getByLabelText("Editar tag Azul"));
  fireEvent.click(screen.getByLabelText("Excluir tag"));
  fireEvent.click(within(screen.getByRole("dialog", { name: "Excluir tag?" })).getByText("Cancelar"));
  expect(atualizar).not.toHaveBeenCalled();
  fireEvent.change(screen.getByLabelText("Nome"), { target: { value: "Verde" } });
  fireEvent.click(screen.getByLabelText("Verde"));
  fireEvent.click(screen.getByText("Salvar"));
  await waitFor(() => expect(fechar).toHaveBeenCalledOnce());
  expect(readGroups().tagsPastas?.Equipe).toEqual({ Norte: [{ tag: "Verde", color: "#25ac74" }], Sul: perfil.tags });
  expect(atualizar).not.toHaveBeenCalled();
});
