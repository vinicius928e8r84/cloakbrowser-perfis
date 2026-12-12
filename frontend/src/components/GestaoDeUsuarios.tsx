import { useState, type FormEvent } from "react";
import { emailKey, readGroups, saveGroups, type LocalUser } from "../lib/localGroups";

const blankUser: LocalUser = { id: "", name: "", email: "" };

export function GestaoDeUsuarios() {
  const [users, setUsers] = useState(() => readGroups().users);
  const [draft, setDraft] = useState<LocalUser | null>(null);
  const [error, setError] = useState("");

  function edit(user: LocalUser | null) {
    setDraft(user);
    setError("");
  }

  function submit(event: FormEvent<HTMLFormElement>) {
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
      saveGroups({ ...data, users, members });
      setUsers(users);
      edit(null);
    } catch {
      setError("Não consegui salvar o usuário neste navegador.");
    }
  }

  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-semibold">Usuário</h3>
        <button type="button" className="btn-secondary" onClick={() => edit(blankUser)}>Cadastrar usuário</button>
      </div>
      {draft && (
        <form className="space-y-3 rounded border border-border p-3" onSubmit={submit}>
          <label className="label">Nome
            <input className="input mt-1" value={draft.name} required maxLength={120}
              onChange={(event) => setDraft({ ...draft, name: event.target.value })} />
          </label>
          <label className="label">E-mail
            <input className="input mt-1" type="email" value={draft.email} required maxLength={254}
              onChange={(event) => setDraft({ ...draft, email: event.target.value })} />
          </label>
          {error && <p role="alert" className="text-sm text-red-400">{error}</p>}
          <div className="flex gap-2">
            <button type="submit" className="btn-primary">Salvar usuário</button>
            <button type="button" className="btn-secondary" onClick={() => edit(null)}>Cancelar</button>
          </div>
        </form>
      )}
      {users.length === 0 && <p className="text-sm text-gray-400">Nenhum usuário cadastrado.</p>}
      <ul className="divide-y divide-border text-sm">
        {users.map((user) => (
          <li key={user.id} className="flex flex-wrap items-center justify-between gap-2 py-3">
            <div className="min-w-0 break-words">
              {user.name && <p className="font-medium">{user.name}</p>}
              <p className="text-gray-400">{user.email}</p>
            </div>
            <button type="button" className="btn-secondary" onClick={() => edit(user)} aria-label={`Editar ${user.name || user.email}`}>Editar</button>
          </li>
        ))}
      </ul>
    </section>
  );
}
