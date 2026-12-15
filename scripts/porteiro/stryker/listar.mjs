import { readFileSync, writeFileSync } from "node:fs";
import path from "node:path";
import { Instrumenter } from "@stryker-mutator/instrumenter";

const mudo = {
  debug() {}, info() {}, warn() {}, error() {}, trace() {}, fatal() {},
  isDebugEnabled: () => false, isTraceEnabled: () => false, isInfoEnabled: () => false,
  isWarnEnabled: () => false, isErrorEnabled: () => false, isFatalEnabled: () => false,
};
const [pasta, pedido, saida] = process.argv.slice(2);
const faixas = JSON.parse(readFileSync(pedido, "utf8"));

function faixa([linha, coluna, linhaFinal, colunaFinal]) {
  return { start: { line: linha - 1, column: coluna }, end: { line: linhaFinal - 1, column: colunaFinal } };
}

const entradas = Object.entries(faixas).map(([nome, onde]) => ({
  name: path.resolve(pasta, nome),
  mutate: onde === true ? true : onde.map(faixa),
  content: readFileSync(path.resolve(pasta, nome), "utf8"),
}));
const opcoes = { plugins: null, excludedMutations: [], ignorers: [], noHeader: false };
const { mutants } = await new Instrumenter(mudo).instrument(entradas, opcoes);
const achados = mutants.map((m) => ({
  arquivo: path.relative(pasta, m.fileName).split(path.sep).join("/"),
  linha: m.location.start.line + 1,
  coluna: m.location.start.column + 1,
  linha_final: m.location.end.line + 1,
  coluna_final: m.location.end.column + 1,
  mutador: m.mutatorName,
  troca: m.replacement,
}));
writeFileSync(saida, JSON.stringify(achados));
