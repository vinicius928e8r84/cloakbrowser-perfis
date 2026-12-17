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

  it("recolhe a lista pela seta ao lado do andamento e reabre pela seta virada para a direita", () => {
    const { container } = render(<ProcessosDoPerfil userInfo={{}} onChange={vi.fn()} />);
    const lista = screen.getByRole("list", { name: "Documentos do usuário" });
    const recolher = screen.getByRole("button", { name: "Recolher documentos do usuário" });
    expect(recolher.getAttribute("aria-expanded")).toBe("true");
    expect(recolher.getAttribute("aria-controls")).toBe(lista.id);
    expect(recolher.querySelector(".lucide-chevron-down")).toBeTruthy();
    expect(recolher.querySelector(".lucide-chevron-right")).toBeNull();

    fireEvent.click(recolher);
    const mostrar = screen.getByRole("button", { name: "Mostrar documentos do usuário" });
    expect(mostrar.getAttribute("aria-expanded")).toBe("false");
    expect(mostrar.getAttribute("aria-controls")).toBe(lista.id);
    expect(mostrar.querySelector(".lucide-chevron-right")).toBeTruthy();
    expect(mostrar.querySelector(".lucide-chevron-down")).toBeNull();
    expect(lista.hidden).toBe(true);
    expect(screen.queryByRole("list", { name: "Documentos do usuário" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Detalhes de SSN" })).toBeNull();
    expect(screen.getByText("0 de 2 documentos")).toBeTruthy();

    fireEvent.click(mostrar);
    expect(screen.getByRole("button", { name: "Recolher documentos do usuário" })).toBe(recolher);
    expect(lista.hidden).toBe(false);
    expect(screen.getByRole("button", { name: "Detalhes de SSN" })).toBeTruthy();
    expect(container.querySelector("details")).toBeNull();
  });
});
