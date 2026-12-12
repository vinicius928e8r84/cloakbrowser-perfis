import type { ReactNode } from "react";
import type { Profile, ProfileCreateData } from "../lib/api";
import type { LocalGroups } from "../lib/localGroups";
import { DuplicateProfileDialog } from "./DuplicateProfileDialog";
import { DescricaoDoPerfil } from "./DescricaoDoPerfil";
import { FormularioDeTarefa } from "./FormularioDeTarefa";
import { ModalDoPainel } from "./ModalDoPainel";
import { ProfileTagDialog } from "./ProfileTagDialog";

type Rotulo = Profile["tags"][number];

interface Props {
  duplicateProfile?: Profile;
  onDuplicate: (id: string, incluirEstado: boolean) => Promise<Profile | undefined>;
  onCopy?: (id: string) => void;
  onFecharDuplicate: () => void;
  descriptionProfile?: Profile;
  onUpdate: (id: string, dados: Partial<ProfileCreateData>) => Promise<Profile | undefined>;
  onFecharDescricao: () => void;
  tagEditor: { profileId?: string } | null;
  tagProfile?: Profile;
  tags: Rotulo[];
  name: string;
  color: string;
  busy: boolean;
  message: string;
  setName: (valor: string) => void;
  setColor: (valor: string) => void;
  setBusy: (valor: boolean) => void;
  setMessage: (valor: string) => void;
  createTag: (evento: React.FormEvent<HTMLFormElement>) => Promise<void>;
  toggleTag: (tag: Rotulo) => Promise<boolean>;
  onFecharTag: () => void;
  local: LocalGroups;
  groupEditor: "group" | "subdivision" | null;
  group: string;
  onFecharGrupo: () => void;
  createGroup: (evento: React.FormEvent<HTMLFormElement>) => void;
  tarefaDe: Profile | null;
  onFecharTarefa: () => void;
  onTarefaCriada: (titulo: string, perfil: string) => void;
  moving: string | null;
  onMover: (id: string, grupo: string, secao?: string | null) => void;
  onFecharMover: () => void;
}

export function DialogosDaHome(props: Props): ReactNode {
  const {
    duplicateProfile, descriptionProfile, tagEditor, tagProfile, tags, name, color, busy, message,
    setName, setColor, setBusy, setMessage, createTag, toggleTag, local, group,
    groupEditor, tarefaDe, moving, onDuplicate, onUpdate, onFecharDuplicate, onFecharDescricao,
    onFecharTag, onFecharGrupo, createGroup, onFecharTarefa,
    onTarefaCriada, onMover, onFecharMover,
  } = props;

  return (
    <>
      {duplicateProfile && <DuplicateProfileDialog key={duplicateProfile.id} duplicateProfile={duplicateProfile}
        onDuplicate={onDuplicate} onClose={onFecharDuplicate}
        onCopied={(copy) => onMover(copy.id, local.membership[duplicateProfile.id] ?? local.groups[0] ?? "Geral", local.subdivisionMembership[duplicateProfile.id])} />}
      {descriptionProfile && <DescricaoDoPerfil
        key={descriptionProfile.id}
        profile={descriptionProfile}
        onClose={onFecharDescricao}
        onSave={async (notes) => Boolean(await onUpdate(descriptionProfile.id, { notes }))}
      />}
      {tagEditor && <ProfileTagDialog tagProfile={tagProfile} tags={tags} name={name} color={color} busy={busy}
        message={message} setName={setName} setColor={setColor} setBusy={setBusy} setMessage={setMessage}
        createTag={createTag} toggleTag={toggleTag} onClose={onFecharTag} />}
      {groupEditor && <ModalDoPainel title={groupEditor === "subdivision" ? "Nova subdivisão" : "Novo grupo"} onClose={onFecharGrupo}>
        <form className="space-y-3 p-5" onSubmit={createGroup}>
          {groupEditor === "subdivision" && <label className="label">Grupo
            <select name="parent" defaultValue={group} className="input mt-1">
              {local.groups.map(item => <option key={item}>{item}</option>)}
            </select>
          </label>}
          <label className="block text-sm">
            {groupEditor === "subdivision" ? "Nome da subdivisão" : "Nome do grupo"}
            <input className="input mt-1" value={name} maxLength={60} required onChange={(event) => setName(event.target.value)} />
          </label>
          {message && <p role="alert" className="text-sm text-amber-200">{message}</p>}
          <button className="btn-primary" type="submit">{groupEditor === "subdivision" ? "Criar subdivisão" : "Criar grupo"}</button>
        </form>
      </ModalDoPainel>}
      {tarefaDe && <FormularioDeTarefa perfil={{ id: tarefaDe.id, nome: tarefaDe.name }}
        onFechar={onFecharTarefa}
        onCriada={(tarefa) => onTarefaCriada(tarefa.titulo, tarefaDe.name)} />}
      {moving && <ModalDoPainel title="Mover para grupo" onClose={onFecharMover}>
        <div className="grid gap-3 p-5">
          {local.groups.map((value) => (
            <div key={value} className="grid gap-1.5">
              <button type="button" className="btn-secondary text-left" onClick={() => onMover(moving, value)}>{value}</button>
              {(local.subdivisions[value] ?? []).map((section) => (
                <button type="button" key={section} className="btn-secondary ml-4 text-left"
                  aria-label={`${value} / ${section}`} onClick={() => onMover(moving, value, section)}>{section}</button>
              ))}
            </div>
          ))}
        </div>
      </ModalDoPainel>}
    </>
  );
}
