import { Plus, UsersRound } from "lucide-react";
import { useState, type FormEvent } from "react";
import { ModalDoPainel } from "./ModalDoPainel";

const options = [
  ["admin", "Administrador"],
  ["interrupt", "Forçar interrupção"],
  ["own", "Apenas as próprias sessões"],
  ["share", "Compartilhar sessões"],
] as const;

const resources = [
  ["sessions", "Sessões"],
  ["proxies", "Proxies"],
  ["tags", "Tags"],
  ["presets", "Predefinições"],
] as const;

const actions = [
  ["add", "Adicionar"],
  ["manage", "Editar e excluir"],
] as const;

type Option = typeof options[number][0];
type Right = `${typeof actions[number][0]}:${typeof resources[number][0]}`;
type Access = {
  options: Partial<Record<Option, boolean>>;
  rights: Partial<Record<Right, boolean>>;
  allSubdivisions: boolean;
  subdivisions: string[];
};

const initialAccess: Access = {
  options: { admin: true, interrupt: true, own: false, share: true },
  rights: Object.fromEntries(actions.flatMap(([action]) => resources.map(([resource]) => [`${action}:${resource}`, true]))),
  allSubdivisions: true,
  subdivisions: [],
};
export type Membro = { email: string; role: string; addedAt: string; raiz?: boolean; subgrupos?: string[]; access?: Access };

function Toggle({ label, checked, onChange }: { label: string; checked: boolean; onChange: (checked: boolean) => void }) {
  return <input type="checkbox" role="switch" aria-label={label} checked={checked} onChange={(event) => onChange(event.target.checked)}
    className="relative h-5 w-9 shrink-0 cursor-pointer appearance-none rounded-full bg-slate-600 transition-colors before:absolute before:left-0.5 before:top-0.5 before:size-4 before:rounded-full before:bg-white before:transition-transform checked:bg-teal-600 checked:before:translate-x-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-300" />;
}
const date = new Intl.DateTimeFormat("pt-BR", { dateStyle: "medium", timeStyle: "short" });

export function MembrosDoGrupo({ group, members, subdivisions, onAdd, onClose }: {
  group: string;
  members: Membro[];
  subdivisions: string[];
  onAdd: (member: Membro) => void;
  onClose: () => void;
}) {
  const [adding, setAdding] = useState(false);
  const [email, setEmail] = useState("");
  const [role, setRole] = useState("");
  const [access, setAccess] = useState(initialAccess);
  const [error, setError] = useState("");

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const address = email.trim();
    if (!address) return;
    if (members.some((member) => member.email.toLowerCase() === address.toLowerCase())) {
      setError("Este e-mail já está na lista.");
      return;
    }
    onAdd({ email: address, role: role.trim() || (access.options.admin ? "Administrador" : "Membro"), addedAt: new Date().toISOString(), access });
    setEmail("");
    setRole("");
    setAccess(initialAccess);
    setError("");
    setAdding(false);
  }

  return (
    <ModalDoPainel title={`Membros de ${group}`} onClose={onClose} wide>
      <div className="space-y-4 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <span className="flex items-center gap-2 text-sm text-slate-300">
            <UsersRound size={18} className="text-teal-300" />
            {members.length} {members.length === 1 ? "membro" : "membros"}
          </span>
          <button className="btn-secondary flex items-center gap-2" type="button" aria-expanded={adding} onClick={() => {
            if (!adding) {
              setEmail("");
              setRole("");
              setError("");
              setAccess(initialAccess);
            }
            setAdding(!adding);
          }}>
            <Plus size={16} /> Adicionar membro
          </button>
        </div>
        {adding && <form className="grid gap-4 rounded-lg border border-slate-700 p-4" onSubmit={submit}>
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="text-sm">E-mail<input className="input mt-1" type="email" required value={email} onChange={(event) => { setEmail(event.target.value); setError(""); }} /></label>
            <label className="text-sm">Papel na equipe<input className="input mt-1" value={role} onChange={(event) => setRole(event.target.value)} /></label>
          </div>
          <fieldset className="grid gap-3 border-t border-slate-700 pt-3 sm:grid-cols-2">
            <legend className="pr-2 text-sm font-semibold">Funções do membro</legend>
            {options.map(([key, label]) => (
              <label key={key} className="flex items-center gap-2 text-sm text-slate-200">
                <Toggle label={label} checked={Boolean(access.options[key])} onChange={(checked) => setAccess((previous) => ({ ...previous, options: { ...previous.options, [key]: checked } }))} />
                {label}
              </label>
            ))}
          </fieldset>
          <div className="overflow-x-auto border-t border-slate-700 pt-3">
            <table className="w-full min-w-[420px] text-sm">
              <caption className="mb-2 text-left font-semibold">Direitos de acesso</caption>
              <thead><tr><th className="sr-only" scope="col">Ação</th>{resources.map(([key, label]) => <th key={key} scope="col" className="px-2 text-center font-medium text-slate-300">{label}</th>)}</tr></thead>
              <tbody>{actions.map(([action, label]) => (
                <tr key={action}>
                  <th scope="row" className="py-2 text-left font-medium text-slate-300">{label}</th>
                  {resources.map(([resource, resourceLabel]) => {
                    const key: Right = `${action}:${resource}`;
                    return <td key={resource} className="px-2 text-center">
                      <Toggle label={`${label} · ${resourceLabel}`} checked={Boolean(access.rights[key])} onChange={(checked) => setAccess((previous) => ({ ...previous, rights: { ...previous.rights, [key]: checked } }))} />
                    </td>;
                  })}
                </tr>
              ))}</tbody>
            </table>
          </div>
          <fieldset className="grid gap-3 border-t border-slate-700 pt-3">
            <legend className="pr-2 text-sm font-semibold">Acesso às subdivisões</legend>
            <label className="flex items-center gap-2 text-sm">
              <Toggle label="Todas as subdivisões" checked={access.allSubdivisions} onChange={(checked) => setAccess((previous) => ({ ...previous, allSubdivisions: checked }))} />
              Todas as subdivisões
            </label>
            {!access.allSubdivisions && <div className="flex flex-wrap gap-2">
              {subdivisions.map((name) => (
                <label key={name} className="flex items-center gap-1.5 rounded-md border border-slate-600 px-2 py-1 text-sm">
                  <input type="checkbox" checked={access.subdivisions.includes(name)}
                    onChange={(event) => {
                      const checked = event.target.checked;
                      setAccess((previous) => ({
                        ...previous,
                        subdivisions: checked ? [...previous.subdivisions, name] : previous.subdivisions.filter((value) => value !== name),
                      }));
                    }} />
                  {name}
                </label>
              ))}
              {!subdivisions.length && <span className="text-xs text-slate-400">Este grupo ainda não tem subdivisões.</span>}
            </div>}
          </fieldset>
          {error && <p role="alert" className="text-sm text-red-300">{error}</p>}
          <button type="submit" className="btn-primary justify-self-start">Convidar membro</button>
        </form>}
        <ul className="grid gap-2">
          {members.map((member) => (
            <li key={member.email} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-700 bg-slate-800/70 px-4 py-3">
              <div className="flex min-w-0 flex-wrap items-center gap-2">
                <span className="break-all font-medium">{member.email}</span>
                <span className="rounded-full bg-teal-950 px-2 py-1 text-xs text-teal-200">{member.role}</span>
              </div>
              <time className="text-xs text-slate-400" dateTime={member.addedAt}>Adicionado em {date.format(new Date(member.addedAt))}</time>
              {member.access && <details className="w-full text-xs text-slate-300">
                <summary className="cursor-pointer">Ver permissões cadastradas</summary>
                <div className="mt-2 grid gap-1">
                  <p>Funções: {options.filter(([key]) => member.access?.options[key]).map(([, label]) => label).join(", ") || "Nenhuma selecionada"}</p>
                  <p>Direitos: {actions.flatMap(([action, label]) => resources.filter(([resource]) => member.access?.rights[`${action}:${resource}`]).map(([, resource]) => `${label} · ${resource}`)).join(", ") || "Nenhum selecionado"}</p>
                  <p>Subdivisões: {member.access.allSubdivisions ? "Todas" : member.access.subdivisions.join(", ") || "Nenhuma selecionada"}</p>
                </div>
              </details>}
            </li>
          ))}
        </ul>
        {!members.length && <p className="text-sm text-slate-400">Nenhum membro cadastrado neste grupo.</p>}
      </div>
    </ModalDoPainel>
  );
}
