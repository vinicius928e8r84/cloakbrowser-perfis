import { readFileSync } from "node:fs";
import postcss from "postcss";
import { expect, it } from "vitest";
import { tema } from "../lib/temaClocap";

const css = postcss.parse(readFileSync("src/styles/sistema.css", "utf8"));

function declaracoes(classe: string) {
  const valores: Record<string, string> = {};
  css.walkRules(regra => {
    if (regra.parent?.type !== "root") return;
    if (!regra.selectors.includes(classe) && regra.selector !== ":is(.btn-primary, .btn-secondary, .btn-danger)") return;
    regra.walkDecls(item => { valores[item.prop] = item.value; });
  });
  return valores;
}

it("centraliza as medidas e a paleta dos dois temas", () => {
  const tokens: Record<string, string> = {};
  css.walkRules(":root", regra => { regra.walkDecls(item => { tokens[item.prop] = item.value; }); });
  expect(tokens).toMatchObject({
    "--ui-altura": "40px", "--ui-raio": "10px", "--ui-raio-cartao": "15px",
    "--ui-tamanho-icone": "32px", "--ui-raio-icone": "8px", "--ui-acao": "#0672ea",
    "--ui-painel": "light-dark(#fff, #16191f)", "--ui-auxiliar": "light-dark(#687080, #adb6c4)",
  });
});

it.each([
  [tema.botaoPrimario, "--ui-acao"], [tema.botaoSecundario, "--ui-painel"], [tema.botaoPerigo, "--ui-perigo"],
])("vincula %s ao mesmo tamanho e ao papel de cor correto", (classe, cor) => {
  const estilo = declaracoes("." + classe);
  expect(estilo["min-height"]).toBe("var(--ui-altura)");
  expect(estilo["border-radius"]).toBe("var(--ui-raio)");
  expect(estilo.background ?? estilo["background-color"]).toBe("var(" + cor + ")");
});

it("mantém a escala das páginas e adapta os recuos em telas estreitas", () => {
  const base: Record<string, string> = {};
  const celular: Record<string, string> = {};
  const medidas = postcss.parse(readFileSync("src/styles/medidas.css", "utf8"));
  medidas.walkRules(":root", regra => {
    const destino = regra.parent?.type === "root" ? base : celular;
    regra.walkDecls(item => { destino[item.prop] = item.value; });
  });
  expect(base).toMatchObject({
    "--ui-texto-titulo": "30px", "--ui-texto-modal": "20px", "--ui-texto-secao": "17px",
    "--ui-texto-corpo": "14px", "--ui-texto-rotulo": "13px", "--ui-texto-apoio": "12px",
    "--ui-espaco-acao": "8px", "--ui-espaco-campo": "16px", "--ui-espaco-secao": "24px",
  });
  expect(celular).toMatchObject({
    "--ui-texto-titulo": "24px", "--ui-margem": "16px", "--ui-recuo": "16px",
    "--ui-recuo-modal": "16px", "--ui-espaco-secao": "20px",
  });
});
