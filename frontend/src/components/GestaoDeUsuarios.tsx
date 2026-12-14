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
    <section className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-[15px] font-semibold text-[#191d26]">Usuário</h3>
        {permitirCadastro && <button type="button" className="flex h-10 items-center gap-1.5 rounded-[10px] border border-[#e4e7ed] bg-white px-4 text-sm font-medium text-[#303643] hover:bg-[#f6f7fa]" onClick={() => edit(blankUser)}>Cadastrar usuário</button>}
      </div>
      <DadosDaConta />
      <ConvitesRecebidos />
      {!essencial && <>
      <ConvitesDeUsuarios />
      {draft && (
        <form className="space-y-3 rounded-[12px] border border-[#eaecf0] bg-white p-4" onSubmit={submit}>
          <label className="block text-[13px] font-medium text-[#303643]">Nome
            <input className="mt-1 h-10 w-full rounded-[10px] border border-[#e4e7ed] bg-white px-3 text-sm text-[#191d26] outline-none focus:border-[#0672ea]" value={draft.name} required maxLength={120}
              onChange={(event) => setDraft({ ...draft, name: event.target.value })} />
          </label>
          <label className="block text-[13px] font-medium text-[#303643]">E-mail
            <input className="mt-1 h-10 w-full rounded-[10px] border border-[#e4e7ed] bg-white px-3 text-sm text-[#191d26] outline-none focus:border-[#0672ea]" type="email" value={draft.email} required maxLength={254}
              onChange={(event) => setDraft({ ...draft, email: event.target.value })} />
          </label>
          {error && <p role="alert" className="text-[13px] text-[#bf3854]">{error}</p>}
          <div className="flex gap-2">
            <button type="submit" className="flex h-10 items-center rounded-[10px] bg-[#0672ea] px-4 text-sm font-semibold text-white hover:bg-[#0561c9]">Salvar usuário</button>
            <button type="button" className="flex h-10 items-center gap-1.5 rounded-[10px] border border-[#e4e7ed] bg-white px-4 text-sm font-medium text-[#303643] hover:bg-[#f6f7fa]" onClick={() => edit(null)}>Cancelar</button>
          </div>
        </form>
      )}
      {users.length === 0 && <p className="text-[13px] text-[#717885]">Nenhum usuário cadastrado.</p>}
      <ul className="divide-y divide-[#eaecf0] rounded-[12px] border border-[#eaecf0] bg-white text-sm">
        {users.map((user) => (
          <li key={user.id} className="flex flex-wrap items-center justify-between gap-2 px-4 py-3">
            <div className="min-w-0 break-words">
              {user.name && <p className="font-semibold text-[#191d26]">{user.name}</p>}
              <p className="text-[13px] text-[#717885]">{user.email}</p>
            </div>
            <button type="button" className="flex h-10 items-center gap-1.5 rounded-[10px] border border-[#e4e7ed] bg-white px-4 text-sm font-medium text-[#303643] hover:bg-[#f6f7fa]" onClick={() => edit(user)} aria-label={`Editar ${user.name || user.email}`}>Editar</button>
          </li>
        ))}
      </ul>
      </>}
    </section>
  );
}
