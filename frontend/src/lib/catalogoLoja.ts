// Idiomas: tabelas ISO 639-3 publicadas por https://iso639-3.sil.org/code_tables/download_tables.
// Mercados: agrupamentos regionais do Unicode CLDR 47, com a Antártida em grupo próprio.
import idiomasIso from "./idiomas-loja.json";
import mercados from "./mercados-loja.json";

const idiomasPt = new Intl.DisplayNames("pt-BR", { type: "language", fallback: "none" });
const moedasPt = new Intl.DisplayNames("pt-BR", { type: "currency" });
const paisesPt = new Intl.DisplayNames("pt-BR", { type: "region" });
const comparar = new Intl.Collator("pt-BR").compare;

export const idiomasLoja = Object.entries(idiomasIso)
  .map(([codigo, nome]) => [codigo, idiomasPt.of(codigo) ?? nome] as const)
  .sort((a, b) => comparar(a[1], b[1]));

export const moedasLoja = Intl.supportedValuesOf("currency").map(
  (codigo) => [codigo, `${codigo} — ${moedasPt.of(codigo)}`] as const,
);

export const continentes = Object.entries(mercados).map(([nome, codigos]) => ({
  nome,
  paises: codigos.map((codigo) => ({ codigo, nome: paisesPt.of(codigo) ?? codigo }))
    .sort((a, b) => comparar(a.nome, b.nome)),
}));

const regioesFuso: Record<string, string> = {
  Africa: "África",
  America: "América",
  Antarctica: "Antártida",
  Arctic: "Ártico",
  Asia: "Ásia",
  Atlantic: "Atlântico",
  Australia: "Austrália Oceania",
  Europe: "Europa",
  Indian: "Índico",
  Pacific: "Pacífico Oceania",
};

export function opcoesFuso() {
  const agora = new Date();
  return ["UTC", ...Intl.supportedValuesOf("timeZone")].map((fuso) => {
    const partes = new Intl.DateTimeFormat("en-GB", {
      timeZone: fuso, timeZoneName: "longOffset", hour: "2-digit", minute: "2-digit", hourCycle: "h23",
    }).formatToParts(agora);
    const valor = (tipo: Intl.DateTimeFormatPartTypes) => partes.find((parte) => parte.type === tipo)?.value;
    const desvio = valor("timeZoneName")?.replace("GMT", "UTC");
    const regiao = regioesFuso[fuso.split("/")[0] ?? ""] ?? "";
    return [fuso, `${fuso} — ${desvio === "UTC" ? "UTC+00:00" : desvio} · ${valor("hour")}:${valor("minute")}`, regiao] as const;
  });
}
