import { useState, type ReactNode } from "react";
import type { Profile, ProfileCreateData } from "../lib/api";
import { atualizarGrupos, type LocalGroups } from "../lib/localGroups";
import { DuplicateProfileDialog } from "./DuplicateProfileDialog";
import { DescricaoDoPerfil } from "./DescricaoDoPerfil";
import { FormularioDeTarefa } from "./FormularioDeTarefa";
import { tema } from "../lib/temaClocap";
import { ModalDoPainel } from "./ModalDoPainel";

interface Props {
  duplicateProfile?: Profile;
  onDuplicate: (id: string, incluirEstado: boolean) => Promise<Profile | undefined>;
  onCopy?: (id: string) => void;
  onFecharDuplicate: () => void;
  descriptionProfile?: Profile;
  onUpdate: (id: string, dados: Partial<ProfileCreateData>) => Promise<Profile | undefined>;
  onFecharDescricao: () => void;
  name: string;
  message: string;
  setName: (valor: string) => void;
  local: LocalGroups;
  groupEditor: "group" | "subdivision" | null;
  group: string;
  onFecharGrupo: () => void;
  createGroup: (evento: React.FormEvent<HTMLFormElement>) => void;
  tarefaDe: Profile | null;
  onFecharTarefa: () => void;
  onTarefaCriada: (titulo: string, perfil: string) => void;
  moving: string | null;
  destinosDaMudanca?: string[];
  onMover: (id: string, grupo: string, secao?: string | null) => void;
  onFecharMover: () => void;
}

export function DialogosDaHome(props: Props): ReactNode {
  const {
    duplicateProfile, descriptionProfile, name, message, setName, local, group,
    groupEditor, tarefaDe, moving, onDuplicate, onUpdate, onFecharDuplicate, onFecharDescricao,
    onFecharGrupo, createGroup, onFecharTarefa,
    onTarefaCriada, onMover, onFecharMover,
  } = props;

  return (
    <>
      {duplicateProfile && <DuplicateProfileDialog key={duplicateProfile.id} duplicateProfile={duplicateProfile}
        onDuplicate={onDuplicate} onRename={onUpdate} onClose={onFecharDuplicate}
        onCopied={() => void atualizarGrupos().catch(() => {})} />}
      {descriptionProfile && <DescricaoDoPerfil
        key={descriptionProfile.id}
        profile={descriptionProfile}
        onClose={onFecharDescricao}
        onSave={async (notes) => Boolean(await onUpdate(descriptionProfile.id, { notes }))}
      />}
      {groupEditor && <ModalDoPainel title={groupEditor === "subdivision" ? "Nova subdivisão" : "Novo grupo"} onClose={onFecharGrupo}>
        <form onSubmit={createGroup}>
          <div className="corpo-modal campos-modal">
            {groupEditor === "subdivision" && <label className="label">Grupo
              <select name="parent" defaultValue={group} className="input mt-1">
                {local.groups.map(item => <option key={item}>{item}</option>)}
              </select>
            </label>}
            <label className="block text-sm">
              {groupEditor === "subdivision" ? "Nome da subdivisão" : "Nome do grupo"}
              <input className="input mt-1" value={name} maxLength={60} required onChange={(event) => setName(event.target.value)} />
            </label>
            {groupEditor === "group" && <label className="block text-sm">Nome da primeira subdivisão
              <input name="primeira" className="input mt-1" required maxLength={60} />
            </label>}
            {message && <p role="alert" className="text-sm text-amber-800">{message}</p>}
          </div>
          <footer className="rodape-modal">
            <button type="button" className={tema.botaoSecundario} onClick={onFecharGrupo}>Cancelar</button>
            <button className={tema.botaoPrimario} type="submit">{groupEditor === "subdivision" ? "Criar subdivisão" : "Criar grupo"}</button>
          </footer>
        </form>
      </ModalDoPainel>}
      {tarefaDe && <FormularioDeTarefa perfil={{ id: tarefaDe.id, nome: tarefaDe.name }}
        onFechar={onFecharTarefa}
        onCriada={(tarefa) => onTarefaCriada(tarefa.titulo, tarefaDe.name)} />}
      {moving && <MoverPerfil key={moving} id={moving} mensagem={message} local={local} destinos={props.destinosDaMudanca} onMover={onMover} fechar={onFecharMover} />}
    </>
  );
}

function MoverPerfil({ id, local, mensagem, onMover, fechar, destinos }: {
  id: string; mensagem: string; local: LocalGroups; onMover: Props["onMover"]; fechar: () => void; destinos?: string[];
}) {
  const [grupo, setGrupo] = useState(local.membership[id] ?? "");
  const [divisao, setDivisao] = useState(local.subdivisionMembership[id] ?? "");
  const opcoes = local.subdivisions[grupo] ?? [];
  return <ModalDoPainel title="Mover perfil" onClose={fechar}>
    <div className="corpo-modal campos-modal">
      <label><span className="label">Grupo de destino</span>
        <select className="input" value={grupo} onChange={e => { setGrupo(e.target.value); setDivisao(""); }}>
          {!destinos && <option value="">Sem grupo</option>}
          {(destinos ?? local.groups).map(item => <option key={item}>{item}</option>)}
        </select>
      </label>
      <label><span className="label">Subdivisão</span>
        <select className="input" value={divisao} onChange={e => setDivisao(e.target.value)}>
          <option value="" disabled>Selecione uma subdivisão</option>
          {opcoes.map(item => <option key={item}>{item}</option>)}
        </select>
      </label>
      {mensagem && <p role="alert" className="text-sm text-red-700">{mensagem}</p>}
    </div>
    <footer className="rodape-modal">
      <button type="button" className={tema.botaoSecundario} onClick={fechar}>Cancelar</button>
      <button type="button" className={tema.botaoPrimario} disabled={!!grupo && (!local.groups.includes(grupo) || !opcoes.includes(divisao))}
        onClick={() => onMover(id, grupo, divisao || null)}>Mover</button>
    </footer>
  </ModalDoPainel>;
}
