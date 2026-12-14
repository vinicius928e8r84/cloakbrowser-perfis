import type { FormEvent } from "react";
import { request } from "./api";
import { atualizarGrupos, general, type LocalGroups } from "./localGroups";

export function aoCriarGrupo({ name, groupEditor, local, setMessage, changeLocal, selectGroup, setGroupEditor }: {
  name: string;
  groupEditor: "group" | "subdivision" | null;
  local: LocalGroups;
  setMessage: (texto: string) => void;
  changeLocal: (change: (previous: LocalGroups) => LocalGroups) => Promise<boolean>;
  selectGroup: (grupo: string, subdivisao?: string) => void;
  setGroupEditor: (valor: null) => void;
}) {
  return async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const target = name.trim();
    if (!target) return;
    if (Object.hasOwn(Object.prototype, target)) {
      setMessage("Escolha outro nome.");
      return;
    }
    if (groupEditor === "subdivision") {
      const parent = String(new FormData(event.currentTarget).get("parent") || general);
      const existing = local.subdivisions[parent] ?? [];
      if (existing.some((value) => value.toLowerCase() === target.toLowerCase())) {
        setMessage("Já existe uma subdivisão com esse nome neste grupo.");
        return;
      }
      if (!await changeLocal((previous) => ({
        ...previous,
        subdivisions: { ...previous.subdivisions, [parent]: [...(previous.subdivisions[parent] ?? []), target] },
      }))) return;
      selectGroup(parent, target);
      setGroupEditor(null);
      return;
    }
    if (local.groups.some((value) => value.toLowerCase() === target.toLowerCase())) {
      setMessage("Já existe um grupo com esse nome.");
      return;
    }
    const primeira = String(new FormData(event.currentTarget).get("primeira") ?? "").trim();
    if (!primeira || Object.hasOwn(Object.prototype, primeira)) {
      setMessage("Informe um nome válido para a primeira subdivisão.");
      return;
    }
    try {
      await request("/api/grupos", { method: "POST", body: JSON.stringify({nome: target, primeira}) });
      await atualizarGrupos();
    } catch (e) { setMessage(e instanceof Error ? e.message : "Não foi possível criar o grupo."); return; }
    selectGroup(target, primeira);
    setGroupEditor(null);
  };
}
