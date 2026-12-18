import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import * as api from "../lib/api";
import { processosShopify } from "../lib/processosDoPerfil";
import { ProcessosDoPerfil } from "./ProcessosDoPerfil";

describe("Processos de Usuário", () => {
  it("mostra os dois documentos sem etapas vazias nem dados privados", () => {
    const dados = { ssn: "reservado", ein: "  ", documentos_procurados: { ssn: true } };
    const { container } = render(<ProcessosDoPerfil userInfo={dados} onChange={vi.fn()} />);
    expect(container.querySelector("details")).toBeNull();
    expect(screen.getByRole("heading", { name: "Usuário" })).toBeTruthy();
    expect(screen.getByRole("progressbar", { name: "Documentos informados" }).getAttribute("value")).toBe("1");
    expect(screen.getByText("Informado")).toBeTruthy();
    expect(screen.getByText("Pendente")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Mostrar documentos do usuário" }));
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
    fireEvent.click(screen.getByRole("button", { name: "Mostrar documentos do usuário" }));
    fireEvent.click(screen.getByRole("button", { name: "Detalhes de EIN" }));
    expect(screen.getByRole("status").textContent).toBe("EIN ainda não procurado");
    fireEvent.click(screen.getByRole("button", { name: "Procurar EIN" }));
    const procurados = { documentos_procurados: { ssn: true, ein: true } };
    expect(alterar).toHaveBeenCalledExactlyOnceWith(procurados);
    rerender(<ProcessosDoPerfil userInfo={procurados} onChange={alterar} />);
    expect(screen.getByRole("status").textContent).toBe("EIN não encontrado");
    expect(screen.getByRole("progressbar", { name: "Documentos informados" }).getAttribute("value")).toBe("0");
    rerender(<ProcessosDoPerfil userInfo={{ ...procurados, ssn: "privado", ein: "privado" }} onChange={alterar} />);
    expect(screen.getByRole("progressbar", { name: "Documentos informados" }).getAttribute("value")).toBe("2");
    expect(screen.getByRole("status").textContent).toBe("EIN encontrado");
    expect(screen.queryByText(/privado/)).toBeNull();
  });

  it("permite consultar o andamento em leitura, mas bloqueia a ação de procurar", () => {
    const alterar = vi.fn();
    render(<ProcessosDoPerfil userInfo={{}} onChange={alterar} disabled />);
    fireEvent.click(screen.getByRole("button", { name: "Mostrar documentos do usuário" }));
    fireEvent.click(screen.getByRole("button", { name: "Detalhes de SSN" }));
    const procurar = screen.getByRole("button", { name: "Procurar SSN" });
    expect(procurar.hasAttribute("disabled")).toBe(true);
    fireEvent.click(procurar);
    expect(alterar).not.toHaveBeenCalled();
  });

  it("recolhe a lista pela seta ao lado do andamento e reabre pela seta virada para a direita", () => {
    const { container } = render(<ProcessosDoPerfil userInfo={{}} onChange={vi.fn()} />);
    expect(screen.queryByRole("list", { name: "Documentos do usuário" })).toBeNull();
    expect(screen.getAllByRole("heading").map(h => h.textContent)).toEqual(["Usuário", "Login", "Shopify"]);
    for (const nome of ["Login", "Shopify"]) {
      const mostrar = screen.getByRole("button", { name: `Mostrar processos de ${nome}` });
      expect(mostrar.getAttribute("aria-expanded")).toBe("false");
      fireEvent.click(mostrar);
      expect(screen.getByText(`Nenhum processo de ${nome} cadastrado.`).closest("[hidden]")).toBeNull();
      fireEvent.click(screen.getByRole("button", { name: `Recolher processos de ${nome}` }));
    }
    fireEvent.click(screen.getByRole("button", { name: "Mostrar documentos do usuário" }));
    const lista = screen.getByRole("list", { name: "Documentos do usuário" });
    const recolher = screen.getByRole("button", { name: "Recolher documentos do usuário" });
    expect(recolher.getAttribute("aria-expanded")).toBe("true");
    expect(recolher.getAttribute("aria-controls")).toBe(lista.parentElement!.id);
    expect(recolher.querySelector(".lucide-chevron-down")).toBeTruthy();
    expect(recolher.querySelector(".lucide-chevron-right")).toBeNull();

    fireEvent.click(recolher);
    const mostrar = screen.getByRole("button", { name: "Mostrar documentos do usuário" });
    expect(mostrar.getAttribute("aria-expanded")).toBe("false");
    expect(mostrar.getAttribute("aria-controls")).toBe(lista.parentElement!.id);
    expect(mostrar.querySelector(".lucide-chevron-right")).toBeTruthy();
    expect(mostrar.querySelector(".lucide-chevron-down")).toBeNull();
    expect(lista.parentElement!.hidden).toBe(true);
    expect(screen.queryByRole("list", { name: "Documentos do usuário" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Detalhes de SSN" })).toBeNull();
    expect(screen.getByText("0 de 2 documentos")).toBeTruthy();

    fireEvent.click(mostrar);
    expect(screen.getByRole("button", { name: "Recolher documentos do usuário" })).toBe(recolher);
    expect(lista.parentElement!.hidden).toBe(false);
    expect(screen.getByRole("button", { name: "Detalhes de SSN" })).toBeTruthy();
    expect(container.querySelector("details")).toBeNull();
  });
});


const fasesCheckoutInfo = [...processosShopify[0][1], ...processosShopify[1][1]];

function expandirFases() {
  for (const [fase] of fasesCheckoutInfo) fireEvent.click(screen.getByRole("button", { name: `Mostrar processos de ${fase}` }));
  for (const nome of ["App de desenvolvedor", "Domínio"]) fireEvent.click(screen.getByRole("button", { name: `Mostrar processos de ${nome}` }));
}

describe("Shopify Checkout Info", () => {
  const loja = { enabled: false, platform: "shopify", category: "info", format: "checkout" } as const;
  it("mostra a origem e o horário apenas nos logs da etapa", async () => {
    const data = "2026-12-18T01:52:07Z";
    const evento = { data, origem: "api", estado: "concluido", mensagem: "Concluído" };
    const pedido = vi.spyOn(api, "request").mockResolvedValue({ shopify_checkout_info: {
      marca: { ...evento, atualizado_em: data, logs: [evento] },
    } });
    try {
      render(<ProcessosDoPerfil abrirShopify profileId="p1" userInfo={{ store_generation: loja }} onChange={vi.fn()} />);
      expandirFases();
      await screen.findByRole("checkbox", { name: "Marca", checked: true });
      expect(screen.queryByText(/API|18\/12\/2026/)).toBeNull();
      fireEvent.click(screen.getByRole("button", { name: "Ver logs de Marca" }));
      const log = screen.getByRole("log");
      expect(log.textContent).toContain("API");
      expect(log.textContent).toContain(new Date(data).toLocaleString("pt-BR"));
    } finally { pedido.mockRestore(); }
  });

  it("separa configuração e geração, mantendo as políticas salvas só na geração", () => {
    const dados = { store_generation: loja, processos_concluidos: { shopify_checkout_info: { politicas: true } } };
    render(<ProcessosDoPerfil abrirShopify userInfo={dados} onChange={vi.fn()} />);
    const configurar = within(screen.getByRole("region", { name: "Configurar loja" }));
    const gerar = within(screen.getByRole("region", { name: "Gerar loja" }));
    expect(configurar.queryByText("0 de 22 etapas")).toBeNull();
    expect(gerar.queryByText("1 de 5 etapas")).toBeNull();
    expect(gerar.getByRole("progressbar", { name: "Progresso de Políticas" }).getAttribute("value")).toBe("1");
    expect(configurar.getAllByRole("heading").map(h => h.textContent)).toEqual([
      "Contas e segurança", "Configuração da loja", "Aplicativos",
      "Checkout e pagamentos", "Domínio e comunicação", "Traqueamento",
    ]);
    expect(gerar.getAllByRole("heading").map(h => h.textContent)).toEqual(["Marca e catálogo", "Políticas"]);
    expandirFases();
    expect(configurar.queryByRole("checkbox", { name: "Políticas" })).toBeNull();
    expect(gerar.getByRole("checkbox", { name: "Políticas", checked: true })).toBeTruthy();
  });

  it("conta e salva etapas separadamente, sem perder outros processos", () => {
    const alterar = vi.fn();
    const dados = { store_generation: loja, processos_concluidos: { outro: { etapa: true }, shopify_checkout_info: { criar_loja: true } } };
    const { rerender } = render(<ProcessosDoPerfil userInfo={dados} onChange={alterar} />);
    expect(screen.getByRole("progressbar", { name: "Progresso de Shopify" }).getAttribute("value")).toBe("1");
    expect(screen.getByText("1 de 25 etapas")).toBeTruthy();
    expect(screen.getByRole("progressbar", { name: "Progresso de Login" }).getAttribute("value")).toBe("0");
    expect(screen.queryByRole("checkbox")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Mostrar processos de Shopify" }));
    expandirFases();
    expect(screen.getAllByRole("checkbox")).toHaveLength(25);
    expect(screen.queryByRole("checkbox", { name: "2FA" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Mostrar processos de Login" }));
    fireEvent.click(screen.getByRole("button", { name: "Mostrar processos de Login Shopify" }));
    expect(screen.getByRole("checkbox", { name: "2FA" })).toBeTruthy();
    expect(screen.getAllByRole("checkbox")).toHaveLength(28);
    expect(screen.queryByText(/após a compra/i)).toBeNull();
    expect(screen.getByRole("link", { name: "Abrir Dynadot" }).getAttribute("href")).toBe("https://www.dynadot.com/");
    expect(screen.getByRole("link", { name: "Abrir Cloudflare" }).getAttribute("href")).toBe("https://dash.cloudflare.com/");
    fireEvent.click(screen.getByRole("checkbox", { name: /Verificar email/ }));
    const novos = { ...dados.processos_concluidos, shopify_checkout_info: { criar_loja: true, verificar_email: true } };
    expect(alterar).toHaveBeenCalledWith({ processos_concluidos: novos });
    rerender(<ProcessosDoPerfil userInfo={{ ...dados, processos_concluidos: novos }} onChange={alterar} />);
    expect(screen.getByText("1 de 25 etapas")).toBeTruthy();
    expect(screen.getByRole("progressbar", { name: "Progresso de Login" }).getAttribute("value")).toBe("1");
    fireEvent.click(screen.getByRole("checkbox", { name: /Criar loja/ }));
    expect(alterar).toHaveBeenLastCalledWith({ processos_concluidos: { ...novos, shopify_checkout_info: { criar_loja: false, verificar_email: true } } });
    rerender(<ProcessosDoPerfil userInfo={dados} onChange={alterar} disabled />);
    expect(screen.getAllByRole("checkbox").every(c => c.hasAttribute("disabled"))).toBe(true);
  });

  it("mostra Outlook só com e-mail e inclui recuperação apenas se informada", () => {
    const tela = (email: string, recovery_email = '') => <ProcessosDoPerfil userInfo={{ logins: { outlook: { email, recovery_email } } }} onChange={vi.fn()} />;
    const { rerender } = render(tela(' '));
    fireEvent.click(screen.getByRole('button', { name: 'Mostrar processos de Login' }));
    expect(screen.queryByText('Outlook')).toBeNull();
    rerender(tela('teste@example.test'));
    fireEvent.click(screen.getByRole('button', { name: 'Mostrar processos de Outlook' }));
    expect(screen.getAllByRole('checkbox')).toHaveLength(2);
    expect(screen.queryByText(/caixa de entrada/i)).toBeNull();
    expect(screen.queryByText('Login Shopify')).toBeNull();
    rerender(tela('teste@example.test', 'reserva@example.test'));
    expect(screen.getAllByRole('checkbox')).toHaveLength(3);
    const cadastro = { name: 'Cadastrar e-mail de recuperação no Outlook' };
    expect(screen.getByRole('checkbox', { ...cadastro, checked: false })).toBeTruthy();
    expect(screen.queryByText(/example.test/)).toBeNull();
    rerender(tela('outro@example.test', '   '));
    expect(screen.queryByRole('checkbox', cadastro)).toBeNull();
    expect(screen.getAllByRole('checkbox')).toHaveLength(2);
  });

  it("só oferece o checklist na combinação de loja correspondente", () => {
    const { rerender } = render(<ProcessosDoPerfil userInfo={{ store_generation: loja }} onChange={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Mostrar processos de Shopify" }));
    for (const config of [{ ...loja, category: "fisico" }, { ...loja, platform: "web" }, { ...loja, format: "vitrine" }] as const) {
      rerender(<ProcessosDoPerfil userInfo={{ store_generation: config }} onChange={vi.fn()} />);
      expect(screen.queryByRole("checkbox")).toBeNull();
      expect(screen.getByRole("progressbar", { name: "Progresso de Shopify" }).getAttribute("value")).toBe("0");
    }
    rerender(<ProcessosDoPerfil userInfo={{ store_generation: loja }} onChange={vi.fn()} />);
    expandirFases();
    expect(screen.getAllByRole("checkbox")).toHaveLength(25);
  });
});


it("inicia cada fase recolhida, com barra e contador, e agrupa apps e domínio", () => {
  render(<ProcessosDoPerfil userInfo={{ store_generation: { enabled: false, platform: "shopify", category: "info", format: "checkout" } }} onChange={vi.fn()} />);
  fireEvent.click(screen.getByRole("button", { name: "Mostrar processos de Shopify" }));
  for (const [fase] of fasesCheckoutInfo) {
    expect(screen.getByRole("button", { name: `Mostrar processos de ${fase}` }).getAttribute("aria-expanded")).toBe("false");
    expect(screen.getByRole("progressbar", { name: `Progresso de ${fase}` }).getAttribute("value")).toBe("0");
  }
  expect(screen.queryByRole("checkbox")).toBeNull();
  expect(screen.queryByText("Shopify Checkout Info")).toBeNull();
  expandirFases();
  expect(screen.getByRole("checkbox", { name: /Loja online/ })).toBeTruthy();
  expect(screen.getByRole("checkbox", { name: /clocap/ })).toBeTruthy();
  expect(screen.getByRole("checkbox", { name: /Dynadot/ })).toBeTruthy();
  expect(screen.getByRole("checkbox", { name: /Cloudflare/ })).toBeTruthy();
  expect(screen.queryByText(/instalar e configurar|\*/)).toBeNull();
});
