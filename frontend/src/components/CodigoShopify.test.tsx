import { webcrypto } from "node:crypto";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { CodigoShopify } from "./CodigoShopify";
import { RecuperacaoShopify } from "./RecuperacaoShopify";

const chave = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ";
const label = "Código de 6 dígitos da Shopify";
afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });

it("mostra o código, copia somente os seis dígitos e renova na virada", async () => {
  vi.stubGlobal("crypto", webcrypto);
  const agora = vi.spyOn(Date, "now").mockReturnValue(59000);
  const copiar = vi.fn().mockResolvedValue(undefined);
  vi.stubGlobal("navigator", { clipboard: { writeText: copiar } });
  render(<CodigoShopify chave={chave} />);
  await waitFor(() => expect((screen.getByLabelText(label) as HTMLInputElement).value).toBe("287082"));
  expect(screen.getByText("Atualiza em 1s")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", {name: `Copiar ${label}`}));
  await waitFor(() => expect(copiar).toHaveBeenCalledWith("287082"));
  agora.mockReturnValue(60000);
  await waitFor(() => expect((screen.getByLabelText(label) as HTMLInputElement).value).not.toBe("287082"));
  await waitFor(() => expect((screen.getByLabelText(label) as HTMLInputElement).value).toMatch(/^\d{6}$/));
  expect(screen.getByText("Atualiza em 30s")).toBeTruthy();
  expect(screen.getByRole("button", {name: `Copiar ${label}`}).getAttribute("title")).toBe(`Copiar ${label}`);
});

it("limpa código e cópia ao apagar ou invalidar a chave", async () => {
  vi.stubGlobal("crypto", webcrypto);
  const { rerender } = render(<CodigoShopify chave={chave} />);
  await waitFor(() => expect((screen.getByLabelText(label) as HTMLInputElement).value).toMatch(/^\d{6}$/));
  rerender(<CodigoShopify chave="" />);
  expect((screen.getByLabelText(label) as HTMLInputElement).value).toBe("");
  expect((screen.getByRole("button", {name: `Copiar ${label}`}) as HTMLButtonElement).disabled).toBe(true);
  rerender(<CodigoShopify chave="INVALIDO!" />);
  await waitFor(() => expect(screen.getByRole("alert").textContent).toContain("Confira a chave"));
  expect((screen.getByLabelText(label) as HTMLInputElement).value).toBe("");
});

it("ignora uma geração pendente ao trocar de chave", async () => {
  let concluir!: (key: CryptoKey) => void;
  vi.stubGlobal("crypto", {subtle: {importKey: () => new Promise<CryptoKey>(resolve => { concluir = resolve; }), sign: webcrypto.subtle.sign.bind(webcrypto.subtle)}});
  const { rerender } = render(<CodigoShopify chave={chave} />);
  rerender(<CodigoShopify chave="" />);
  const key = await webcrypto.subtle.importKey("raw", new TextEncoder().encode("12345678901234567890"), {name: "HMAC", hash: "SHA-1"}, false, ["sign"]);
  await act(async () => { concluir(key); });
  expect((screen.getByLabelText(label) as HTMLInputElement).value).toBe("");
});

it("mantém códigos de recuperação em linhas separadas e permite revelar", () => {
  const onChange = vi.fn();
  render(<RecuperacaoShopify valor={"AAAA-BBBB-CCCC\nDDDD-EEEE-FFFF"} disabled={false} onChange={onChange} />);
  const campo = screen.getByLabelText("Códigos de recuperação da Shopify") as HTMLTextAreaElement;
  expect(campo.value).toBe("AAAA-BBBB-CCCC\nDDDD-EEEE-FFFF");
  fireEvent.change(campo, {target: {value: "GGGG-HHHH-IIII\nJJJJ-KKKK-LLLL"}});
  expect(onChange).toHaveBeenCalledWith("GGGG-HHHH-IIII\nJJJJ-KKKK-LLLL");
  fireEvent.click(screen.getByRole("button", {name: "Mostrar Códigos de recuperação da Shopify"}));
  expect(screen.getByRole("button", {name: "Ocultar Códigos de recuperação da Shopify"})).toBeTruthy();
});
