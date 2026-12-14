import type { Profile } from "../lib/api";
import { useState } from "react";
import type { Destino, EditorDePerfil } from "../lib/perfilEmEdicao";
import type { LocalGroups } from "../lib/localGroups";
import { FormularioCompleto } from "./FormularioCompleto";

type Props = EditorDePerfil & {
  local: LocalGroups;
  perfis?: Profile[];
  cronograma?: () => void;
  destino: Destino;
  destinosPermitidos?: string[];
  onDestino: (destino: Destino) => void | Promise<boolean>;
};

export function PaginaDoPerfil({ local, perfis = [], destino, destinosPermitidos, onDestino, onCriar, onSalvar, ...editor }: Props) {
  const [grupo, setGrupo] = useState(destino.grupo);
  const [subdivisao, setSubdivisao] = useState(destino.subdivisao);
  const opcoes = local.subdivisions[grupo] ?? [];

  const compartilhado = editor.profile && local.sharedPersonalProfiles?.includes(editor.profile.id);
  const [aviso, setAviso] = useState("");
  return <FormularioCompleto {...editor}
    grupo={compartilhado ? "Compartilhado comigo" : subdivisao ? grupo + " / " + subdivisao : grupo}
    availableTags={[...(local.tags[grupo] ?? []), ...perfis.filter(p =>
      (local.membership[p.id] ?? "Geral") === grupo && !p.archived_at).flatMap(p => p.tags)]}
    groupFields={!editor.profile || destinosPermitidos?.length === 0 ? null : compartilhado ? <p>Compartilhado comigo</p> : <>
      <label className="label">Grupo
        <select className="input mt-1" value={grupo} onChange={(event) => {
          setGrupo(event.target.value);
          setSubdivisao(null);
        }}>
          {!destinosPermitidos && <option value="">Sem grupo</option>}
          {(destinosPermitidos ?? local.groups).map(nome => <option key={nome}>{nome}</option>)}
        </select>
      </label>
      {aviso && <p role="alert">{aviso}</p>}
      {grupo && <label className="label col-span-full">Subdivisão
        <select className="input mt-1" disabled={!opcoes.length} value={subdivisao ?? ""}
          onChange={(event) => setSubdivisao(event.target.value || null)}>
          <option value="">Selecione uma subdivisão</option>
          {opcoes.map(nome => <option key={nome}>{nome}</option>)}
        </select>
      </label>}
    </>}
    onSave={async (dados, concluir, abrirLoja) => {
      if (!editor.profile) return onCriar({ ...dados, grupo: destino.grupo, subdivisao: destino.subdivisao ?? undefined }, concluir, abrirLoja);
      if (compartilhado) return onSalvar(dados);
      if ((grupo !== destino.grupo || subdivisao !== destino.subdivisao) && grupo && (!subdivisao || !opcoes.includes(subdivisao))) { setAviso("Selecione uma subdivisão para salvar."); return false; }
      if (!await onSalvar(dados)) return false;
      if (grupo !== destino.grupo || subdivisao !== destino.subdivisao) return (await onDestino({ grupo, subdivisao })) !== false;
      return true;
    }}
  />;
}
