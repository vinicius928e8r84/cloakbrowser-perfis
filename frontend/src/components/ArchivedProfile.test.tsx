import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { Profile } from "../lib/api";
import { ArchivedProfileDetail, UnarchiveButton } from "./ArchivedProfile";
import { NameConflictBanner } from "./NameConflictBanner";

const archived = {
  id: "p1",
  name: "Loja BR 07",
  proxy: "http://proxy.exemplo:8080",
  locale: "pt-BR",
  timezone: null,
  notes: "conta da loja",
  tags: [{ tag: "br", color: null }],
  archived_at: "2026-11-26T12:00:00Z",
} as unknown as Profile;

describe("ArchivedProfileDetail", () => {
  it("shows the profile for reading only, with nothing to edit or open", () => {
    render(<ArchivedProfileDetail profile={archived} />);

    expect(screen.getByText(/Perfil arquivado em 26\/11\/2026/)).not.toBeNull();
    expect(screen.getByText("conta da loja")).not.toBeNull();
    expect(screen.getByText("br")).not.toBeNull();
    expect(screen.queryAllByRole("textbox")).toHaveLength(0);
    expect(screen.queryByRole("button")).toBeNull();
  });
});

describe("UnarchiveButton", () => {
  it("unarchives with a single click, no confirmation", () => {
    const confirm = vi.fn();
    vi.stubGlobal("confirm", confirm);
    const onUnarchive = vi.fn();
    render(<UnarchiveButton onUnarchive={onUnarchive} />);

    fireEvent.click(screen.getByRole("button", { name: "Desarquivar" }));

    expect(onUnarchive).toHaveBeenCalledTimes(1);
    expect(confirm).not.toHaveBeenCalled();
    vi.unstubAllGlobals();
  });
});

describe("NameConflictBanner", () => {
  it("offers to unarchive the archived profile that holds the name", () => {
    const onUnarchive = vi.fn();
    render(
      <NameConflictBanner
        conflict={{
          message: "Já existe um perfil arquivado chamado Loja BR 07.",
          archived: { id: "p1", name: "Loja BR 07" },
        }}
        onUnarchive={onUnarchive}
        onDismiss={vi.fn()}
      />,
    );

    expect(screen.getByText("Já existe um perfil arquivado chamado Loja BR 07.")).not.toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Desarquivar Loja BR 07" }));
    expect(onUnarchive).toHaveBeenCalledWith("p1");
  });

  it("has no shortcut when the name is held by a profile in use", () => {
    render(
      <NameConflictBanner
        conflict={{ message: "Já existe um perfil chamado Loja BR 07.", archived: null }}
        onUnarchive={vi.fn()}
        onDismiss={vi.fn()}
      />,
    );

    expect(screen.getByText("Já existe um perfil chamado Loja BR 07.")).not.toBeNull();
    expect(screen.queryByRole("button", { name: /Desarquivar/ })).toBeNull();
  });
});
