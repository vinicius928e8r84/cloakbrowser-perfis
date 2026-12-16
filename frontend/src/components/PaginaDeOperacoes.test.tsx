import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { api, type Profile } from "../lib/api";
import { PaginaDeOperacoes } from "./PaginaDeOperacoes";

it("cria e recupera uma operação Shopify", async () => {
  localStorage.clear();
  vi.spyOn(api, "getUserInfo").mockImplementation(async id => ({
    store_generation: { enabled: true, category: "info", platform: "shopify", format: id === "1" ? "vitrine" : "checkout" },
  }));
  const perfis = [{ id: "1", name: "Loja A" }, { id: "2", name: "Loja B" }] as Profile[];
  const pagina = render(<PaginaDeOperacoes perfis={perfis} />);
  fireEvent.click(screen.getByRole("button", { name: "Nova operação" }));
  await screen.findByRole("option", { name: "Loja B" });
  expect(screen.getByLabelText("Tipo da vitrine")).toHaveValue("Shopify");
  expect(screen.getByRole("option", { name: "Site externo" })).toBeDisabled();
  expect(screen.queryByLabelText("Moeda da operação")).toBeNull();
  fireEvent.change(screen.getByLabelText("Nome da operação"), { target: { value: "Operação de teste" } });
  fireEvent.change(screen.getByLabelText("Loja vitrine"), { target: { value: "Shopify:1" } });
  fireEvent.change(screen.getByLabelText("Loja checkout"), { target: { value: "Shopify:2" } });
  fireEvent.click(screen.getByRole("button", { name: "Criar operação" }));
  await waitFor(() => expect(screen.queryByRole("dialog", { name: "Nova operação" })).toBeNull());
  pagina.unmount();
  const lista = render(<PaginaDeOperacoes perfis={perfis} />);
  const criada = screen.getByRole("listitem", { name: "Operação de teste" });
  expect(criada).toHaveTextContent("Loja A");
  expect(criada).toHaveTextContent("Loja B");
  expect(screen.getByRole("listitem", { name: "Demonstração local" })).toHaveTextContent("Vitrine Demo");
  fireEvent.click(within(criada).getByLabelText("Opções de Operação de teste"));
  fireEvent.click(within(screen.getByRole("group", { name: "Opções de Operação de teste" })).getByRole("button", { name: "Editar" }));
  expect(screen.queryByLabelText("Moeda da operação")).toBeNull();
  lista.unmount();
  vi.restoreAllMocks();
});

it("alterna a operação de teste ativa e conserva a escolha ao reabrir", () => {
  localStorage.clear();
  const pagina = render(<PaginaDeOperacoes perfis={[]} />);
  const cartao = (nome: string) => within(screen.getByRole("listitem", { name: nome }));
  expect(screen.getAllByRole("button", { name: "Ativar" })).toHaveLength(2);
  fireEvent.click(cartao("Demonstração 2").getByRole("button", { name: "Ativar" }));
  expect(cartao("Demonstração 2").getByRole("button", { name: "Ativa" })).toHaveAttribute("aria-pressed", "true");
  pagina.unmount();
  const reaberta = render(<PaginaDeOperacoes perfis={[]} />);
  fireEvent.click(cartao("Demonstração 2").getByRole("button", { name: "Ativa" }));
  expect(screen.queryByRole("button", { name: "Ativa" })).toBeNull();
  reaberta.unmount();
});

it("filtra os cartões pelo seletor da barra e volta a todas as operações", () => {
  localStorage.clear();
  const barra = document.body.appendChild(document.createElement("div"));
  const pagina = render(<PaginaDeOperacoes perfis={[]} barra={barra} />);
  const topo = within(barra);
  fireEvent.click(topo.getByRole("button", { name: "Todas as operações" }));
  fireEvent.click(topo.getByRole("button", { name: "Demonstração 2" }));
  expect(screen.getAllByRole("listitem")).toHaveLength(1);
  expect(within(screen.getByRole("listitem", { name: "Demonstração 2" })).getByRole("button", { name: "Ativa" })).toBeVisible();
  fireEvent.click(topo.getByRole("button", { name: "Demonstração 2" }));
  fireEvent.click(topo.getByRole("button", { name: "Demonstração local" }));
  expect(within(screen.getByRole("listitem", { name: "Demonstração local" })).getByRole("button", { name: "Ativa" })).toBeVisible();
  fireEvent.click(topo.getByRole("button", { name: "Demonstração local" }));
  fireEvent.click(topo.getByRole("button", { name: "Todas as operações" }));
  expect(screen.getAllByRole("listitem")).toHaveLength(2);
  expect(screen.getAllByRole("button", { name: "Ativar" })).toHaveLength(2);
  pagina.unmount();
  barra.remove();
});

it("edita a demonstração ativa e só a exclui após confirmação", async () => {
  localStorage.clear();
  const pagina = render(<PaginaDeOperacoes perfis={[]} />);
  fireEvent.click(within(screen.getByRole("listitem", { name: "Demonstração 2" })).getByText("Ativar"));
  fireEvent.click(screen.getByLabelText("Opções de Demonstração 2"));
  fireEvent.click(screen.getByRole("button", { name: "Editar" }));
  expect(screen.getByLabelText("Loja checkout")).toHaveDisplayValue("Checkout Demo B");
  fireEvent.change(screen.getByLabelText("Nome da operação"), { target: { value: "Reserva" } });
  fireEvent.click(screen.getByRole("button", { name: "Salvar alterações" }));
  await waitFor(() => expect(screen.queryByRole("dialog", { name: "Editar operação" })).toBeNull());
  expect(screen.getByRole("listitem", { name: "Reserva" })).toHaveTextContent("Ativa");
  for (const resposta of ["Cancelar", "Excluir operação"]) {
    fireEvent.click(screen.getByLabelText("Opções de Reserva"));
    fireEvent.click(screen.getByRole("button", { name: "Excluir operação" }));
    fireEvent.click(within(screen.getByRole("dialog", { name: "Excluir operação" })).getByRole("button", { name: resposta }));
  }
  await screen.findByRole("listitem", { name: "Demonstração local" });
  pagina.unmount();
  const reaberta = render(<PaginaDeOperacoes perfis={[]} />);
  expect(screen.queryByRole("listitem", { name: "Reserva" })).toBeNull();
  expect(screen.getAllByRole("listitem")).toHaveLength(1);
  reaberta.unmount();
});
