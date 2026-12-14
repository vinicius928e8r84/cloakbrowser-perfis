import { readGroups, type LocalGroups } from "./localGroups";

export async function moverPerfil(id: string, target: string, section: string | null, changeLocal: (change: (data: LocalGroups) => LocalGroups) => Promise<boolean>, setMessage: (message: string) => void, setMoving: (id: null) => void) {
  const dados = readGroups();
  if (target && (!section || !dados.subdivisions[target]?.includes(section))) { setMessage("Selecione uma subdivisão."); return false; }
  if ((dados.membership[id] ?? "") === target && (dados.subdivisionMembership[id] ?? null) === section) {
    setMoving(null);
    return true;
  }
  const ok = await changeLocal((previous) => ({
    ...previous,
    membership: { ...previous.membership, [id]: target },
    subdivisionMembership: { ...previous.subdivisionMembership, [id]: section },
  }));
  if (ok) setMoving(null);
  return ok;
}
