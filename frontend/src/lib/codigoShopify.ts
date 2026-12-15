function decodificar(chave: string): Uint8Array<ArrayBuffer> {
  const texto = chave.replace(/\s/g, "").toUpperCase().replace(/=+$/, "");
  if (!/^[A-Z2-7]+$/.test(texto) || ![0, 2, 4, 5, 7].includes(texto.length % 8)) {
    throw new Error("Confira a chave 2FA da Shopify.");
  }
  const alfabeto = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
  const bytes = new Uint8Array(Math.floor(texto.length * 5 / 8));
  let acumulado = 0, bits = 0, indice = 0;
  for (const letra of texto) {
    acumulado = (acumulado << 5) | alfabeto.indexOf(letra);
    bits += 5;
    if (bits >= 8) {
      bits -= 8;
      bytes[indice++] = (acumulado >>> bits) & 255;
    }
  }
  if ((acumulado & ((1 << bits) - 1)) !== 0) throw new Error("Confira a chave 2FA da Shopify.");
  return bytes;
}

export async function codigoShopify(chave: string, instante = Date.now()): Promise<string> {
  const segredo = decodificar(chave);
  const contador = new ArrayBuffer(8);
  new DataView(contador).setBigUint64(0, BigInt(Math.floor(instante / 30_000)));
  const cryptoKey = await crypto.subtle.importKey("raw", segredo, { name: "HMAC", hash: "SHA-1" }, false, ["sign"]);
  const resumo = new Uint8Array(await crypto.subtle.sign("HMAC", cryptoKey, contador));
  const offset = resumo[resumo.length - 1]! & 15;
  const numero = new DataView(resumo.buffer).getUint32(offset) & 0x7fffffff;
  return (numero % 1_000_000).toString().padStart(6, "0");
}
