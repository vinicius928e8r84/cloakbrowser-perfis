import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { api } from "../lib/api";
import { ProcessoNaLista } from "./ProcessoNaLista";

const props = { id: "p1", nome: "Loja A", automacao: false, loja: vi.fn(), aquecer: vi.fn(), abrirLote: vi.fn() };
function responder(registros = {}, aquecimento = {}) {
  vi.stubGlobal("fetch", vi.fn(async (url: string) => Response.json(url.endsWith("/processos") ? { shopify_checkout_info: registros } : aquecimento)));
}
afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  vi.clearAllMocks();
});

it.each([
  [false, "running", "Criar loja", "Em andamento"],
  [true, "running", "Publicar loja", "Em andamento"],
  [false, "paused", "Criar loja", "Pendente"],
  [true, "error", "Publicar loja", "Erro"],
] as const)("encaminha para a loja: publicação %s, %s", async (publicando, etapa, titulo, estado) => {
  responder({ tema: { origem: "api", estado: "em_andamento" } });
  vi.spyOn(api, "statusGeracaoLoja").mockResolvedValue({ etapa, publicando });
  render(<ProcessoNaLista {...props} />);
  fireEvent.click(await screen.findByRole("button", { name: `${titulo} · ${estado} · Loja A` }));
  expect(props.loja).toHaveBeenCalledOnce();
});

it("abre o aquecimento individual sem disparar outra execução", async () => {
  responder({}, { andamento: { fase: "aquecendo" } });
  render(<ProcessoNaLista {...props} automacao />);
  fireEvent.click(await screen.findByRole("button", { name: "Aquecimento · Em andamento · Loja A" }));
  expect(props.aquecer).toHaveBeenCalledOnce();
});

it("mostra a fila e encaminha ao lote", () => {
  responder();
  render(<ProcessoNaLista {...props} lote={{ perfil_id: "p1", nome: "Loja A", estado: "na_fila", mensagem: "", motivo: null, tentativas: 0, andamento: null }} />);
  fireEvent.click(screen.getByRole("button", { name: "Aquecimento · Pendente · Loja A" }));
  expect(props.abrirLote).toHaveBeenCalledOnce();
});

it("prioriza a etapa em execução e abre seu histórico", async () => {
  responder({ dados: { estado: "erro", atualizado_em: "2026-01-02" }, idioma: { estado: "em_andamento", atualizado_em: "2026-01-01",
    logs: [{ estado: "em_andamento", origem: "api", mensagem: "Configurando idioma", data: "2026-01-01" }] } });
  render(<ProcessoNaLista {...props} />);
  fireEvent.click(await screen.findByRole("button", { name: "Idioma · Em andamento · Loja A" }));
  expect(screen.getByRole("log")).toHaveTextContent("Configurando idioma");
});
