import { Segmentado } from "./Segmentado";
import { CampoBusca } from "./CampoBusca";
import { ModalDoPainel } from "./ModalDoPainel";
import { useState } from "react";
import { MenuDeAcoes } from "./MenuDeAcoes";
import { Pencil, Trash2 } from "lucide-react";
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
      <Segmentado abas rotulo="Listas de aquecimento" itens={["sites", "buscas"] as const} valor={aba} alterar={trocarAba}
        texto={id => (id === "sites" ? "Sites" : "Buscas") + " (" + lista[id].length + ")"} />

      <CampoBusca rotulo="Procurar na lista" className="busca-ampla" valor={procura} alterar={setProcura} />

      <Segmentado rotulo="Filtro por tipo" className="segmentos-tipos" itens={["", ...TIPOS]} valor={tipo} alterar={setTipo}
        texto={t => t ? t + " " + itens.filter(item => item.tipo === t).length : "todos"} />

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
                type="checkbox" role="switch"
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

      {editar && !somenteLeitura && <ModalDoPainel tamanho="compacto" title="Endereço da lista" onClose={() => definir(undefined)}>
        <div className="corpo-modal campos-modal"><label><span className="label">URL</span>
          <input className="input" value={editar.texto} onChange={e => definir({ ...editar, texto: e.target.value })} />
        </label></div>
        <footer className="rodape-modal">
          <button type="button" className="btn-secondary" onClick={() => definir(undefined)}>Cancelar</button>
          <button type="button" className="btn-primary" disabled={!editar.texto.trim()} onClick={() => {
            mudarItem(editar.indice, { texto: editar.texto.trim() });
            definir(undefined);
          }}>Salvar</button>
        </footer>
      </ModalDoPainel>}
      <div className="rolagem-lista-aquecimento">
        <table className="w-full text-sm" aria-label={aba === "sites" ? "Sites" : "Buscas"}>
          <thead><tr>
            <th scope="col">{aba === "sites" ? "Endereço" : "Busca"}</th>
            <th scope="col">Tipo</th>
            {aba === "buscas" && <th scope="col">Cidade</th>}
            {!somenteLeitura && <th scope="col" className="text-right">Ações</th>}
          </tr></thead>
          <tbody>
            {visiveis.map(({ item, indice }) => (
              <tr
                key={indice}
                data-novo={conhecidos.has(chaveDoItem(item)) ? undefined : "sim"}
                className={conhecidos.has(chaveDoItem(item)) ? "" : "bg-green-500/10"}
              >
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
                        type="checkbox" role="switch"
                        aria-label={`Com cidade: ${item.texto}`}
                        checked={item.com_cidade === true}
                        disabled={somenteLeitura}
                        onChange={(e) => mudarItem(indice, { com_cidade: e.target.checked })}
                      />
                      <span>com cidade</span>
                    </label>
                  </td>
                )}
                {!somenteLeitura && <td className="text-right">
                  <MenuDeAcoes rotulo={"Opções de " + item.texto} itens={[
                    ...(aba === "sites" ? [{ title: "Editar endereço", icon: Pencil, action: () => definir({ indice, texto: item.texto }) }] : []),
                    { title: "Tirar da lista", icon: Trash2, perigo: true, action: () => trocarItens(itens.filter((_, i) => i !== indice)) },
                  ]} />
                </td>}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {visiveis.length === 0 && (
        <p className="text-xs text-gray-500">
          {itens.length === 0 ? "Nada nesta lista ainda." : "Nada bate com o que você procurou."}
        </p>
      )}
    </div>
  );
}
