import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { iaApi } from "../lib/iaApi";
import { ChaveDaIa } from "./ChaveDaIa";

const CHAVE = "chave-fake-da-ia-ABCDEFGHIJKLMNOPQRSTUVWXYZ";

function abrir(guardada = false) {
  vi.spyOn(iaApi, "ler").mockResolvedValue({ chave_guardada: guardada });
  const guardar = vi.spyOn(iaApi, "guardarChave").mockResolvedValue({ chave_guardada: true });
  render(<ChaveDaIa />);
  return guardar;
}

const campo = () => screen.getByLabelText("Chave da IA", { selector: "input" }) as HTMLInputElement;

describe("ChaveDaIa", () => {
  afterEach(() => vi.restoreAllMocks());

  it("o campo esconde a chave, guarda uma vez e esvazia sem mostrar a chave de novo", async () => {
    const guardar = abrir();
    expect((await screen.findByRole("status")).textContent).toBe("Nenhuma chave guardada.");
    expect(campo().type).toBe("password");

    fireEvent.change(campo(), { target: { value: CHAVE } });
    fireEvent.click(screen.getByRole("button", { name: "Guardar chave" }));

    await waitFor(() => expect(screen.getByRole("status").textContent).toBe("Chave guardada."));
    expect(guardar).toHaveBeenCalledWith(CHAVE);
    expect(campo().value).toBe("");
    expect(document.body.textContent).not.toContain(CHAVE);
  });

  it("não deixa guardar com o campo vazio e mostra o erro sem a chave", async () => {
    const guardar = abrir(true);
    expect((await screen.findByRole("status")).textContent).toBe("Chave guardada.");
    expect((screen.getByRole("button", { name: "Guardar chave" }) as HTMLButtonElement).disabled).toBe(true);

    guardar.mockRejectedValue(new Error("Isso não parece uma chave da IA."));
    fireEvent.change(campo(), { target: { value: "curta" } });
    fireEvent.click(screen.getByRole("button", { name: "Guardar chave" }));

    expect((await screen.findByRole("alert")).textContent).toBe("Isso não parece uma chave da IA.");
  });
});
