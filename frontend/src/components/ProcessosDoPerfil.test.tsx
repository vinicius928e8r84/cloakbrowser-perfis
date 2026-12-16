import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ProcessosDoPerfil } from "./ProcessosDoPerfil";

describe("Processos de Usuário", () => {
  it("mostra os dois documentos sem etapas vazias nem dados privados", () => {
    const dados = { ssn: "reservado", ein: "  ", documentos_procurados: { ssn: true } };
    const { container } = render(<ProcessosDoPerfil userInfo={dados} onChange={vi.fn()} />);
    expect(container.querySelector("details")).toBeNull();
    expect(screen.getByRole("heading", { name: "Usuário" })).toBeTruthy();
    expect(screen.getByRole("progressbar").getAttribute("value")).toBe("1");
    expect(screen.getByText("Informado")).toBeTruthy();
    expect(screen.getByText("Pendente")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Detalhes de SSN" }));
    const dialogo = screen.getByRole("dialog", { name: "Detalhes de SSN" });
    expect(within(dialogo).getByRole("status").textContent).toBe("SSN encontrado");
    expect(container.textContent).not.toContain(dados.ssn);
    fireEvent.click(within(dialogo).getByRole("button", { name: "Voltar" }));
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("registra a procura sem substituir a de outro documento nem contar uma busca como conclusão", () => {
    const alterar = vi.fn();
    const { rerender } = render(<ProcessosDoPerfil userInfo={{ documentos_procurados: { ssn: true } }} onChange={alterar} />);
    fireEvent.click(screen.getByRole("button", { name: "Detalhes de EIN" }));
    expect(screen.getByRole("status").textContent).toBe("EIN ainda não procurado");
    fireEvent.click(screen.getByRole("button", { name: "Procurar EIN" }));
    const procurados = { documentos_procurados: { ssn: true, ein: true } };
    expect(alterar).toHaveBeenCalledExactlyOnceWith(procurados);
    rerender(<ProcessosDoPerfil userInfo={procurados} onChange={alterar} />);
    expect(screen.getByRole("status").textContent).toBe("EIN não encontrado");
    expect(screen.getByRole("progressbar").getAttribute("value")).toBe("0");
    rerender(<ProcessosDoPerfil userInfo={{ ...procurados, ssn: "privado", ein: "privado" }} onChange={alterar} />);
    expect(screen.getByRole("progressbar").getAttribute("value")).toBe("2");
    expect(screen.getByRole("status").textContent).toBe("EIN encontrado");
    expect(screen.queryByText(/privado/)).toBeNull();
  });

  it("permite consultar o andamento em leitura, mas bloqueia a ação de procurar", () => {
    const alterar = vi.fn();
    render(<ProcessosDoPerfil userInfo={{}} onChange={alterar} disabled />);
    fireEvent.click(screen.getByRole("button", { name: "Detalhes de SSN" }));
    const procurar = screen.getByRole("button", { name: "Procurar SSN" });
    expect(procurar.hasAttribute("disabled")).toBe(true);
    fireEvent.click(procurar);
    expect(alterar).not.toHaveBeenCalled();
  });
});
