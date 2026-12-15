import { expect, it } from "vitest";
import { lerLoteDePerfis } from "./importarPerfis";

it("importa a chave e a recuperação da Shopify sem associá-las ao Outlook ou redirect", async () => {
  const shopify = {email: "teste@example.org", password: "teste", two_factor: "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ", recovery_codes: "AAAA-BBBB-CCCC\nDDDD-EEEE-FFFF", apps: {online_store: {client_id: "teste", client_secret: "ficticio", domain: "teste.myshopify.com"}}};
  const outlook = {email: shopify.email, password: shopify.password};
  const file = new File([JSON.stringify({user: {email: shopify.email}, logins: {outlook, shopify}})], "user.txt");
  const {perfis} = await lerLoteDePerfis([{kind: "file", file}]);
  expect(perfis[0]?.user.logins).toEqual({outlook, shopify});
});

it("recusa códigos de recuperação em formato não textual", async () => {
  const file = new File([JSON.stringify({user: {first_name: "Teste"}, logins: {shopify: {recovery_codes: [123]}}})], "user.txt");
  await expect(lerLoteDePerfis([{kind: "file", file}])).rejects.toThrow("recovery_codes precisa estar entre aspas");
});
