import { ModalDoPainel } from "./ModalDoPainel";
import { useState } from "react";
import { Pencil, X } from "lucide-react";
import type { ItemDaLista, ListaDoPais } from "../lib/listasApi";
import { TIPOS, chaveDoItem, type Aba } from "../lib/listasLogica";

interface TabelaDaListaProps {
  lista: ListaDoPais;
  base: ListaDoPais | undefined;
  somenteLeitura: boolean;
  falhas?: Record<string, { falhas: number; de: number }>;
  onMudar: (lista: ListaDoPais) => void;
}

const TEXTO_DO_NOVO: Record<Aba, string> = {
  sites: "Novo site, por exemplo uol.com.br",
  buscas: "Nova busca, por exemplo horário do mercado",
};

function AvisoDeFalha({ falha }: { falha?: { falhas: number; de: number } }) {
  if (!falha) return null;
  return (
    <p className="mt-0.5 text-xs text-amber-400">
      ⚠ Falhou em {falha.falhas} das últimas {falha.de} visitas. Vale trocar por outro.
    </p>
  );
}

export function TabelaDaLista({ lista, base, somenteLeitura, falhas, onMudar }: TabelaDaListaProps) {
  const [editar, definir] = useState<{ indice: number; texto: string }>();
  const [aba, setAba] = useState<Aba>("sites");
  const [procura, setProcura] = useState("");
  const [tipo, setTipo] = useState("");
  const [novoTexto, setNovoTexto] = useState("");
  const [novoTipo, setNovoTipo] = useState<string>(TIPOS[0] ?? "");
  const [novaCidade, setNovaCidade] = useState(false);
  const [aviso, setAviso] = useState<string | null>(null);

  const itens = lista[aba];
  const conhecidos = new Set((base?.[aba] ?? []).map(chaveDoItem));
  const visiveis = itens
    .map((item, indice) => ({ item, indice }))
    .filter(({ item }) => !tipo || item.tipo === tipo)
    .filter(({ item }) => item.texto.toLowerCase().includes(procura.trim().toLowerCase()));

  const trocarItens = (novos: ItemDaLista[]) => onMudar({ ...lista, [aba]: novos });
  const mudarItem = (indice: number, parte: Partial<ItemDaLista>) =>
    trocarItens(itens.map((item, i) => (i === indice ? { ...item, ...parte } : item)));

  const adicionar = () => {
    const texto = novoTexto.trim();
    if (!texto) return;
    if (itens.some((item) => item.texto.toLowerCase() === texto.toLowerCase())) {
      setAviso(`“${texto}” já está na lista.`);
      return;
    }
    const novo: ItemDaLista =
      aba === "buscas"
        ? { texto, tipo: novoTipo, com_cidade: novaCidade }
        : { texto, tipo: novoTipo };
    trocarItens([novo, ...itens]);
    setNovoTexto("");
    setAviso(null);
  };

  const trocarAba = (nova: Aba) => {
    setAba(nova);
    setTipo("");
    setAviso(null);
  };

  return (
    <div className="space-y-3">
      <div className="flex gap-1" role="tablist">
        {(["sites", "buscas"] as const).map((id) => (
          <button
            key={id}
            role="tab"
            aria-selected={aba === id}
            onClick={() => trocarAba(id)}
            className={`rounded border px-3 py-1 text-xs ${
              aba === id
                ? "border-border bg-surface-3 text-gray-100"
                : "border-transparent text-gray-500 hover:text-gray-300"
            }`}
          >
            {id === "sites" ? "Sites" : "Buscas"} ({lista[id].length})
          </button>
        ))}
      </div>

      <input
        className="input"
        aria-label="Procurar na lista"
        placeholder="Procurar na lista"
        value={procura}
        onChange={(e) => setProcura(e.target.value)}
      />

      <div className="flex flex-wrap gap-1" aria-label="Filtro por tipo">
        <button
          onClick={() => setTipo("")}
          aria-pressed={tipo === ""}
          className={`rounded-full px-2 py-0.5 text-xs ${tipo === "" ? "bg-surface-3 text-gray-100" : "text-gray-500"}`}
        >
          todos
        </button>
        {TIPOS.map((t) => (
          <button
            key={t}
            onClick={() => setTipo(t)}
            aria-pressed={tipo === t}
            className={`rounded-full px-2 py-0.5 text-xs ${tipo === t ? "bg-surface-3 text-gray-100" : "text-gray-500"}`}
          >
            {t} {itens.filter((item) => item.tipo === t).length}
          </button>
        ))}
      </div>

      {!somenteLeitura && (
        <div className="flex flex-wrap items-center gap-2">
          <input
            className="input min-w-0 flex-1"
            aria-label={TEXTO_DO_NOVO[aba]}
            placeholder={TEXTO_DO_NOVO[aba]}
            value={novoTexto}
            onChange={(e) => setNovoTexto(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && adicionar()}
          />
          <select
            className="input w-44"
            aria-label="Tipo do novo item"
            value={novoTipo}
            onChange={(e) => setNovoTipo(e.target.value)}
          >
            {TIPOS.map((t) => (
              <option key={t}>{t}</option>
            ))}
          </select>
          {aba === "buscas" && (
            <label className="flex items-center gap-1 text-xs text-gray-400">
              <input
                type="checkbox"
                checked={novaCidade}
                onChange={(e) => setNovaCidade(e.target.checked)}
              />
              <span>com cidade (novo)</span>
            </label>
          )}
          <button className="btn-secondary" onClick={adicionar} disabled={!novoTexto.trim()}>
            Adicionar
          </button>
        </div>
      )}
      {aviso && (
        <p role="alert" className="text-xs text-amber-400">
          {aviso}
        </p>
      )}

      {editar && !somenteLeitura && <ModalDoPainel title="Endereço da lista" onClose={() => definir(undefined)}>
        <div className="corpo-modal campos-modal"><label><span className="label">URL</span>
          <input className="input" value={editar.texto} onChange={e => definir({ ...editar, texto: e.target.value })} />
        </label></div>
        <footer className="rodape-modal">
          <button className="btn-secondary" onClick={() => definir(undefined)}>Cancelar</button>
          <button className="btn-primary" disabled={!editar.texto.trim()} onClick={() => {
            mudarItem(editar.indice, { texto: editar.texto.trim() });
            definir(undefined);
          }}>Salvar</button>
        </footer>
      </ModalDoPainel>}
      <table className="w-full text-sm">
        <tbody>
          {visiveis.map(({ item, indice }) => (
            <tr
              key={indice}
              data-novo={conhecidos.has(chaveDoItem(item)) ? undefined : "sim"}
              className={conhecidos.has(chaveDoItem(item)) ? "" : "bg-green-500/10"}
            >
              {aba === "sites" && !somenteLeitura && <td className="pr-2">
                <button className="p-2" aria-label={"Editar endereço " + item.texto}
                  onClick={() => definir({ indice, texto: item.texto })}><Pencil size={15} /></button>
              </td>}
              <td className="w-full py-1 pr-2">
                <input
                  className="input"
                  aria-label={`Texto de ${item.texto}`}
                  value={item.texto}
                  disabled={somenteLeitura}
                  onChange={(e) => mudarItem(indice, { texto: e.target.value })}
                />
                {aba === "sites" && <AvisoDeFalha falha={falhas?.[item.texto.trim().toLowerCase()]} />}
              </td>
              <td className="py-1 pr-2">
                <select
                  className="input w-44"
                  aria-label={`Tipo de ${item.texto}`}
                  value={item.tipo}
                  disabled={somenteLeitura}
                  onChange={(e) => mudarItem(indice, { tipo: e.target.value })}
                >
                  {TIPOS.map((t) => (
                    <option key={t}>{t}</option>
                  ))}
                </select>
              </td>
              {aba === "buscas" && (
                <td className="py-1 pr-2">
                  <label className="flex items-center gap-1 whitespace-nowrap text-xs text-gray-400">
                    <input
                      type="checkbox"
                      aria-label={`Com cidade: ${item.texto}`}
                      checked={item.com_cidade === true}
                      disabled={somenteLeitura}
                      onChange={(e) => mudarItem(indice, { com_cidade: e.target.checked })}
                    />
                    <span>com cidade</span>
                  </label>
                </td>
              )}
              <td className="py-1">
                {!somenteLeitura && (
                  <button
                    aria-label={`Tirar ${item.texto}`}
                    title="Tirar da lista"
                    onClick={() => trocarItens(itens.filter((_, i) => i !== indice))}
                    className="text-gray-500 hover:text-red-400"
                  >
                    <X className="h-4 w-4" />
                  </button>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {visiveis.length === 0 && (
        <p className="text-xs text-gray-500">
          {itens.length === 0 ? "Nada nesta lista ainda." : "Nada bate com o que você procurou."}
        </p>
      )}
    </div>
  );
}
