import type { PermissaoDePerfis } from "../lib/localGroups";
import { tema } from "../lib/temaClocap";
import { useId, useState, type FormEvent } from "react";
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
export type Membro = { email: string; role: string; addedAt: string; raiz?: boolean; subgrupos?: string[]; permissaoPerfis?: PermissaoDePerfis; permissoesDasPastas?: Record<string, PermissaoDePerfis>; access?: Access };

function Toggle({ label, checked, onChange }: { label: string; checked: boolean; onChange: (checked: boolean) => void }) {
  return <input type="checkbox" role="switch" aria-label={label} checked={checked} onChange={(event) => onChange(event.target.checked)} />;
}
const date = new Intl.DateTimeFormat("pt-BR", { dateStyle: "medium", timeStyle: "short" });

export function MembrosDoGrupo({ group, members, subdivisions, onAdd, onClose }: {
  group: string;
  members: Membro[];
  subdivisions: string[];
  onAdd: (member: Membro) => void;
  onClose: () => void;
}) {
  const convite = useId();
  const [adding, setAdding] = useState(false);
  const [email, setEmail] = useState("");
  const [role, setRole] = useState("");
  const [access, setAccess] = useState(initialAccess);
  const [error, setError] = useState("");

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const address = email.trim();
    if (!adding || !address) return;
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
    <ModalDoPainel title={`Membros de ${group}`} onClose={onClose} tamanho="amplo">
      <form onSubmit={submit}>
        <div className="corpo-modal space-y-4">
          <p className="ui-contexto-ajuste">
            {members.length} {members.length === 1 ? "membro" : "membros"}
          </p>
          {adding && <div id={convite} data-expansao="" className="grid min-w-0 grid-cols-1 gap-4">
            <div className="dupla-campos">
              <label className={tema.rotulo}>E-mail<input className={tema.campo} type="email" autoFocus required value={email} onChange={(event) => { setEmail(event.target.value); setError(""); }} /></label>
              <label className={tema.rotulo}>Papel na equipe<input className={tema.campo} value={role} onChange={(event) => setRole(event.target.value)} /></label>
            </div>
            <fieldset className="min-w-0">
              <legend className="ui-subtitulo-ajuste mb-2">Funções do membro</legend>
              <div className="ui-lista">
                {options.map(([key, label]) => (
                  <label key={key} className="ui-opcao-ajuste">
                    <span>{label}</span>
                    <Toggle label={label} checked={Boolean(access.options[key])} onChange={(checked) => setAccess((previous) => ({ ...previous, options: { ...previous.options, [key]: checked } }))} />
                  </label>
                ))}
              </div>
            </fieldset>
            <div role="region" aria-label="Permissões por recurso" tabIndex={0} className="ui-direitos-membro">
              <table className="tabela-permissoes w-full min-w-[420px]">
                <caption className="mb-2 text-left font-semibold">Direitos de acesso</caption>
                <thead><tr><th scope="col" className="text-left">Ação</th>{resources.map(([key, label]) => <th key={key} scope="col" className="px-2 text-center font-medium">{label}</th>)}</tr></thead>
                <tbody>{actions.map(([action, label]) => (
                  <tr key={action}>
                    <th scope="row" className="py-2 text-left font-medium">{label}</th>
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
            <fieldset className="min-w-0 space-y-3">
              <legend className="ui-subtitulo-ajuste">Acesso às pastas</legend>
              <label className="ui-opcao-ajuste">
                <span>Todas as pastas</span>
                <Toggle label="Todas as pastas" checked={access.allSubdivisions} onChange={(checked) => setAccess((previous) => ({ ...previous, allSubdivisions: checked }))} />
              </label>
              {!access.allSubdivisions && <div className="ui-lista">
                {subdivisions.map((name) => (
                  <label key={name} className="ui-opcao-ajuste">
                    <span>{name}</span>
                    <input type="checkbox" checked={access.subdivisions.includes(name)}
                      onChange={(event) => {
                        const checked = event.target.checked;
                        setAccess((previous) => ({
                          ...previous,
                          subdivisions: checked ? [...previous.subdivisions, name] : previous.subdivisions.filter((value) => value !== name),
                        }));
                      }} />
                  </label>
                ))}
                {!subdivisions.length && <span className="ui-contexto-ajuste">Este grupo ainda não tem pastas.</span>}
              </div>}
            </fieldset>
            {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
          </div>}
          <ul className="ui-lista empty:hidden">
            {members.map((member) => (
              <li key={member.email} className="ui-conteudo-ajuste space-y-1">
                <div className="flex min-w-0 flex-wrap items-center gap-2">
                  <span className="break-all font-medium">{member.email}</span>
                  <span className="etiqueta-painel">{member.role}</span>
                </div>
                <time className="ui-contexto-ajuste" dateTime={member.addedAt}>Adicionado em {date.format(new Date(member.addedAt))}</time>
                {member.access && <details className="ui-expansivel ui-discreta">
                  <summary><span>Permissões</span></summary>
                  <div className="mt-2 grid gap-1">
                    <p>Funções: {options.filter(([key]) => member.access?.options[key]).map(([, label]) => label).join(", ") || "Nenhuma selecionada"}</p>
                    <p>Direitos: {actions.flatMap(([action, label]) => resources.filter(([resource]) => member.access?.rights[`${action}:${resource}`]).map(([, resource]) => `${label} · ${resource}`)).join(", ") || "Nenhum selecionado"}</p>
                    <p>Pastas: {member.access.allSubdivisions ? "Todas" : member.access.subdivisions.join(", ") || "Nenhuma selecionada"}</p>
                  </div>
                </details>}
              </li>
            ))}
          </ul>
          {!members.length && <p className="ui-contexto-ajuste">Nenhum membro cadastrado neste grupo.</p>}
        </div>
        <footer className="rodape-modal" data-rodape-expansao="">
          <button className={adding ? tema.botaoSecundario : tema.botaoPrimario} type="button"
            aria-expanded={adding} aria-controls={adding ? convite : undefined} onClick={() => {
              if (!adding) {
                setEmail("");
                setRole("");
                setError("");
                setAccess(initialAccess);
              }
              setAdding(!adding);
            }}>
            {adding ? "Cancelar" : "Adicionar membro"}
          </button>
          {adding && <button type="submit" className={tema.botaoPrimario}>Convidar membro</button>}
        </footer>
      </form>
    </ModalDoPainel>
  );
}
