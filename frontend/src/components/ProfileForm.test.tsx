import "@testing-library/jest-dom/vitest";

import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { api, type Profile } from "../lib/api";
import { ProfileForm } from "./ProfileForm";

function profile(status: Profile["status"]): Profile {
  return {
    id: "p1",
    name: "Work",
    fingerprint_seed: 1,
    proxy: null,
    timezone: null,
    locale: null,
    screen_width: 1920,
    screen_height: 1080,
    gpu_family: "auto",
    humanize: false,
    human_preset: "default",
    geoip: true,
    clipboard_sync: true,
    auto_launch: false,
    color_scheme: null,
    launch_args: [],
    extension_paths: [],
    allow_3p_cookies: true,
    search_engine: "google",
    capture_preview: true,
    restore_session: true,
    transparent_proxy: false,
    portable_cookies: false,
    notes: null,
    tags: [],
    user_data_dir: "/data/profiles/p1",
    created_at: "",
    updated_at: "",
    status,
  } as unknown as Profile;
}

describe("ProfileForm edit actions", () => {
  it("leaves duplicate, reset and archive out of the edit form", () => {
    render(<ProfileForm profile={profile("stopped")} hostOs="linux" viewerMode="vnc" onSave={vi.fn()} onCancel={vi.fn()} />);
    expect(screen.queryByRole("button", { name: /Duplicate|Reset|Arquivar/ })).toBeNull();
  });
});

describe("ProfileForm refused save", () => {
  it("does not show Saved when the save was refused", async () => {
    const onSave = vi.fn().mockResolvedValue(false);
    render(
      <ProfileForm profile={profile("stopped")} hostOs="linux" viewerMode="vnc" onSave={onSave} onCancel={vi.fn()} />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() => expect(onSave).toHaveBeenCalledTimes(1));
    expect(screen.queryByText("Saved")).toBeNull();
  });
});

describe("ProfileForm extensões", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("salvar um perfil existente não manda extension_paths, para não desfazer o que a seção fez", async () => {
    const onSave = vi.fn().mockResolvedValue(undefined);
    render(
      <ProfileForm profile={profile("stopped")} hostOs="linux" viewerMode="vnc" onSave={onSave} onCancel={vi.fn()} />,
    );
    expect(screen.getByText("Extensões")).toBeTruthy();
    fireEvent.submit(screen.getByText("Extensões").closest("form") as HTMLFormElement);
    await waitFor(() => expect(onSave).toHaveBeenCalled());
    expect(onSave.mock.calls[0][0]).not.toHaveProperty("extension_paths");
  });
});

it("salva a configuração Shopify Info Checkout sem sobrescrever outros dados do perfil", async () => {
  const atual = { first_name: "Nome do perfil", address: "Endereço do perfil", number: "+12025550100", drive_link: "https://example.com" };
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
    expect(within(screen.getByRole("region", { name: "Loja" })).getAllByRole("button").at(-1)).toBe(gerar);
    expect(screen.getByLabelText("Plataforma")).toHaveValue("shopify");
    expect(screen.getByLabelText("Categoria")).toHaveValue("info");
    expect(screen.getByLabelText("Formato")).toHaveValue("checkout");
    const usarPerfil = screen.getByRole("checkbox", { name: "Usar informações do perfil" });
    expect(usarPerfil).toBeChecked();
    expect(screen.queryByLabelText("First Name")).toBeNull();
    expect(screen.queryByLabelText("Address")).toBeNull();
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
    expect(screen.queryByRole("checkbox", { name: "Usar informações do perfil" })).toBeNull();
    expect(screen.getByText("Combinação reservada para uma etapa futura.")).toBeInTheDocument();
    expect(gerar).toBeDisabled();
    fireEvent.change(screen.getByLabelText("Formato"), { target: { value: "checkout" } });

    const padrao = screen.getByRole("checkbox", { name: "Padrão" });
    const moeda = screen.getByRole("button", { name: /^Moeda: USD/ });
    expect(padrao).toBeChecked();
    expect(moeda).toBeDisabled();
    expect(moeda).toHaveTextContent("USD");
    fireEvent.click(padrao);
    expect(moeda).toBeEnabled();
    for (const [campo, valor] of Object.entries({
      Instagram: "@marca",
    })) {
      fireEvent.change(screen.getByLabelText(campo), { target: { value: valor } });
    }
    for (const [titulo, rotulo, valor] of [
      ["Nicho", "Nome do nicho", "Educação"],
      ["Nome da marca", "Nome da marca", "Marca teste"],
    ]) {
      fireEvent.click(screen.getByRole("button", { name: `${titulo}: Aleatório` }));
      const grupo = within(screen.getByRole("group", { name: titulo }));
      const aleatorio = grupo.getByRole("radio", { name: "Aleatório" });
      const digitar = grupo.getByRole("radio", { name: "Digitar" });
      expect(aleatorio).toBeChecked();
      expect(grupo.queryByLabelText(rotulo)).toBeNull();
      fireEvent.click(digitar);
      fireEvent.change(grupo.getByLabelText(rotulo), { target: { value: valor } });
      fireEvent.click(aleatorio);
      expect(grupo.queryByLabelText(rotulo)).toBeNull();
      fireEvent.click(digitar);
      expect(grupo.getByLabelText(rotulo)).toHaveValue(valor);
    }
    const dadosDaLoja = screen.getByRole("checkbox", { name: "Dados da loja" });
    const dominio = screen.getByLabelText("Domínio");
    const email = screen.getByLabelText("E-mail");
    expect(dadosDaLoja).toBeChecked();
    expect(dominio).toBeDisabled();
    expect(dominio).toHaveValue("marcateste.com");
    expect(email).toHaveValue("contact@marcateste.com");
    expect(screen.getByLabelText("SMS")).toHaveValue(atual.number);
    expect(screen.getByLabelText("WhatsApp")).toBeDisabled();
    expect(screen.getByLabelText("Instagram")).toBeEnabled();
    fireEvent.click(dadosDaLoja);
    expect(dominio).toHaveValue("nomedamarca.com");
    expect(screen.getByLabelText("SMS")).toBeEnabled();
    fireEvent.change(dominio, { target: { value: "nomedamarca.net" } });
    fireEvent.change(email, { target: { value: "oi@nomedamarca.net" } });
    expect(screen.getByText("marcateste.net")).toBeTruthy();
    expect(screen.getByText("oi@marcateste.net")).toBeTruthy();
    fireEvent.click(moeda);
    fireEvent.change(screen.getByRole("searchbox", { name: "Pesquisar moeda" }), { target: { value: "GBP" } });
    fireEvent.click(screen.getByRole("button", { name: /^GBP —/ }));
    fireEvent.click(padrao);
    expect(moeda).toHaveTextContent("USD");
    expect(screen.getByRole("button", { name: /^Fuso horário: America\/New_York/ })).toBeDisabled();
    expect(screen.getByLabelText("Instagram")).toHaveValue("@marca");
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
    expect(screen.queryByRole("checkbox", { name: "Padrão de produtos" })).toBeNull();
    const painelProdutos = screen.getByRole("button", { name: /^Produtos:/ });
    fireEvent.click(painelProdutos);
    const sync = screen.getByRole("checkbox", { name: "Sync" });
    expect(sync).not.toBeChecked();
    fireEvent.click(sync);
    expect(sync).toBeChecked();
    expect(onSave).not.toHaveBeenCalled();
    const tabela = within(screen.getByRole("table", { name: "Produtos da loja" }));
    const produtosPadrao = screen.getByRole("checkbox", { name: "Padrão de produtos" });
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
    const branding = screen.getByRole("button", { name: /^Branding:/ });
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
    fireEvent.click(branding);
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
          niche: "Educação", random_niche: false, brand: "Marca teste", random_brand: false,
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
          marketing_channels: { instagram: "@marca", domain: "nomedamarca.net", email: "oi@nomedamarca.net" },
        },
      },
    }));
    expect(iniciar).toHaveBeenCalledExactlyOnceWith("p1");
    expect(gravacao).toHaveBeenCalledBefore(iniciar);
    expect(await screen.findByText("Na fila")).toBeInTheDocument();
  } finally {
    leitura.mockRestore();
    status.mockRestore();
    iniciar.mockRestore();
    gravacao.mockRestore();
  }
});

it("revela e copia dados do usuário e de logins sem salvar o formulário", async () => {
  const leitura = vi.spyOn(api, "getUserInfo").mockResolvedValue({
    first_name: "Nome teste",
    ssn: "valor-teste",
    logins: { outlook: { password: "senha-teste" } },
  });
  const escrever = vi.fn().mockResolvedValue(undefined);
  vi.stubGlobal("navigator", { ...navigator, clipboard: { writeText: escrever } });
  const onSave = vi.fn();
  try {
    render(<ProfileForm profile={profile("stopped")} hostOs="macos" viewerMode="vnc" onSave={onSave} onCancel={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "User" }));
    const ssn = await screen.findByLabelText("SSN");
    expect(ssn).toHaveAttribute("type", "password");
    fireEvent.click(screen.getByRole("button", { name: "Mostrar SSN" }));
    expect(ssn).toHaveAttribute("type", "text");
    fireEvent.click(screen.getByRole("button", { name: "Ocultar SSN" }));
    expect(ssn).toHaveAttribute("type", "password");
    fireEvent.click(screen.getByRole("button", { name: "Copiar First Name" }));
    await waitFor(() => expect(escrever).toHaveBeenCalledWith("Nome teste"));

    fireEvent.click(screen.getByRole("button", { name: "Logins" }));
    const outlook = screen.getByText("Outlook").closest("details");
    if (!outlook) throw new Error("Seção do Outlook ausente.");
    outlook.open = true;
    const grupo = within(outlook);
    const senha = grupo.getByLabelText("Senha");
    fireEvent.click(grupo.getByRole("button", { name: "Copiar Senha" }));
    await waitFor(() => expect(escrever).toHaveBeenCalledWith("senha-teste"));
    expect(senha).toHaveAttribute("type", "password");
    fireEvent.click(grupo.getByRole("button", { name: "Mostrar Senha" }));
    expect(senha).toHaveAttribute("type", "text");
    expect(onSave).not.toHaveBeenCalled();
  } finally {
    leitura.mockRestore();
    vi.unstubAllGlobals();
  }
});

it("permite escolher o modo de cada campo de Branding", async () => {
  const leitura = vi.spyOn(api, "getUserInfo").mockResolvedValue({
    store_generation: {
      enabled: true, platform: "shopify", category: "info", format: "checkout",
      store_info: { branding: { seo_title: "Educação digital" } },
    },
  });
  try {
    render(<ProfileForm profile={profile("stopped")} hostOs="macos" viewerMode="vnc" onSave={vi.fn()} onCancel={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Loja" }));
    fireEvent.click(await screen.findByRole("button", { name: /^Branding:/ }));
    expect(screen.queryByRole("button", { name: "Gerar branding" })).toBeNull();
    const modo = screen.getByLabelText("Modo de Slogan principal");
    const slogan = screen.getByLabelText("Slogan principal");
    expect(modo).toHaveValue("auto");
    expect(slogan).toBeDisabled();
    fireEvent.change(modo, { target: { value: "manual" } });
    expect(slogan).toBeEnabled();
    expect(screen.getByLabelText("Título SEO")).toBeDisabled();
    expect(screen.getByLabelText("Título SEO")).toHaveValue("Educação digital");
  } finally {
    leitura.mockRestore();
  }
});

it("permite gerar ou enviar cada imagem de Branding e mantém a escolha de modo por imagem", async () => {
  const leitura = vi.spyOn(api, "getUserInfo").mockResolvedValue({
    store_generation: {
      enabled: true, platform: "shopify", category: "info", format: "checkout",
      store_info: { brand: "Marca teste", niche: "Educação" },
    },
  });
  const listar = vi.spyOn(api, "listarImagensBranding").mockResolvedValue({});
  const gerar = vi.spyOn(api, "gerarImagemBranding").mockResolvedValue({ versao: "1" });
  const enviar = vi.spyOn(api, "enviarImagemBranding").mockResolvedValue({ versao: "2" });
  const gravar = vi.spyOn(api, "saveUserInfo").mockResolvedValue({ ok: true });
  try {
    const onSave = vi.fn().mockResolvedValue(true);
    render(<ProfileForm profile={profile("stopped")} hostOs="macos" viewerMode="vnc" onSave={onSave} onCancel={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Loja" }));
    fireEvent.click(await screen.findByRole("button", { name: /^Branding:/ }));
    const modoLogo = screen.getByLabelText("Modo de Logo principal");
    const modoBanner = screen.getByLabelText("Modo de Banner principal · desktop");
    expect(modoLogo).toHaveValue("auto");
    expect(modoBanner).toHaveValue("auto");
    expect(gerar).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Gerar Logo principal" }));
    await waitFor(() => expect(screen.getByRole("img", { name: "Logo principal" })).toHaveAttribute(
      "src", "/api/profiles/p1/branding-images/logo/auto?v=1",
    ));
    expect(gerar).toHaveBeenCalledWith("p1", "logo", expect.objectContaining({ brand: "Marca teste", niche: "Educação" }));

    fireEvent.change(modoLogo, { target: { value: "manual" } });
    const arquivo = new File(["imagem"], "logo.png", { type: "image/png" });
    fireEvent.change(screen.getByLabelText("Enviar imagem: Logo principal"), { target: { files: [arquivo] } });
    await waitFor(() => expect(screen.getByRole("img", { name: "Logo principal" })).toHaveAttribute(
      "src", "/api/profiles/p1/branding-images/logo/manual?v=2",
    ));
    expect(enviar).toHaveBeenCalledWith("p1", "logo", arquivo);
    expect(modoBanner).toHaveValue("auto");

    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(gravar).toHaveBeenCalledWith("p1", expect.objectContaining({
      store_generation: expect.objectContaining({
        store_info: expect.objectContaining({ branding_image_modes: { logo: "manual" } }),
      }),
    })));
  } finally {
    leitura.mockRestore();
    listar.mockRestore();
    gerar.mockRestore();
    enviar.mockRestore();
    gravar.mockRestore();
  }
});

it("inicia a loja de um perfil novo depois de gravar os dados", async () => {
  const gravar = vi.spyOn(api, "saveUserInfo").mockResolvedValue({ ok: true });
  const gerar = vi.spyOn(api, "gerarLoja").mockResolvedValue({ etapa: "running", fase: "Na fila" });
  const criar = vi.fn<Parameters<typeof ProfileForm>[0]["onSave"]>(async (_dados, concluir) => concluir?.("novo"));
  try {
    render(<ProfileForm profile={null} hostOs="macos" viewerMode="vnc" onSave={criar} onCancel={vi.fn()} />);
    fireEvent.change(screen.getByLabelText("Profile Name"), { target: { value: "Loja de teste" } });
    fireEvent.click(screen.getByRole("button", { name: "Loja" }));
    expect(gerar).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Criar perfil e gerar loja" }));
    await waitFor(() => expect(gerar).toHaveBeenCalledExactlyOnceWith("novo"));
    expect(criar).toHaveBeenCalledWith(expect.objectContaining({ name: "Loja de teste" }), expect.any(Function), true);
    expect(gravar).toHaveBeenCalledBefore(gerar);
  } finally {
    gravar.mockRestore();
    gerar.mockRestore();
  }
});

it("Push carrega a localização da aba User e preenche o proxy sem salvar o perfil", async () => {
  const onSave = vi.fn();
  const ler = vi.spyOn(api, "getUserInfo").mockResolvedValue({ address_country: "US", city: "Miami", address_region: "FL" });
  const puxar = vi.spyOn(api, "pushProxyEvomi").mockResolvedValue({
    proxy: "socks5://proxy.example.com:1002:teste:senha-ficticia",
  });
  const testar = vi.spyOn(api, "testProxy").mockResolvedValue({
    ok: true, ip: "192.0.2.1", country: "US", timezone: "America/New_York", locale: "en-US",
  });
  try {
    render(<ProfileForm profile={profile("stopped")} hostOs="macos" viewerMode="vnc" onSave={onSave} onCancel={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Push" }));
    expect(await screen.findByText("Proxy SOCKS5 preenchido. Salve o perfil para aplicar.")).toBeInTheDocument();
    expect(puxar).toHaveBeenCalledExactlyOnceWith({ country: "US", city: "Miami", region: "Florida" });
    expect(screen.getByLabelText("Proxy")).toHaveValue("socks5://proxy.example.com:1002:teste:senha-ficticia");
    await waitFor(() => expect(screen.getByLabelText("Timezone")).toHaveValue("America/New_York"));
    expect(screen.getByRole("button", { name: /^Idioma do navegador: Automático.*en-US/ })).toBeInTheDocument();
    expect(onSave).not.toHaveBeenCalled();
  } finally {
    ler.mockRestore();
    puxar.mockRestore();
    testar.mockRestore();
  }
});

it("detecta o idioma no proxy e mantém o modo automático ao salvar o perfil novo", async () => {
  const onSave = vi.fn().mockResolvedValue(true);
  const testar = vi.spyOn(api, "testProxy").mockResolvedValue({
    ok: true, ip: "192.0.2.2", country: "BR", timezone: "America/Fortaleza", locale: "pt-BR",
  });
  try {
    render(<ProfileForm profile={null} hostOs="macos" viewerMode="vnc" onSave={onSave} onCancel={vi.fn()} />);
    fireEvent.change(screen.getByLabelText("Profile Name"), { target: { value: "Proxy de teste" } });
    const proxy = "http://proxy.example.com:8080";
    fireEvent.change(screen.getByLabelText("Proxy"), { target: { value: proxy } });
    expect(screen.getByRole("button", { name: "Create" })).toBeDisabled();
    await waitFor(() => expect(screen.getByLabelText("Timezone")).toHaveValue("America/Fortaleza"));
    expect(screen.getByRole("button", { name: /^Idioma do navegador: Automático.*pt-BR/ })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Create" }));
    expect(onSave).toHaveBeenCalledWith(expect.objectContaining({
      proxy, timezone: "America/Fortaleza",
    }), expect.any(Function), false);
    expect(onSave.mock.calls[0]?.[0].locale ?? null).toBeNull();
  } finally {
    testar.mockRestore();
  }
});

it("preenche o fuso de um proxy já salvo ao abrir o editor e preserva o locale manual", async () => {
  const testar = vi.spyOn(api, "testProxy").mockResolvedValue({
    ok: true, ip: "192.0.2.3", country: "US", timezone: "America/New_York", locale: "en-US",
  });
  try {
    const salvo = { ...profile("stopped"), proxy: "socks5://proxy.example.com:1002", locale: "pt-BR" };
    render(<ProfileForm profile={salvo} hostOs="macos" viewerMode="vnc" onSave={vi.fn()} onCancel={vi.fn()} />);
    await waitFor(() => expect(screen.getByLabelText("Timezone")).toHaveValue("America/New_York"));
    expect(screen.getByRole("button", { name: "Idioma do navegador: Português (Brasil) (pt-BR)" })).toBeInTheDocument();
    expect(testar).toHaveBeenCalledTimes(1);
  } finally {
    testar.mockRestore();
  }
});

it("oferece português brasileiro em primeiro lugar e salva só a escolha de idioma", async () => {
  const onSave = vi.fn().mockResolvedValue(true);
  const salvo = { ...profile("stopped"), proxy: "socks5://proxy.example.com:1002",
    timezone: "America/New_York", locale: "en-US" };
  render(<ProfileForm profile={salvo} hostOs="macos" viewerMode="vnc" onSave={onSave} onCancel={vi.fn()} />);
  fireEvent.click(screen.getByRole("button", { name: /^Idioma do navegador:/ }));
  const busca = screen.getByRole("searchbox", { name: "Pesquisar idioma do navegador" });
  const menu = busca.closest("div[id]")!;
  const opcoes = within(menu as HTMLElement);
  expect(opcoes.getAllByRole("button")[0]).toHaveTextContent("Português (Brasil)");
  fireEvent.change(busca, { target: { value: "japones" } });
  expect(opcoes.getByRole("button", { name: "japonês" })).toBeInTheDocument();
  fireEvent.click(opcoes.getByRole("button", { name: "Português (Brasil) (pt-BR)" }));
  fireEvent.click(screen.getByRole("button", { name: "Save" }));
  await waitFor(() => expect(onSave).toHaveBeenCalledWith(expect.objectContaining({
    proxy: salvo.proxy, timezone: salvo.timezone, locale: "pt-BR", geoip: true,
  })));
});

it("sugere o nome da contingência no fluxo manual e envia a categoria ao criar", async () => {
  const sugerir = vi.spyOn(api, "sugerirNomeContingencia").mockResolvedValue({ nome: "[SHOPIFY] - [11/12] - #02" });
  const onSave = vi.fn().mockResolvedValue(true);
  try {
    render(<ProfileForm profile={null} hostOs="macos" viewerMode="vnc" onSave={onSave} onCancel={vi.fn()} />);
    const painel = screen.getByText("Contingência", { selector: "summary" }).closest("details");
    expect(painel).not.toHaveAttribute("open");
    fireEvent.click(screen.getByText("Contingência", { selector: "summary" }));
    expect(screen.getByLabelText("Shopify")).not.toBeChecked();
    fireEvent.click(screen.getByLabelText("Shopify"));
    expect(screen.getByRole("button", { name: "Create" })).toBeDisabled();
    await waitFor(() => expect(screen.getByLabelText("Profile Name")).toHaveValue("[SHOPIFY] - [11/12] - #02"));
    fireEvent.click(screen.getByRole("button", { name: "Create" }));
    expect(onSave).toHaveBeenCalledWith(expect.objectContaining({
      name: "[SHOPIFY] - [11/12] - #02", contingencia_categoria: "shopify",
    }), expect.any(Function), false);
  } finally {
    sugerir.mockRestore();
  }
});
