import { webcrypto } from "node:crypto";
import { afterEach, expect, it, vi } from "vitest";
import { codigoShopify } from "./codigoShopify";

afterEach(() => vi.unstubAllGlobals());
const chaveRFC = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ";

it.each([
  [59, "287082"], [1111111109, "081804"], [1111111111, "050471"],
  [1234567890, "005924"], [2000000000, "279037"], [20000000000, "353130"],
])("confere o vetor público RFC 6238 no segundo %s", async (segundos, esperado) => {
  vi.stubGlobal("crypto", webcrypto);
  expect(await codigoShopify(chaveRFC, segundos * 1000)).toBe(esperado);
});

it("aceita espaços, minúsculas e padding e troca na virada dos 30 segundos", async () => {
  vi.stubGlobal("crypto", webcrypto);
  expect(await codigoShopify(" gezdgnbv gy3tqojq gezdgnbv gy3tqojq==== ", 59000)).toBe("287082");
  expect(await codigoShopify(chaveRFC, 59999)).toBe("287082");
  expect(await codigoShopify(chaveRFC, 60000)).not.toBe("287082");
});

it.each(["", "123456", "A", "AB", "0INVALIDO", "otpauth://totp/exemplo"])("rejeita uma chave inválida", async chave => {
  await expect(codigoShopify(chave)).rejects.toThrow("Confira a chave");
});
