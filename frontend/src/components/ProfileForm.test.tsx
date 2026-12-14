import "@testing-library/jest-dom/vitest";

import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { api } from "../lib/api";
import { ProfileForm } from "./ProfileForm";

import { profile } from "./ProfileForm.fixture";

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

    fireEvent.click(screen.getByRole("button", { name: "Salvar" }));

    await waitFor(() => expect(onSave).toHaveBeenCalledTimes(1));
    expect(screen.queryByText("Salvo")).toBeNull();
  });
});

describe("ProfileForm extensões", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("salvar um perfil existente não manda extension_paths, para não desfazer o que a seção fez", async () => {
    const onSave = vi.fn().mockResolvedValue(undefined);
    render(
      <ProfileForm profile={profile("stopped")} hostOs="linux" viewerMode="vnc" onSave={onSave} onCancel={vi.fn()} />,
    );
    expect(screen.getByRole("button", { name: "Extensões" })).toBeTruthy();
    fireEvent.submit(screen.getByRole("button", { name: "Extensões" }).closest("form") as HTMLFormElement);
    await waitFor(() => expect(onSave).toHaveBeenCalled());
    expect(onSave.mock.calls[0][0]).not.toHaveProperty("extension_paths");
  });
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
    fireEvent.click(screen.getByRole("button", { name: "Usuário" }));
    const ssn = await screen.findByLabelText("SSN");
    expect(ssn).toHaveAttribute("type", "password");
    fireEvent.click(screen.getByRole("button", { name: "Mostrar SSN" }));
    expect(ssn).toHaveAttribute("type", "text");
    fireEvent.click(screen.getByRole("button", { name: "Ocultar SSN" }));
    expect(ssn).toHaveAttribute("type", "password");
    fireEvent.click(screen.getByRole("button", { name: "Copiar Nome" }));
    await waitFor(() => expect(escrever).toHaveBeenCalledWith("Nome teste"));

    fireEvent.click(screen.getByRole("button", { name: "Logins" }));
    fireEvent.click(screen.getByRole("button", { name: "Outlook" }));
    const grupo = within(screen.getByRole("region", { name: "Logins" }));
    const senha = grupo.getByLabelText("Senha");
    fireEvent.click(grupo.getByRole("button", { name: "Copiar Senha" }));
    await waitFor(() => expect(escrever).toHaveBeenCalledWith("senha-teste"));
    expect(senha).toHaveAttribute("type", "password");
    fireEvent.click(grupo.getByRole("button", { name: "Mostrar Senha" }));
    expect(senha).toHaveAttribute("type", "text");
    fireEvent.click(grupo.getByRole("button", { name: "Stripe" }));
    expect(grupo.getByLabelText("Senha")).toHaveAttribute("type", "password");
    expect(grupo.getByLabelText("Senha")).toHaveValue("");
    fireEvent.click(grupo.getByRole("button", { name: "Outlook" }));
    expect(grupo.getByLabelText("Senha")).toHaveAttribute("type", "password");
    expect(grupo.getByLabelText("Senha")).toHaveValue("senha-teste");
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
    fireEvent.click(await screen.findByRole("button", { name: "Marca" }));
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
    fireEvent.click(await screen.findByRole("button", { name: "Imagens" }));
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

    fireEvent.click(screen.getByRole("button", { name: "Salvar" }));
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
    fireEvent.change(screen.getByLabelText("Nome do perfil"), { target: { value: "Loja de teste" } });
    fireEvent.click(screen.getByRole("button", { name: "Loja" }));
    expect(gerar).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Criar perfil e gerar loja" }));
    fireEvent.click(screen.getByRole("button", { name: "Configurar manualmente" }));
    fireEvent.change(screen.getByLabelText("Domínio"), { target: { value: "teste.myshopify.com" } });
    fireEvent.change(screen.getByLabelText("Token de acesso"), { target: { value: "token-ficticio" } });
    fireEvent.click(screen.getByRole("button", { name: "Loja" }));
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
    fireEvent.click(screen.getByRole("button", { name: "Puxar" }));
    expect(await screen.findByText("Proxy SOCKS5 preenchido. Salve o perfil para aplicar.")).toBeInTheDocument();
    expect(puxar).toHaveBeenCalledExactlyOnceWith({ country: "US", city: "Miami", region: "Florida" });
    expect(screen.getByLabelText("Proxy")).toHaveValue("socks5://proxy.example.com:1002:teste:senha-ficticia");
    await waitFor(() => expect(screen.getByLabelText("Fuso horário")).toHaveValue("America/New_York"));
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
    fireEvent.change(screen.getByLabelText("Nome do perfil"), { target: { value: "Proxy de teste" } });
    const proxy = "http://proxy.example.com:8080";
    fireEvent.change(screen.getByLabelText("Proxy"), { target: { value: proxy } });
    expect(screen.getByRole("button", { name: "Criar perfil" })).toBeDisabled();
    await waitFor(() => expect(screen.getByLabelText("Fuso horário")).toHaveValue("America/Fortaleza"));
    expect(screen.getByRole("button", { name: /^Idioma do navegador: Automático.*pt-BR/ })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Criar perfil" }));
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
    await waitFor(() => expect(screen.getByLabelText("Fuso horário")).toHaveValue("America/New_York"));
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
  fireEvent.click(screen.getByRole("button", { name: "Salvar" }));
  await waitFor(() => expect(onSave).toHaveBeenCalledWith(expect.objectContaining({
    proxy: salvo.proxy, timezone: salvo.timezone, locale: "pt-BR", geoip: true,
  })));
});

it("sugere o nome da contingência no fluxo manual e envia a categoria ao criar", async () => {
  const sugerir = vi.spyOn(api, "sugerirNomeContingencia").mockResolvedValue({ nome: "[SHOPIFY] - [11/12] - #02" });
  const onSave = vi.fn().mockResolvedValue(true);
  try {
    render(<ProfileForm profile={null} hostOs="macos" viewerMode="vnc" onSave={onSave} onCancel={vi.fn()} />);
    const painel = screen.getByRole("combobox", { name: "Contingência" });
    expect(painel).toHaveValue("");
    fireEvent.change(painel, { target: { value: "shopify" } });
    expect(screen.getByRole("button", { name: "Criar perfil" })).toBeDisabled();
    await waitFor(() => expect(screen.getByLabelText("Nome do perfil")).toHaveValue("[SHOPIFY] - [11/12] - #02"));
    fireEvent.click(screen.getByRole("button", { name: "Criar perfil" }));
    expect(onSave).toHaveBeenCalledWith(expect.objectContaining({
      name: "[SHOPIFY] - [11/12] - #02", contingencia_categoria: "shopify",
    }), expect.any(Function), false);
  } finally {
    sugerir.mockRestore();
  }
});
