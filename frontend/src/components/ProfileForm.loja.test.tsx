import "@testing-library/jest-dom/vitest";

import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { api, type UserInfo } from "../lib/api";
import { dataLocal, exibirData } from "../lib/datasDoPainel";
import { ProfileForm } from "./ProfileForm";

import { profile } from "./ProfileForm.fixture";

it("preenche as seis abas com o pacote da loja pronta sem salvar o formulário", async () => {
  const status = vi.spyOn(api, "statusGeracaoLoja").mockResolvedValue({ etapa: "ready", pacote: true,
    versao: "v1", marca: "Aurora", nicho: "Jardins", produtos: [{ titulo: "Horta urbana", handle: "horta" }] });
  const ler = vi.spyOn(api, "getUserInfo").mockResolvedValue({ store_generation: {
    enabled: true, platform: "shopify", category: "info", format: "checkout", store_info: { random_brand: true, random_niche: true },
  } });
  const salvar = vi.spyOn(api, "saveUserInfo").mockResolvedValue({ ok: true });
  const copiar = vi.fn().mockResolvedValue(undefined);
  vi.stubGlobal("navigator", Object.assign(Object.create(navigator), { clipboard: { writeText: copiar } }));
  const imagens = vi.spyOn(api, "listarImagensBranding").mockResolvedValue({});
  const arquivos = vi.spyOn(api, "arquivosDaLoja").mockResolvedValue([
    ["Marca", "marca.json"], ["Marca", "hero.png"], ["Produtos", "produtos.json"], ["Redes Sociais", "plano.json"],
  ].map(([grupo, nome]) => ({ pastas: ["Loja · Aurora · 12345678", grupo], id: nome, nome })));
  const respostas: Record<string, unknown> = {
    "marca.json": { slogan: "Plante hoje" },
    "produtos.json": { produtos: [{ titulo: "Horta urbana", handle: "horta", kind: "guia", variantes: [{ preco: 25 }] }] },
    "plano.json": [{ titulo: "Lançamento da horta", hashtags: ["#horta"], imagem: "Jardim" }],
    imagem: { nome: "publicacao-01.png", id: "figura" },
  };
  vi.stubGlobal("fetch", async (url: string) => Response.json(respostas[url.split("/").pop()!] ?? []));
  try {
    render(<ProfileForm profile={profile("stopped")} hostOs="macos" viewerMode="vnc" abrirLoja onSave={vi.fn()} onCancel={vi.fn()} />);
    expect(await screen.findByDisplayValue("Aurora")).toBeEnabled();
    expect(screen.getByDisplayValue("Jardins")).toBeEnabled();
    expect(screen.queryByRole("button", { name: "Resultado" })).toBeNull();
    const abrir = (name: string) => fireEvent.click(screen.getByRole("button", { name }));
    abrir("Copiar Nome da marca");
    expect(copiar).toHaveBeenCalledWith("Aurora");
    const alterar = (campo: string, value: string) => fireEvent.change(screen.getByLabelText(campo), { target: { value } });
    alterar("Nicho", "");
    expect(screen.getByLabelText("Nicho")).toHaveValue("");
    alterar("Nicho", "Hortas");
    abrir("Marca");
    expect(await screen.findByDisplayValue("Plante hoje")).toBeEnabled();
    expect(screen.queryByLabelText("Modo de Slogan principal")).toBeNull();
    alterar("Slogan principal", "Novo slogan");
    abrir("Imagens");
    expect(screen.getByAltText("Banner principal · desktop")).toHaveAttribute("src", expect.stringContaining("/arquivos/hero.png"));
    const baixar = screen.getByRole("link", { name: "Baixar imagem: Banner principal · desktop" });
    expect(baixar).toHaveAttribute("download");
    expect(baixar).toHaveAttribute("href", screen.getByAltText("Banner principal · desktop").getAttribute("src"));
    expect(screen.queryByRole("button", { name: "Gerar Banner principal · desktop" })).toBeNull();
    abrir("Produtos");
    expect(screen.getByDisplayValue("Horta urbana")).toBeEnabled();
    alterar("Nome do produto 1", "Minha horta");
    abrir("Redes Sociais");
    expect(screen.queryByLabelText("Domínio")).toBeNull();
    expect(screen.getByRole("button", { name: "Plano de redes sociais" })).toHaveAttribute("aria-expanded", "false");
    abrir("Plano de redes sociais");
    expect(screen.getByDisplayValue("Lançamento da horta")).toBeVisible();
    abrir("Gerar imagens");
    const modal = await screen.findByRole("dialog", { name: "Gerar imagens do plano?" });
    fireEvent.click(within(modal).getByRole("button", { name: "Gerar imagens" }));
    expect(await screen.findByText("Baixar imagem 1")).toBeVisible();
    abrir("Contato");
    expect(screen.getByDisplayValue("contact@aurora.com")).toBeEnabled();
    alterar("Domínio", "horta.test");
    expect(salvar).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Atualizar loja" })).toBeEnabled();
    abrir("Salvar");
    await waitFor(() => expect(salvar.mock.calls[0]?.[1].store_generation?.store_info).toMatchObject({
      niche: "Hortas", random_niche: false, branding: { slogan: "Novo slogan" }, branding_manual_fields: ["slogan"],
      product_catalog: [{ name: "Minha horta" }], use_default_products: false,
      marketing_channels: { domain: "horta.test" }, use_store_marketing: false,
    }));
  } finally {
    vi.unstubAllGlobals();
    for (const mock of [status, ler, salvar, imagens, arquivos]) mock.mockRestore();
  }
});

it("salva a contagem manual de verificações da loja e a exibe ao reabrir", async () => {
  let dados: UserInfo = { store_generation: {
    enabled: false, platform: "shopify", category: "info", format: "checkout",
    store_info: { brand: "Example" },
  } };
  const leitura = vi.spyOn(api, "getUserInfo").mockImplementation(async () => dados);
  const gravacao = vi.spyOn(api, "saveUserInfo").mockImplementation(async (_id, valor) => {
    dados = valor;
    return { ok: true };
  });
  const status = vi.spyOn(api, "statusGeracaoLoja").mockResolvedValue({ etapa: "idle" });
  const formulario = <ProfileForm profile={profile("stopped")} hostOs="macos" viewerMode="vnc" abrirLoja
    onSave={vi.fn().mockResolvedValue(true)} onCancel={vi.fn()} />;
  try {
    const { unmount } = render(formulario);
    const naoVerificada = await screen.findByRole("switch", { name: "Não verificada" });
    const verificada = screen.getByRole("switch", { name: "Verificada" });
    const negada = screen.getByRole("switch", { name: "Negada" });
    const primeiraData = new Date(2026, 3, 7, 12);
    const segundaData = new Date(2026, 3, 8, 12);
    vi.setSystemTime(primeiraData);

    expect(naoVerificada).toBeChecked();
    expect(screen.queryByLabelText("Contagem de não verificada")).not.toBeInTheDocument();
    expect(screen.getAllByRole("switch").filter(item => [naoVerificada, verificada, negada].includes(item)))
      .toEqual([naoVerificada, verificada, negada]);
    expect(verificada).not.toBeChecked();
    fireEvent.click(naoVerificada);
    expect(naoVerificada).not.toBeChecked();
    fireEvent.click(negada);
    fireEvent.click(verificada);
    const verificadas = screen.getByLabelText("Contagem de verificada");
    const negadas = screen.getByLabelText("Contagem de negada");
    expect(verificadas).toHaveValue("1");
    expect(negadas).toHaveValue("1");

    vi.setSystemTime(segundaData);
    fireEvent.change(verificadas, { target: { value: "4" } });
    fireEvent.change(negadas, { target: { value: "2" } });
    expect(verificada).toBeChecked();
    expect(negada).toBeChecked();
    fireEvent.change(verificadas, { target: { value: "3" } });

    fireEvent.click(screen.getByRole("button", { name: "Histórico de verificação" }));
    const historico = screen.getByRole("dialog", { name: "Histórico de verificação" });
    expect(within(historico).getAllByText(exibirData(dataLocal(primeiraData)))).toHaveLength(2);
    expect(within(historico).getAllByText(exibirData(dataLocal(segundaData)))).toHaveLength(4);
    fireEvent.click(within(historico).getByRole("button", { name: "Fechar" }));

    fireEvent.click(screen.getByRole("button", { name: "Salvar" }));
    await waitFor(() => expect(dados.store_generation?.store_info).toMatchObject({
      brand: "Example", verification_count: 3,
      verification: {
        verified: { count: 3, history: [
          { occurrence: 1, day: dataLocal(primeiraData) },
          ...[2, 3, 4].map(occurrence => ({ occurrence, day: dataLocal(segundaData) })),
        ] },
        denied: { count: 2, history: [
          { occurrence: 1, day: dataLocal(primeiraData) },
          { occurrence: 2, day: dataLocal(segundaData) },
        ] },
        unverified: false,
      },
    }));

    unmount();
    render(formulario);
    expect(await screen.findByLabelText("Contagem de verificada")).toHaveValue("3");
    expect(screen.getByLabelText("Contagem de negada")).toHaveValue("2");
    expect(screen.getByRole("switch", { name: "Verificada" })).toBeChecked();
    expect(screen.getByRole("switch", { name: "Negada" })).toBeChecked();
  } finally {
    vi.useRealTimers();
    leitura.mockRestore();
    gravacao.mockRestore();
    status.mockRestore();
  }
});

it("abre Shopify em Processos ao escolher a configuração manual sem gerar a loja", async () => {
  const leitura = vi.spyOn(api, "getUserInfo").mockResolvedValue({});
  const status = vi.spyOn(api, "statusGeracaoLoja").mockResolvedValue({ etapa: "idle" });
  const gerar = vi.spyOn(api, "gerarLoja").mockResolvedValue({ etapa: "running" });
  try {
    render(<ProfileForm profile={profile("stopped")} hostOs="macos" viewerMode="vnc" onSave={vi.fn()} onCancel={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Loja" }));
    const configurar = await screen.findByRole("button", { name: "Configurar loja" });
    expect(configurar.previousElementSibling).toHaveTextContent("Gerar loja");
    expect(configurar.nextElementSibling).toBeNull();
    fireEvent.click(configurar);
    const modal = screen.getByRole("dialog", { name: "Configurar loja" });
    expect(within(modal).getByRole("button", { name: /Com agente/ })).toBeDisabled();
    fireEvent.click(within(modal).getByRole("button", { name: "Manual" }));
    expect(modal).not.toBeInTheDocument();
    expect(await screen.findByRole("button", { name: "Recolher processos de Shopify" })).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByLabelText("Etapas de Shopify Checkout Info")).toBeVisible();
    expect(gerar).not.toHaveBeenCalled();
  } finally {
    leitura.mockRestore();
    status.mockRestore();
    gerar.mockRestore();
  }
});

it("atualiza o prazo pela versão existente sem iniciar outra geração", async () => {
  const pronta = { etapa: "ready", versao: "original", pacote: true, shopify: "pronto" } as const;
  const ler = vi.spyOn(api, "getUserInfo").mockResolvedValue({
    store_generation: { enabled: true, platform: "shopify", category: "info", format: "checkout" },
    logins: { shopify: { apps: { online_store: { domain: "teste.myshopify.com", access_token: "ficticio" } } } },
  });
  const salvar = vi.spyOn(api, "saveUserInfo").mockResolvedValue({ ok: true });
  const status = vi.spyOn(api, "statusGeracaoLoja").mockResolvedValue(pronta);
  const gerar = vi.spyOn(api, "gerarLoja");
  const atualizar = vi.spyOn(api, "atualizarLoja").mockResolvedValue({ ...pronta, versao: "atualizada" });
  try {
    render(<ProfileForm profile={profile("stopped")} hostOs="macos" viewerMode="vnc" abrirLoja onSave={vi.fn()} onCancel={vi.fn()} />);
    await screen.findByRole("button", { name: "Cadastrar estilo de loja" });
    fireEvent.click(screen.getByRole("button", { name: "Contato" }));
    fireEvent.change(screen.getByLabelText("Prazo de entrega digital (horas)"), { target: { value: "24" } });
    fireEvent.click(screen.getByRole("button", { name: "Atualizar loja" }));
    await waitFor(() => expect(atualizar).toHaveBeenCalledWith("p1", "original"));
    expect(gerar).not.toHaveBeenCalled();
    expect(salvar).toHaveBeenCalledBefore(atualizar);
  } finally {
    for (const mock of [ler, salvar, status, gerar, atualizar]) mock.mockRestore();
  }
});

it("salva a configuração Shopify Info Checkout sem sobrescrever outros dados do perfil", async () => {
  const atual = { first_name: "Nome do perfil", address: "Endereço do perfil", number: "+12025550100", drive_link: "https://example.com",
    logins: { shopify: { apps: { online_store: { domain: "loja-teste.myshopify.com", access_token: "token-ficticio" } } } } };
  const leitura = vi.spyOn(api, "getUserInfo").mockResolvedValue(atual);
  const gravacao = vi.spyOn(api, "saveUserInfo").mockResolvedValue({ ok: true });
  const status = vi.spyOn(api, "statusGeracaoLoja").mockResolvedValue({ etapa: "idle" });
  const iniciar = vi.spyOn(api, "gerarLoja").mockResolvedValue({ etapa: "running", fase: "Na fila" });
  try {
    const onSave = vi.fn().mockResolvedValue(true);
    render(<ProfileForm profile={profile("stopped")} hostOs="macos" viewerMode="vnc" onSave={onSave} onCancel={vi.fn()} />);

    fireEvent.click(screen.getByRole("button", { name: "Loja" }));
    const gerar = await screen.findByRole("button", { name: "Gerar loja" });
    expect(screen.queryByRole("checkbox", { name: "Gerar loja" })).toBeNull();
    expect(within(screen.getByRole("group", { name: "Ações da loja" })).getByRole("button", { name: "Gerar loja" })).toBe(gerar);
    expect(screen.getByLabelText("Plataforma")).toHaveValue("shopify");
    expect(screen.getByLabelText("Categoria")).toHaveValue("info");
    expect(screen.getByLabelText("Formato")).toHaveValue("checkout");
    const usarPerfil = screen.getByRole("switch", { name: "Usar informações do perfil" });
    expect(usarPerfil).toBeChecked();
    expect(screen.queryByLabelText("First Name")).toBeNull();
    expect(screen.queryByLabelText("Address")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Contato" }));
    expect(screen.getByLabelText("Prazo de entrega digital (horas)")).toHaveValue(1);
    expect(screen.queryByLabelText("Instagram")).toBeNull();
    expect(screen.getByLabelText("Endereço comercial público completo")).toHaveValue(atual.address);
    expect(screen.getByLabelText("Telefone público de suporte")).toHaveValue(atual.number);
    fireEvent.click(screen.getByRole("button", { name: "Conta" }));
    fireEvent.click(usarPerfil);
    expect(screen.getByLabelText("First Name")).toHaveValue(atual.first_name);
    expect(screen.getByLabelText("Address")).toHaveValue(atual.address);
    expect(screen.queryByLabelText("Drive Link")).toBeNull();
    expect(screen.getByLabelText("Address")).toBeEnabled();
    fireEvent.change(screen.getByLabelText("First Name"), { target: { value: "Nome da loja" } });
    fireEvent.click(usarPerfil);
    expect(screen.queryByLabelText("First Name")).toBeNull();
    fireEvent.click(usarPerfil);
    expect(screen.getByLabelText("First Name")).toHaveValue("Nome da loja");

    fireEvent.change(screen.getByLabelText("Formato"), { target: { value: "vitrine" } });
    expect(screen.queryByRole("switch", { name: "Usar informações do perfil" })).toBeNull();
    expect(screen.getByText("Combinação reservada para uma etapa futura.")).toBeInTheDocument();
    expect(gerar).toBeDisabled();
    fireEvent.change(screen.getByLabelText("Formato"), { target: { value: "checkout" } });

    const padrao = screen.getByRole("switch", { name: "Padrão" });
    const moeda = screen.getByRole("button", { name: /^Moeda: USD/ });
    expect(padrao).toBeChecked();
    expect(moeda).toBeDisabled();
    expect(moeda).toHaveTextContent("USD");
    fireEvent.click(padrao);
    expect(moeda).toBeEnabled();
    for (const [titulo, rotulo, valor] of [
      ["Nicho", "Nome do nicho", "Educação"],
      ["Nome da marca", "Nome da marca", "Example"],
    ]) {
      fireEvent.click(screen.getByRole("button", { name: `${titulo}: Aleatório` }));
      const grupo = within(screen.getByRole("group", { name: titulo }));
      const aleatorio = grupo.getByRole("radio", { name: "Aleatório" });
      const digitar = grupo.getByRole("radio", { name: "Personalizado" });
      expect(aleatorio).toBeChecked();
      expect(grupo.queryByLabelText(rotulo)).toBeNull();
      fireEvent.click(digitar);
      fireEvent.change(grupo.getByLabelText(rotulo), { target: { value: valor } });
      fireEvent.click(aleatorio);
      expect(grupo.queryByLabelText(rotulo)).toBeNull();
      fireEvent.click(digitar);
      expect(grupo.getByLabelText(rotulo)).toHaveValue(valor);
    }
    fireEvent.click(screen.getByRole("button", { name: "Redes Sociais" }));
    for (const [campo, valor] of Object.entries({
      Instagram: "@marca",
    })) {
      fireEvent.change(screen.getByLabelText(campo), { target: { value: valor } });
    }
    expect(screen.getByLabelText("WhatsApp")).toBeEnabled();
    expect(screen.getByLabelText("Instagram")).toBeEnabled();
    fireEvent.click(screen.getByRole("button", { name: "Contato" }));
    const dadosDaLoja = screen.getByRole("switch", { name: "Dados da loja" });
    const dominio = screen.getByLabelText("Domínio");
    const email = screen.getByLabelText("E-mail");
    expect(dadosDaLoja).toBeChecked();
    expect(dominio).toBeDisabled();
    expect(dominio).toHaveValue("example.com");
    expect(email).toHaveValue("contact@example.com");
    expect(screen.getByLabelText("SMS")).toHaveValue(atual.number);
    expect(screen.queryByLabelText("WhatsApp")).toBeNull();
    fireEvent.click(dadosDaLoja);
    expect(dominio).toHaveValue("nomedamarca.com");
    expect(screen.getByLabelText("SMS")).toBeEnabled();
    fireEvent.change(dominio, { target: { value: "nomedamarca.net" } });
    fireEvent.change(email, { target: { value: "nomedamarca@example.net" } });
    expect(screen.getByText("example.net")).toBeTruthy();
    expect(screen.getByText("example@example.net")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Conta" }));
    fireEvent.click(moeda);
    fireEvent.change(screen.getByRole("searchbox", { name: "Pesquisar moeda" }), { target: { value: "GBP" } });
    fireEvent.click(screen.getByRole("button", { name: /^GBP —/ }));
    fireEvent.click(padrao);
    expect(moeda).toHaveTextContent("USD");
    expect(screen.getByRole("button", { name: /^Fuso horário: America\/New_York/ })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Redes Sociais" }));
    expect(screen.getByLabelText("Instagram")).toHaveValue("@marca");
    fireEvent.click(screen.getByRole("button", { name: "Conta" }));
    expect(onSave).not.toHaveBeenCalled();
    fireEvent.click(padrao);
    expect(moeda).toHaveTextContent("GBP");
    const fuso = screen.getByRole("button", { name: /^Fuso horário:/ });
    fireEvent.click(fuso);
    const buscaFuso = screen.getByRole("searchbox", { name: "Pesquisar fuso horário" });
    fireEvent.change(buscaFuso, { target: { value: "America New York" } });
    expect(screen.getByRole("button", { name: /^America\/New_York —/ })).toBeTruthy();
    fireEvent.change(buscaFuso, { target: { value: "UTC +0:00" } });
    expect(screen.getByRole("button", { name: /^UTC — UTC\+00:00/ })).toBeTruthy();
    fireEvent.keyDown(buscaFuso, { key: "Escape" });
    expect(buscaFuso).toHaveValue("");
    expect(fuso).toHaveAttribute("aria-expanded", "true");
    fireEvent.keyDown(buscaFuso, { key: "Escape" });
    expect(fuso).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(screen.getByRole("button", { name: /^Idioma:/ }));
    fireEvent.change(screen.getByRole("searchbox", { name: "Pesquisar idioma" }), { target: { value: "portugues" } });
    fireEvent.click(screen.getByRole("button", { name: /^português$/i }));
    fireEvent.click(screen.getByRole("button", { name: "Mercado: Estados Unidos" }));
    const mundo = screen.getByRole("checkbox", { name: "Mundo todo" });
    fireEvent.click(mundo);
    expect(mundo).toBeChecked();
    fireEvent.click(mundo);
    fireEvent.click(screen.getByRole("checkbox", { name: "América do Sul" }));
    expect(screen.getByRole("checkbox", { name: "América do Sul" })).toBeChecked();
    fireEvent.click(screen.getByRole("checkbox", { name: "América do Sul" }));
    fireEvent.change(screen.getByRole("searchbox", { name: "Pesquisar mercado" }), { target: { value: "Brasil" } });
    expect(screen.queryByRole("checkbox", { name: "Europa" })).toBeNull();
    fireEvent.click(screen.getByRole("checkbox", { name: "Brasil" }));
    expect(screen.getByRole("button", { name: "Mercado: Brasil" })).toBeTruthy();
    expect(screen.queryByRole("table", { name: "Produtos da loja" })).toBeNull();
    expect(screen.queryByRole("switch", { name: "Padrão de produtos" })).toBeNull();
    const painelProdutos = screen.getByRole("button", { name: "Produtos" });
    fireEvent.click(painelProdutos);
    const sync = screen.getByRole("switch", { name: "Sync" });
    expect(sync).not.toBeChecked();
    fireEvent.click(sync);
    expect(sync).toBeChecked();
    expect(onSave).not.toHaveBeenCalled();
    const tabela = within(screen.getByRole("table", { name: "Produtos da loja" }));
    const produtosPadrao = screen.getByRole("switch", { name: "Padrão de produtos" });
    expect(produtosPadrao).toBeChecked();
    expect(tabela.getAllByRole("row")).toHaveLength(9);
    expect(tabela.getAllByRole("cell", { name: "Guia (individual)" })).toHaveLength(5);
    expect(tabela.getAllByRole("cell", { name: "Combo (inclui guias)" })).toHaveLength(3);
    expect(tabela.queryByRole("textbox")).toBeNull();
    fireEvent.click(produtosPadrao);
    fireEvent.change(tabela.getByLabelText("Nome do produto 1"), { target: { value: "Meu guia" } });
    fireEvent.click(tabela.getByRole("button", { name: "Remover produto 2" }));
    expect(tabela.getAllByRole("row")).toHaveLength(8);
    const adicionar = screen.getByRole("button", { name: "Adicionar" });
    fireEvent.click(adicionar);
    fireEvent.click(screen.getByRole("button", { name: "Adicionar tipo" }));
    fireEvent.change(screen.getByLabelText("Nome do tipo"), { target: { value: "Planilha" } });
    fireEvent.click(screen.getByRole("button", { name: "Criar tipo" }));
    fireEvent.click(adicionar);
    fireEvent.click(screen.getByRole("button", { name: "Adicionar produto" }));
    fireEvent.change(tabela.getByLabelText("Nome do produto 8"), { target: { value: "Nova planilha" } });
    fireEvent.change(tabela.getByLabelText("Tipo do produto 8"), { target: { value: "Planilha" } });
    fireEvent.change(tabela.getByLabelText("Preço do produto 8"), { target: { value: "250" } });
    fireEvent.click(produtosPadrao);
    expect(tabela.getAllByRole("cell", { name: "A gerar" })).toHaveLength(8);
    fireEvent.click(produtosPadrao);
    expect(tabela.getByLabelText("Nome do produto 1")).toHaveValue("Meu guia");
    expect(screen.queryByLabelText("Slogan principal")).toBeNull();
    const branding = screen.getByRole("button", { name: "Marca" });
    fireEvent.click(branding);
    expect(screen.getByLabelText("Slogan principal")).toBeDisabled();
    for (const campo of ["Slogan principal", "Fundo", "Texto", "Cores secundárias"]) {
      fireEvent.change(screen.getByLabelText(`Modo de ${campo}`), { target: { value: "manual" } });
    }
    fireEvent.change(screen.getByLabelText("Slogan principal"), { target: { value: "Aprenda no seu ritmo" } });
    fireEvent.change(screen.getByLabelText("Fundo"), { target: { value: "#FFFFFF" } });
    fireEvent.change(screen.getByLabelText("Texto"), { target: { value: "#000000" } });
    expect(screen.getByText("Contraste texto/fundo: 21.00:1")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Adicionar cor secundária" }));
    fireEvent.change(screen.getByLabelText("Secundária 1"), { target: { value: "#136F63" } });
    fireEvent.click(screen.getByRole("button", { name: "Conta" }));
    expect(screen.queryByLabelText("Slogan principal")).toBeNull();
    expect(gravacao).not.toHaveBeenCalled();
    fireEvent.click(gerar);
    await waitFor(() => expect(gravacao).toHaveBeenCalledWith("p1", {
      ...atual,
      store_generation: {
        enabled: true, platform: "shopify", category: "info", format: "checkout",
        use_profile_info: false, manual_info: { first_name: "Nome da loja", address: atual.address, number: atual.number },
        store_info: {
          use_defaults: false, language: "pt", currency: "GBP", market: "BR",
          niche: "Educação", random_niche: false, brand: "Example", random_brand: false,
          use_default_products: false, product_types: ["Planilha"],
          product_catalog: expect.arrayContaining([
            { id: "guide-20", name: "Meu guia", kind: "guide", price: "20", quantity: 1 },
            { id: expect.any(String), name: "Nova planilha", kind: "Planilha", price: "250", quantity: 1 },
          ]),
          branding_manual_fields: ["slogan", "background_color", "text_color", "secondary_colors"],
          branding: {
            slogan: "Aprenda no seu ritmo", background_color: "#FFFFFF", text_color: "#000000",
            secondary_colors: ["#136F63"],
          },
          use_store_marketing: false,
          marketing_channels: { delivery_hours: "1", instagram: "@marca", domain: "nomedamarca.net", email: "nomedamarca@example.net" },
        },
      },
    }));
    expect(iniciar).toHaveBeenCalledExactlyOnceWith("p1");
    expect(gravacao).toHaveBeenCalledBefore(iniciar);
    expect(await screen.findByText("Em andamento")).toBeVisible();
    expect(screen.queryByText("Na fila")).toBeNull();
    expect(screen.queryByRole("button", { name: "Resultado" })).toBeNull();
  } finally {
    leitura.mockRestore();
    status.mockRestore();
    iniciar.mockRestore();
    gravacao.mockRestore();
  }
});

it("bloqueia a geração sem token e abre os dados do aplicativo API online", async () => {
  const ler = vi.spyOn(api, "getUserInfo").mockResolvedValue({
    logins: { outlook: { email: "teste@example.test", password: "ficticia" } },
  });
  const status = vi.spyOn(api, "statusGeracaoLoja").mockResolvedValue({ etapa: "idle" });
  const statusConta = vi.spyOn(api, "statusPreparacaoShopify").mockResolvedValue({
    etapa: "idle", mensagem: "Nada em andamento.",
  });
  const iniciarConta = vi.spyOn(api, "iniciarPreparacaoShopify").mockResolvedValue({
    etapa: "running", mensagem: "Abrindo o perfil",
  });
  const gerar = vi.spyOn(api, "gerarLoja");
  const salvar = vi.fn();
  try {
    render(<ProfileForm profile={profile("stopped")} hostOs="macos" viewerMode="vnc" abrirLoja
      onSave={salvar} onCancel={vi.fn()} />);
    fireEvent.click(await screen.findByRole("button", { name: "Gerar loja" }));
    const aviso = screen.getByRole("dialog", { name: "Token da API online" });
    expect(aviso).toHaveTextContent("Falta o token");
    expect(within(aviso).getByRole("button", { name: "Gerar automaticamente" })).toBeEnabled();
    fireEvent.click(within(aviso).getByRole("button", { name: "Configurar manualmente" }));
    expect(screen.getByLabelText("Aplicativo")).toHaveValue("online_store");
    expect(screen.getByLabelText("Token de acesso")).toHaveAttribute("type", "password");
    expect(salvar).not.toHaveBeenCalled();
    expect(gerar).not.toHaveBeenCalled();
    expect(iniciarConta).not.toHaveBeenCalled();
  } finally {
    ler.mockRestore();
    status.mockRestore();
    statusConta.mockRestore();
    iniciarConta.mockRestore();
    gerar.mockRestore();
  }
});

it("gera as credenciais automaticamente a partir do pop-up", async () => {
  const ler = vi.spyOn(api, "getUserInfo").mockResolvedValue({
    logins: { outlook: { email: "teste@example.test", password: "ficticia" } },
  });
  const status = vi.spyOn(api, "statusGeracaoLoja").mockResolvedValue({ etapa: "idle" });
  const statusConta = vi.spyOn(api, "statusPreparacaoShopify").mockResolvedValue({
    etapa: "idle", mensagem: "Nada em andamento.",
  });
  const iniciarConta = vi.spyOn(api, "iniciarPreparacaoShopify").mockResolvedValue({
    etapa: "running", mensagem: "Abrindo o perfil",
  });
  try {
    render(<ProfileForm profile={profile("stopped")} hostOs="macos" viewerMode="vnc" abrirLoja
      onSave={vi.fn()} onCancel={vi.fn()} />);
    fireEvent.click(await screen.findByRole("button", { name: "Gerar loja" }));
    const aviso = screen.getByRole("dialog", { name: "Token da API online" });
    fireEvent.click(within(aviso).getByRole("button", { name: "Gerar automaticamente" }));
    await waitFor(() => expect(iniciarConta).toHaveBeenCalledWith("p1"));
    expect(aviso).toHaveTextContent("Abrindo o perfil");
  } finally {
    ler.mockRestore();
    status.mockRestore();
    statusConta.mockRestore();
    iniciarConta.mockRestore();
  }
});
