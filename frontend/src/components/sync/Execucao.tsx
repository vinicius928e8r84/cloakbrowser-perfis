import { useAvisoDeCopia } from "../../hooks/useAvisoDeCopia";
import { Segmentado } from "../Segmentado";
import { useState } from "react";
import { ArrowRight, Clock3, RefreshCw } from "lucide-react";
import { BotaoDeCopia } from "../AcoesDoCampo";
import { tema } from "../../lib/temaClocap";
import { ModalDoPainel } from "../ModalDoPainel";
import { Bloco, Campo, RodapeSync, Selo } from "./ui";
import { hora, type TelaProps } from "./modelo";

export function Sincronizacao({ op, dados, salvar }: TelaProps) {
  const [aberto, abrir] = useState(false),
    [teste, testar] = useState(true),
    [destino, escolher] = useState(dados.ativo);
  const [opcoes, config] = useState<string[]>(["Copiar imagens", "Copiar tags"]),
    [descricao, desc] = useState("Copiar da vitrine"),
    [marcas, marca] = useState(""),
    [contexto, context] = useState("");
  const [previa, mostrar] = useState(false);
  function executar() {
    const catalogo = [...(dados.catalogos[destino] ?? [])],
      mapas = [...(dados.mapas[destino] ?? [])];
    const logs = dados.vitrine.map((p) => {
      const vinculo = mapas.find((m) => m.origem === p.id);
      const id = vinculo?.destino ?? String(Math.max(2000, ...catalogo.map((c) => Number(c.id))) + 1);
      const idx = catalogo.findIndex((c) => c.id === id);
      const titulo = opcoes.includes("White-label títulos")
        ? marcas
            .split(",")
            .map((m) => m.trim())
            .filter(Boolean)
            .reduce((t, m) => t.split(m).join("").trim(), p.titulo) || p.titulo
        : p.titulo;
      const copia = {
        ...p,
        id,
        titulo,
        imagens: opcoes.includes("Copiar imagens") ? p.imagens : [],
        tags: opcoes.includes("Copiar tags") ? p.tags : "",
        descricao: descricao === "Sem descrição" ? "" : p.descricao,
      };
      if (idx < 0) catalogo.push(copia);
      else catalogo[idx] = copia;
      if (!vinculo) mapas.push({ origem: p.id, destino: id });
      return p.titulo + " · " + (idx < 0 ? "Inclusão" : "Atualização");
    });
    if (opcoes.some((o) => o.includes("IA"))) logs.push("Opções de IA registradas para a integração futura.");
    salvar({
      ...dados,
      catalogos: teste ? dados.catalogos : { ...dados.catalogos, [destino]: catalogo },
      mapas: teste ? dados.mapas : { ...dados.mapas, [destino]: mapas },
      execucoes: [{ hora: hora(), destino, teste, logs }, ...dados.execucoes],
    });
    abrir(false);
  }
  return (
    <>
      <Bloco titulo="Vitrine e checkout">
        <div className="flex flex-wrap items-center gap-3">
          <strong>{op.vitrine?.nome ?? "Site externo"}</strong>
          <ArrowRight size={17} />
          <strong>{dados.ativo}</strong>
          <button className={tema.botaoSecundario + " ml-auto"} onClick={() => mostrar(true)}>
            Pré-visualizar
          </button>
          <button disabled={!dados.vitrine.length} className={tema.botaoPrimario} onClick={() => abrir(true)}>
            <RefreshCw size={16} />
            Nova sincronização
          </button>
        </div>
      </Bloco>
      <section>
        <h2 className="titulo-organizacao">Histórico de sincronizações</h2>
        <div className="ui-lista">
          {dados.execucoes.length ? dados.execucoes.map((r, i) => {
            const titulo = <>
              <Clock3 size={17} aria-hidden="true" />
              <span>{r.destino} · {r.teste ? "Dry-run" : "Sincronização local"}</span>
              <span className="ui-resumo">{r.hora}</span>
            </>;
            return r.logs.length ? (
              <details className="ui-expansivel" key={i}>
                <summary>{titulo}</summary>
                <div>
                  <ul className="space-y-1 text-[13px] auxiliar-equipe">
                    {r.logs.map((l, j) => <li key={j}>{l}</li>)}
                  </ul>
                </div>
              </details>
            ) : <div key={i} className="ui-linha">{titulo}</div>;
          }) : <p className="ui-linha auxiliar-equipe">As execuções e seus logs aparecerão aqui.</p>}
        </div>
      </section>
      {previa && (
        <ModalDoPainel title="Prévia da sincronização" tamanho="amplo" onClose={() => mostrar(false)}>
          <div className="corpo-modal grid gap-3">
            <p>Destino · {dados.ativo}</p>
            {!!dados.vitrine.length && <ul className="ui-lista">
              {dados.vitrine.map((p) => (
                <li className="ui-linha justify-between" key={p.id}>
                  {p.titulo}
                  <Selo>
                    {dados.mapas[dados.ativo]?.some((m) => m.origem === p.id) ? "Atualizar" : "Incluir"}
                  </Selo>
                </li>
              ))}
            </ul>}
            {!dados.vitrine.length && <p>Catálogo vazio.</p>}
          </div>
        </ModalDoPainel>
      )}
      {aberto && (
        <ModalDoPainel title="Nova sincronização" tamanho="amplo" onClose={() => abrir(false)}>
          <div className="corpo-modal grid gap-4">
            <Campo label="Checkout de destino">
              <select className={tema.campo} value={destino} onChange={(e) => escolher(e.target.value)}>
                {dados.pool.map((s) => (
                  <option key={s}>{s}</option>
                ))}
              </select>
            </Campo>
            <div className="ui-lista" role="group" aria-label="Opções de sincronização">
              {[
                "Nomes com IA",
                "Descrição com IA",
                "Imagens com IA",
                "White-label títulos",
                "Copiar imagens",
                "Copiar tags",
              ].map((o) => (
                <label className="ui-linha cursor-pointer justify-between" key={o}>
                  {o}
                  <input
                    type="checkbox"
                    checked={opcoes.includes(o)}
                    onChange={(e) => config(e.target.checked ? [...opcoes, o] : opcoes.filter((s) => s !== o))}
                  />
                </label>
              ))}
            </div>
            {opcoes.some((o) => o.includes("IA")) && (
              <Campo label="Contexto para IA">
                <input className={tema.campo} value={contexto} onChange={(e) => context(e.target.value)} />
              </Campo>
            )}
            {opcoes.includes("White-label títulos") && (
              <Campo label="Marcas a remover (separadas por vírgula)">
                <input className={tema.campo} value={marcas} onChange={(e) => marca(e.target.value)} />
              </Campo>
            )}
            <Campo label="Descrição">
              <select className={tema.campo} value={descricao} onChange={(e) => desc(e.target.value)}>
                <option>Copiar da vitrine</option>
                <option>Sem descrição</option>
              </select>
            </Campo>
            <label className="flex cursor-pointer items-center justify-between gap-3 text-sm">
              Dry-run (somente pré-visualizar)
              <input type="checkbox" role="switch" checked={teste} onChange={(e) => testar(e.target.checked)} />
            </label>
          </div>
          <RodapeSync fechar={() => abrir(false)}>
            <button className={tema.botaoPrimario} onClick={executar}>
              {teste ? "Simular sincronização" : "Sincronizar na prévia"}
            </button>
          </RodapeSync>
        </ModalDoPainel>
      )}
    </>
  );
}
const exemploCopiado = "Exemplo copiado.";

export function Script({ op, dados, salvar }: TelaProps) {
  const [aba, tab] = useState(op.tipo === "Site externo" ? "Site externo" : "Vitrine"),
    [status, ver] = useState(false);
  const [msg, avisar] = useAvisoDeCopia("");
  const trecho =
    '<script src="https://cdn.example.invalid/ligsync.js" data-op="' +
    encodeURIComponent(op.id) +
    '" async></script>';
  return (
    <>
      <Segmentado rotulo="Origem do script" className="ui-abas-operacao" itens={["Vitrine", "Site externo"]} valor={aba} alterar={tab} />
      {aba === "Vitrine" ? (
        <>
          <Bloco titulo="Checkout de destino">
            <p>
              {op.vitrine?.nome ?? "Site externo"} → <strong>{dados.ativo}</strong>
            </p>
          </Bloco>
          <Bloco titulo="Script da vitrine">
            <Selo cor={dados.instalado ? "verde" : "cinza"}>
              {status || dados.instalado
                ? dados.instalado
                  ? "Instalado na prévia"
                  : "Sem instalação local"
                : "Status desconhecido"}
            </Selo>
            <div className="flex flex-wrap gap-2">
              <button className={tema.botaoSecundario} onClick={() => ver(true)}>
                Verificar status
              </button>
              <button
                className={dados.instalado ? tema.botaoPerigo : tema.botaoPrimario}
                onClick={() => {
                  salvar({ ...dados, instalado: !dados.instalado });
                  ver(true);
                }}
              >
                {dados.instalado ? "Remover da prévia" : "Simular instalação"}
              </button>
            </div>
          </Bloco>
        </>
      ) : (
        <Bloco titulo="Snippet para site externo">
          <form
            className="flex flex-wrap items-end gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              salvar({ ...dados, site: String(new FormData(e.currentTarget).get("site")) });
              avisar("Site salvo na prévia.");
            }}
          >
            <Campo label="URL do site externo">
              <input
                className={tema.campo}
                name="site"
                type="url"
                required
                defaultValue={dados.site}
                placeholder="https://"
              />
            </Campo>
            <button className={tema.botaoSecundario}>Salvar site</button>
          </form>
          <p>Exemplo para o &lt;head&gt; do site. O endereço do script é ilustrativo.</p>
          <pre className="max-w-full overflow-x-auto rounded-xl bg-(--ui-neutro) p-4 text-xs" tabIndex={0}>{trecho}</pre>
          <BotaoDeCopia rotulo="Copiar exemplo" formato="secundario" copiado={msg === exemploCopiado}
            onClick={async () => {
              try {
                await navigator.clipboard.writeText(trecho);
                avisar(exemploCopiado, true);
              } catch {
                avisar("Selecione e copie o trecho acima.");
              }
            }} />
          <p role="status">{msg}</p>
        </Bloco>
      )}
    </>
  );
}
