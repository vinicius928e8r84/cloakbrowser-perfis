import type { StoreInfo } from "./lojaApiTipos";

const campos = [
  { nome: "endereço", campo: "public_address", dica: "Preencha o endereço comercial público completo." },
  { nome: "prazo de entrega", campo: "delivery_hours", dica: "Informe o prazo de entrega digital em horas, de 1 a 9999." },
  { nome: "telefone", campo: "phone", dica: "Preencha o telefone público de suporte." },
  { nome: "e-mail", campo: "email", dica: "Preencha o e-mail de contato da loja." },
] as const;

export type Pendencia = typeof campos[number];

export function pendenciasLoja(erro: string | undefined, info?: StoreInfo | null) {
  const lista = erro?.match(/^Dados necessários para publicar: ([^.]+)\./)?.[1]?.split(/,\s*/);
  if (!lista || lista.some(nome => !campos.some(c => c.nome === nome))) return null;
  return campos.filter(({ nome, campo }) => {
    if (!lista.includes(nome)) return false;
    const valor = info?.marketing_channels?.[campo] ?? "";
    if (campo === "delivery_hours") return !/^[1-9]\d{0,3}$/.test(valor);
    if (campo === "email") return info?.use_store_marketing !== false || !/^[^\s@]+@[^\s@]+$/.test(valor);
    return !valor.trim();
  });
}
