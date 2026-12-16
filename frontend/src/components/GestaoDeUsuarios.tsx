import { tema } from "../lib/temaClocap";
import { ConvitesDeUsuarios } from "./ConvitesDeUsuarios";
import { DadosDaConta } from "./DadosDaConta";
import { ConvitesRecebidos } from "./ConvitesRecebidos";
import { usePlano } from "../lib/planoDaConta";
import { useState, type FormEvent } from "react";
import { emailKey, readGroups, saveGroups, type LocalUser } from "../lib/localGroups";

const blankUser: LocalUser = { id: "", name: "", email: "" };

export function GestaoDeUsuarios({ permitirCadastro = false }: { permitirCadastro?: boolean }) {
  const essencial = usePlano().plano === "essencial";
  const [users, setUsers] = useState(() => readGroups().users);
  const [draft, setDraft] = useState<LocalUser | null>(null);
  const [error, setError] = useState("");

  function edit(user: LocalUser | null) {
    setDraft(user);
    setError("");
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!draft) return;
    const name = draft.name.trim();
    const email = draft.email.trim();
    if (!name || !email) return;
    const data = readGroups();
    if (data.users.some((user) => user.id !== draft.id && emailKey(user.email) === emailKey(email))) {
      setError("Já existe um usuário com esse e-mail.");
      return;
    }

    const existing = data.users.find((user) => user.id === draft.id);
    const user = { id: existing?.id ?? crypto.randomUUID(), name, email };
    const users = existing ? data.users.map((item) => item.id === user.id ? user : item) : [...data.users, user];
    const members = existing ? Object.fromEntries(Object.entries(data.members).map(([group, list]) => [
      group, list.map((member) => emailKey(member.email) === emailKey(existing.email) ? { ...member, email } : member),
    ])) : data.members;

    try {
      await saveGroups({ ...data, users, members });
      setUsers(users);
      edit(null);
    } catch {
      setError("Não consegui salvar o usuário no servidor.");
    }
  }

  return (
    <section className="ui-usuarios space-y-5">
      <DadosDaConta />
      <ConvitesRecebidos />
      {!essencial && <>
        <ConvitesDeUsuarios />
        {permitirCadastro && <button type="button" className={tema.botaoPrimario} onClick={() => edit(blankUser)}>Cadastrar usuário</button>}
        {draft && (
          <form className="ui-bloco-ajuste space-y-3" onSubmit={submit}>
            <label className={tema.rotulo}>Nome
              <input className={tema.campo + " mt-1"} value={draft.name} required maxLength={120}
                onChange={(event) => setDraft({ ...draft, name: event.target.value })} />
            </label>
            <label className={tema.rotulo}>E-mail
              <input className={tema.campo + " mt-1"} type="email" value={draft.email} required maxLength={254}
                onChange={(event) => setDraft({ ...draft, email: event.target.value })} />
            </label>
            {error && <p role="alert" className="text-[13px] text-[#bf3854]">{error}</p>}
            <div className="ui-acoes-ajuste">
              <button type="button" className={tema.botaoSecundario} onClick={() => edit(null)}>Cancelar</button>
              <button type="submit" className={tema.botaoPrimario}>Salvar usuário</button>
            </div>
          </form>
        )}
        {permitirCadastro && users.length === 0 && <p className="ui-contexto-ajuste">Nenhum usuário cadastrado.</p>}
        <ul className="ui-lista empty:hidden">
          {users.map((user) => (
            <li key={user.id} className="ui-linha flex-wrap justify-between">
              <div className="min-w-0 break-words">
                {user.name && <p className="font-semibold text-[#191d26]">{user.name}</p>}
                <p className="ui-contexto-ajuste">{user.email}</p>
              </div>
              <button type="button" className={tema.botaoSecundario} onClick={() => edit(user)} aria-label={`Editar ${user.name || user.email}`}>Editar</button>
            </li>
          ))}
        </ul>
      </>}
    </section>
  );
}
