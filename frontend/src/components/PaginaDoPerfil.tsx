import { useState } from "react";
import type { Destino, EditorDePerfil } from "../lib/perfilEmEdicao";
import type { LocalGroups } from "../lib/localGroups";
import { FormularioCompleto } from "./FormularioCompleto";

type Props = EditorDePerfil & {
  local: LocalGroups;
  cronograma?: () => void;
  destino: Destino;
  onDestino: (destino: Destino) => void;
};

export function PaginaDoPerfil({ local, destino, onDestino, onCriar, onSalvar, ...editor }: Props) {
  const [grupo, setGrupo] = useState(destino.grupo);
  const [subdivisao, setSubdivisao] = useState(destino.subdivisao);
  const opcoes = local.subdivisions[grupo] ?? [];

  return <FormularioCompleto {...editor}
    grupo={subdivisao ? grupo + " / " + subdivisao : grupo}
    availableTags={local.tags[grupo] ?? []}
    groupFields={<>
      <label className="label">Grupo
        <select className="input mt-1" value={grupo} onChange={(event) => {
          setGrupo(event.target.value);
          setSubdivisao(null);
        }}>
          {local.groups.map(nome => <option key={nome}>{nome}</option>)}
        </select>
      </label>
      {opcoes.length > 0 && <label className="label col-span-full">Subdivisão
        <select className="input mt-1" disabled={!opcoes.length} value={subdivisao ?? ""}
          onChange={(event) => setSubdivisao(event.target.value || null)}>
          <option value="">Sem subdivisão</option>
          {opcoes.map(nome => <option key={nome}>{nome}</option>)}
        </select>
      </label>}
    </>}
    onSave={async (dados, concluir, abrirLoja) => {
      if (!editor.profile) {
        onDestino({ grupo, subdivisao });
        return onCriar(dados, concluir, abrirLoja);
      }
      if (!await onSalvar(dados)) return false;
      if (grupo !== destino.grupo || subdivisao !== destino.subdivisao) onDestino({ grupo, subdivisao });
      return true;
    }}
  />;
}
