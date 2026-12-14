import { expect, it } from "vitest";
import { lerLoteDePerfis } from "./importarPerfis";

function importar(email: string, chave: string) {
  const dados = { user: { email }, logins: { [chave]: { email, password: "teste" } } };
  const file = new File([JSON.stringify(dados)], "user.txt");
  return lerLoteDePerfis([{ kind: "file", file }]);
}

it.each([
  ["GMAIL.COM", "email", "gmail"],
  ["hotmail.com", "gmail", "outlook"],
  ["outlook.com", "email", "outlook"],
  ["example.org", "outlook", "outlook"],
])("classifica %s em %s pelo domínio ou pela indicação explícita", async (dominio, chave, destino) => {
  const email = `teste@${dominio}`;
  const { perfis } = await importar(email, chave);
  expect(perfis[0]?.user.logins).toEqual({ [destino]: { email, password: "teste" } });
});

it("pede o provedor de um domínio desconhecido", async () => {
  await expect(importar("teste@gmail.com.example.org", "email")).rejects.toThrow("identificar o provedor");
});
