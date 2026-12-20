import { writeFileSync } from "node:fs";
import { PluginKind, declareValuePlugin } from "@stryker-mutator/api/plugin";

let testes = [];

function teste({ id, name, fileName, startPosition }) {
  return { id, nome: name, arquivo: fileName ?? null, linha: startPosition ? startPosition.line + 1 : null };
}

function mutante({ mutant }) {
  return {
    arquivo: mutant.fileName,
    linha: mutant.location.start.line + 1,
    coluna: mutant.location.start.column + 1,
    linha_final: mutant.location.end.line + 1,
    coluna_final: mutant.location.end.column + 1,
    mutador: mutant.mutatorName,
    troca: mutant.replacement ?? "",
    estatico: Boolean(mutant.static),
    testes: mutant.coveredBy ?? [],
  };
}

const relator = {
  onDryRunCompleted({ result }) {
    testes = result.tests.map(teste);
  },
  onMutationTestingPlanReady({ mutantPlans }) {
    writeFileSync(process.env.PORTEIRO_PLANO, JSON.stringify({ testes, mutantes: mutantPlans.map(mutante) }));
    process.exit(0);
  },
};

export const strykerPlugins = [declareValuePlugin(PluginKind.Reporter, "porteiro-plano", relator)];
