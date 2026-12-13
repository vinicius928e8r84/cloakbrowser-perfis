import { afterEach, expect, it, vi } from "vitest";
import { crmApi } from "./crmApi";

afterEach(() => vi.restoreAllMocks());

it("mantém responsável, equipe e comentários ao criar, abrir e atualizar uma tarefa", async () => {
  const resposta = {
    id: "t1", titulo: "Catálogo", responsavel_id: "p1", responsavel_nome: "Pessoa de teste",
    equipe_id: "e1", equipe_nome: "Loja", links: [],
    eventos: [{ tipo: "comentario", pessoa_id: "p1", pessoa_nome: "Pessoa de teste" }],
  };
  vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.json(resposta));
  const pessoa = { id: "p1", nome: "Pessoa de teste" };
  const nova = await crmApi.criarTarefa({ titulo: "Catálogo", responsavel_id: "p1" });
  const detalhe = await crmApi.obterTarefa(nova.id);
  const editada = await crmApi.atualizarTarefa(nova.id, { estado: "fazendo" });
  for (const tarefa of [nova, detalhe, editada]) {
    expect(tarefa.responsavel).toEqual(pessoa);
    expect(tarefa.equipe).toEqual({ id: "e1", nome: "Loja" });
    expect(tarefa.eventos[0]?.pessoa).toEqual(pessoa);
    expect(tarefa.comentarios).toBe(1);
  }
});
