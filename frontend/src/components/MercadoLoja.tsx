import { PainelSeletorLoja } from "./SeletorLoja";
import { continentes } from "../lib/catalogoLoja";

const codigos = continentes.flatMap(({ paises }) => paises.map(({ codigo }) => codigo));
const nomes = new Map(continentes.flatMap(({ paises }) => paises.map(({ codigo, nome }) => [codigo, nome])));
const nomesParaCodigo = new Map(Array.from(nomes, ([codigo, nome]) => [nome.toLocaleLowerCase("pt-BR"), codigo]));

interface Props {
  valor: string;
  bloqueado: boolean;
  onChange: (valor: string) => void;
}

export function MercadoLoja({ valor, bloqueado, onChange }: Props) {
  const selecionados = new Set(valor === "*" ? codigos : valor.split(",").filter(Boolean).map((item) => {
    const texto = item.trim();
    return nomesParaCodigo.get(texto.toLocaleLowerCase("pt-BR")) ?? texto;
  }));
  const total = codigos.filter((codigo) => selecionados.has(codigo)).length;
  const mundo = total === codigos.length;
  const resumo = mundo ? "Mundo todo" : selecionados.size > 2
    ? `${selecionados.size} mercados selecionados`
    : Array.from(selecionados, (codigo) => nomes.get(codigo) ?? codigo).join(", ") || "Selecionar mercados";

  function alterar(grupo: string[], marcado: boolean) {
    const novaSelecao = new Set(selecionados);
    for (const codigo of grupo) {
      if (marcado) novaSelecao.add(codigo);
      else novaSelecao.delete(codigo);
    }
    onChange(codigos.every((codigo) => novaSelecao.has(codigo)) && novaSelecao.size === codigos.length
      ? "*" : Array.from(novaSelecao).sort().join(","));
  }

  return (
    <PainelSeletorLoja campo="Mercado" resumo={resumo} bloqueado={bloqueado} dica="Pesquisar continente ou país">
      {(coincide, filtrando) => {
        const grupos = continentes.map(({ nome, paises }) => ({
          nome,
          paises,
          encontrados: coincide(nome) ? paises : paises.filter((pais) => coincide(nome, pais.nome, pais.codigo)),
        })).filter(({ encontrados }) => encontrados.length > 0);
        const mostrarMundo = coincide("Mundo todo", "Todos");
        return (
          <div className="space-y-1">
            {mostrarMundo && (
              <label className="flex items-center gap-2 rounded-md px-2 py-1.5 hover:bg-slate-800">
                <input type="checkbox" checked={mundo}
                  ref={(input) => { if (input) input.indeterminate = total > 0 && !mundo; }}
                  onChange={(evento) => onChange(evento.target.checked ? "*" : "")} />
                Mundo todo
              </label>
            )}
            {grupos.map(({ nome, paises, encontrados }) => {
              const grupo = paises.map(({ codigo }) => codigo);
              const todos = grupo.every((codigo) => selecionados.has(codigo));
              const parcial = !todos && grupo.some((codigo) => selecionados.has(codigo));
              return (
                <div key={nome} className="grid grid-cols-[auto_1fr] items-start gap-2 rounded-md px-2 py-1.5 hover:bg-slate-800">
                  <input aria-label={nome} type="checkbox" className="mt-2" checked={todos}
                    ref={(input) => { if (input) input.indeterminate = parcial; }}
                    onChange={(evento) => alterar(grupo, evento.target.checked)} />
                  <details className="ui-expansivel ui-discreta" open={filtrando || undefined}>
                    <summary>{nome}</summary>
                    <div className="mt-1 space-y-1 pl-3">
                      {encontrados.map(({ codigo, nome: pais }) => (
                        <label key={codigo} className="flex items-center gap-2">
                          <input type="checkbox" checked={selecionados.has(codigo)}
                            onChange={(evento) => alterar([codigo], evento.target.checked)} />
                          {pais}
                        </label>
                      ))}
                    </div>
                  </details>
                </div>
              );
            })}
            {!mostrarMundo && !grupos.length && <p className="p-2 text-gray-400">Nenhum resultado.</p>}
          </div>
        );
      }}
    </PainelSeletorLoja>
  );
}
