import { vi } from "vitest";
import { atualizarGrupos, gruposApi, limparGrupos, readGroups, type LocalGroups } from "./localGroups";

export async function simularGrupos(iniciais: Partial<LocalGroups> = {}) {
  limparGrupos();
  let numero = 1;
  let dados = { ...readGroups(), ...iniciais };
  vi.spyOn(gruposApi, "ler").mockImplementation(async () => ({ versao: String(numero), dados }));
  vi.spyOn(gruposApi, "salvar").mockImplementation(async (pedido) => {
    if (pedido.versao !== String(numero)) throw Error("Revisão antiga");
    dados = pedido.dados;
    return { versao: String(++numero), dados };
  });
  await atualizarGrupos();
}
