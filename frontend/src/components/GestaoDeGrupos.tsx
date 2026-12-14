import { useState, type FormEvent } from "react";
import { emailKey, readGroups, saveGroups } from "../lib/localGroups";

import type { PessoaDoCrm } from "../lib/crmApi";
import type { LocalUser } from "../lib/localGroups";

export function GestaoDeGrupos({ pessoas }: { pessoas: PessoaDoCrm[] }) {
  function usuarios(locais: LocalUser[]) {
    const porEmail = new Map(locais.map(user => [emailKey(user.email), user]));
    for (const pessoa of pessoas) {
      if (!pessoa.ativo || !pessoa.email || porEmail.has(emailKey(pessoa.email))) continue;
      porEmail.set(emailKey(pessoa.email), { name: pessoa.nome, email: pessoa.email, id: pessoa.id });
    }
    return [...porEmail.values()];
  }
  const [data, setData] = useState(readGroups);
  const [group, setGroup] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [selected, setSelected] = useState<string[]>([]);
  const [error, setError] = useState("");
  const [status, setStatus] = useState("");

  function edit(target: string) {
    const latest = readGroups();
    setData(latest);
    setGroup(target);
    setName("");
    setSelected((Object.hasOwn(latest.members, target) ? (latest.members[target] ?? []) : []).map((member) => emailKey(member.email)));
    setError("");
    setStatus("");
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const target = group || name.trim();
    if (!target) return;
    if (Object.hasOwn(Object.prototype, target)) return setError("Escolha outro nome.");
    const primeira = String(new FormData(event.currentTarget).get("primeira") ?? "").trim();
    if (!group && !primeira) return setError("Informe a primeira subdivisão.");
    const latest = readGroups();
    if (!group && latest.groups.some((item) => item.toLowerCase() === target.toLowerCase())) {
      setError("Já existe um grupo com esse nome.");
      return;
    }
    const existing = Object.hasOwn(latest.members, target) ? (latest.members[target] ?? []) : [];
    const members = usuarios(latest.users).filter((user) => selected.includes(emailKey(user.email))).map((user) =>
      existing.find((member) => emailKey(member.email) === emailKey(user.email)) ??
      { email: user.email, role: "Membro", addedAt: new Date().toISOString() },
    );
    const next = {
      ...latest,
      subdivisions: group ? latest.subdivisions : { ...latest.subdivisions, [target]: [primeira] },
      groups: group ? latest.groups : [...latest.groups, target],
      members: { ...latest.members, [target]: members },
    };
    try {
      await saveGroups(next);
      setData(readGroups());
      setGroup(null);
      setStatus(group ? "Membros atualizados." : "Grupo criado.");
    } catch {
      setError("Não consegui salvar o grupo no servidor.");
    }
  }

  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-semibold">Grupos</h3>
        <button type="button" className="btn-secondary" onClick={() => edit("")}>Novo grupo</button>
      </div>
      {status && <p role="status" className="text-sm text-gray-400">{status}</p>}
      {group !== null && (
        <form className="space-y-3 rounded border border-border p-3" onSubmit={submit}>
          {group ? <h4 className="text-sm font-medium">Membros de {group}</h4> : (
            <><label className="label">Nome do grupo
              <input className="input mt-1" value={name} required maxLength={60} onChange={(event) => setName(event.target.value)} />
            </label><label className="label">Nome da primeira subdivisão
              <input name="primeira" className="input mt-1" required maxLength={60} />
            </label></>
          )}
          <fieldset className="space-y-2">
            <legend className="label">Usuários do grupo</legend>
            {usuarios(data.users).length === 0 && <p className="text-sm text-gray-400">Cadastre um usuário abaixo ou uma pessoa com e-mail.</p>}
            {usuarios(data.users).map((user) => {
              const key = emailKey(user.email);
              return (
                <label key={user.id} className="flex items-center gap-2 break-all text-sm">
                  <input type="checkbox" checked={selected.includes(key)} onChange={(event) => {
                    const checked = event.target.checked;
                    setSelected((previous) => checked ? [...previous, key] : previous.filter((item) => item !== key));
                  }} />
                  {user.name ? `${user.name} (${user.email})` : user.email}
                </label>
              );
            })}
          </fieldset>
          {error && <p role="alert" className="text-sm text-red-400">{error}</p>}
          <div className="flex gap-2">
            <button type="submit" className="btn-primary">{group ? "Salvar membros" : "Criar grupo"}</button>
            <button type="button" className="btn-secondary" onClick={() => setGroup(null)}>Cancelar</button>
          </div>
        </form>
      )}
      <ul className="divide-y divide-border text-sm">
        {data.groups.map((item) => (
          <li key={item} className="flex flex-wrap items-center justify-between gap-2 py-3">
            <span>{item}</span>
            <button type="button" className="btn-secondary" aria-label={`Editar membros de ${item}`}
              onClick={() => edit(item)}>Editar membros</button>
          </li>
        ))}
      </ul>
    </section>
  );
}
