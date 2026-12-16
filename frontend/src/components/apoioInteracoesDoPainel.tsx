import { useState } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { vi } from "vitest";
import type { Profile } from "../lib/api";
import { HomePerfis } from "./HomePerfis";

export const grupo = {
  ownedPersonalProfiles: ["a", "b", "c", "d", ...Array.from({ length: 8 }, (_, i) => String(i))],
  groups: ["Geral", "Equipe"],
  subdivisions: { Equipe: ["Sul", "Norte"] },
  membership: { b: "Equipe", c: "Equipe" },
  subdivisionMembership: { b: "Sul", c: "Norte" },
  tagsPerfis: ["Loja", "Social", "Equipe Azul"].map(tag => ({ tag, color: null })),
  tagsPastas: { Equipe: { Sul: [{ tag: "Loja", color: null }], Norte: [{ tag: "Social", color: null }] } },
};
export function perfil(id: string, name: string, locale: string, tag: string): Profile {
  return { id, name, locale, tags: [{ tag, color: null }], status: "stopped", creator_ip: "local" } as Profile;
}
export const perfis = [
  perfil("a", "Alpha", "pt-BR", "Loja"),
  perfil("b", "Beta", "pt-PT", "Loja"),
  perfil("c", "Gama", "pt-BR", "Social"),
];

export function painel(profiles = perfis, onSettings = vi.fn()) {
  const update = vi.fn().mockResolvedValue(profiles[0]);
  function Painel() {
    const [ajustes, abrir] = useState(false);
    return <HomePerfis ajustes={ajustes ? { onClose: () => abrir(false), onSaved: vi.fn() } : undefined} profiles={profiles} lote={{ itens: {}, ativo: false, iniciar: vi.fn() }}
    notification={null} tools={null} onNew={vi.fn()} onSettings={() => { onSettings(); abrir(true); }} onEdit={vi.fn()} onView={vi.fn()}
    onToggleRun={vi.fn()} onWarmup={vi.fn()} onArchive={vi.fn()} onRestore={vi.fn()} onDuplicate={vi.fn()}
    onReset={vi.fn()} update={update} />;
  }
  render(<Painel />);
  return update;
}
export const botao = (name: string | RegExp) => screen.getByRole("button", { name });
export const clicar = (name: string | RegExp) => fireEvent.click(botao(name));
