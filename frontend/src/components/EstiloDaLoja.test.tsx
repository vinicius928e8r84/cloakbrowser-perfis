import "@testing-library/jest-dom/vitest";

import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { useState } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { EstiloDeLoja, GeracaoLoja, StoreGeneration } from "../lib/api";
import { apiEstilosDeLoja } from "../lib/estilosDeLojaApi";
import { ConfiguracaoLoja } from "./ConfiguracaoLoja";

const inicio: StoreGeneration = {
  enabled: true, platform: "shopify", category: "info", format: "checkout",
  use_profile_info: true,
  store_info: { brand: "Marca", store_theme: "padrao" },
};

const pronta: GeracaoLoja = {
  etapa: "ready", shopify: "pronto", marca: "Marca de teste",
  desatualizada: false, estilo_cadastrado: false,
};

const estilo: EstiloDeLoja = {
  id: "estilo-1", nome: "Meu estilo", criado_em: "2026-12-17T18:00:00+00:00",
  platform: "shopify", category: "info", format: "checkout",
  store_info: {
    brand: "Marca do estilo", store_theme: "premium", use_default_products: false,
    product_catalog: [{ id: "p1", name: "Guia", kind: "guide", price: "27", quantity: 2 }],
  },
};

function Editor({ geracao, aoGerar = vi.fn(), aoMudar, inicial = inicio }: {
  geracao: GeracaoLoja | null;
  aoGerar?: (valor: StoreGeneration) => void;
  aoMudar?: (valor: StoreGeneration) => void;
  inicial?: StoreGeneration;
}) {
  const [valor, setValor] = useState(inicial);
  return <ConfiguracaoLoja perfil={{}} imagensPendentes={{}} onImagemPendente={() => {}} profileId="perfil-1"
    valor={valor} disabled={false} geracao={geracao}
    onChange={(novo) => { setValor(novo); aoMudar?.(novo); }} onGerar={aoGerar} />;
}

beforeEach(() => {
  vi.spyOn(apiEstilosDeLoja, "listar").mockResolvedValue([]);
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("Ação da loja gerada", () => {
  it("exige confirmação para publicar e permite retomar o tema sem gerar outra loja", async () => {
    const gerar = vi.fn();
    render(<Editor aoGerar={gerar} geracao={{ ...pronta, versao: "v1", pacote: true, etapa: "error", shopify: "rascunhos" }} />);
    expect(screen.queryByText("Baixar pacote da loja")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Publicar loja" }));
    const dialogo = screen.getByRole("dialog", { name: "Publicar loja?" });
    fireEvent.click(within(dialogo).getByText("Cancelar"));
    expect(gerar).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Retomar tema" }));
    expect(gerar).toHaveBeenCalledOnce();
  });

  it("oferece cadastro de estilo separado da publicação", async () => {
    const cadastrar = vi.spyOn(apiEstilosDeLoja, "cadastrar").mockResolvedValue(estilo);
    render(<Editor geracao={pronta} />);

    const cadastrarBotao = screen.getByRole("button", { name: "Cadastrar estilo de loja" });
    expect(screen.queryByRole("button", { name: "Gerar loja" })).toBeNull();
    fireEvent.click(cadastrarBotao);

    const dialogo = screen.getByRole("dialog", { name: "Cadastrar estilo de loja" });
    const nome = within(dialogo).getByLabelText("Nome do estilo");
    expect(nome).toHaveValue("Marca de teste");
    fireEvent.change(nome, { target: { value: "Meu estilo" } });
    fireEvent.click(within(dialogo).getByRole("button", { name: "Cadastrar estilo" }));

    await waitFor(() => expect(cadastrar).toHaveBeenCalledWith("perfil-1", "Meu estilo"));
    expect(screen.queryByRole("dialog", { name: "Cadastrar estilo de loja" })).toBeNull();
    await waitFor(() => expect(screen.getByRole("button", { name: "Estilo cadastrado" })).toBeDisabled());
  });

  it("cadastra o estilo sem disparar o salvamento do formulário do perfil em volta", async () => {
    const cadastrar = vi.spyOn(apiEstilosDeLoja, "cadastrar").mockResolvedValue(estilo);
    const salvarPerfil = vi.fn((evento: { preventDefault: () => void }) => evento.preventDefault());
    render(<form onSubmit={salvarPerfil}><Editor geracao={pronta} /></form>);

    fireEvent.click(screen.getByRole("button", { name: "Cadastrar estilo de loja" }));
    const dialogo = screen.getByRole("dialog", { name: "Cadastrar estilo de loja" });
    fireEvent.change(within(dialogo).getByLabelText("Nome do estilo"), { target: { value: "Estilo Portal" } });
    fireEvent.click(within(dialogo).getByRole("button", { name: "Cadastrar estilo" }));

    await waitFor(() => expect(cadastrar).toHaveBeenCalledWith("perfil-1", "Estilo Portal"));
    expect(salvarPerfil).not.toHaveBeenCalled();
  });

  it("mostra Atualizar loja depois de editar e manda a configuração nova ao gerar", async () => {
    const aoGerar = vi.fn();
    render(<Editor geracao={{ ...pronta, estilo_cadastrado: true }} aoGerar={aoGerar} />);
    await act(async () => {});
    expect(screen.getByRole("button", { name: "Estilo cadastrado" })).toBeDisabled();

    fireEvent.click(screen.getByRole("switch", { name: "Padrão" }));

    const atualizar = screen.getByRole("button", { name: "Atualizar loja" });
    expect(atualizar).toBeEnabled();
    expect(screen.getByRole("button", { name: "Estilo cadastrado" })).toBeDisabled();
    fireEvent.click(atualizar);

    expect(aoGerar).toHaveBeenCalledWith(expect.objectContaining({
      enabled: true,
      store_info: expect.objectContaining({ use_defaults: false }),
    }));
  });

  it("oculta Atualizar loja ao restaurar o valor original e preserva o estilo cadastrado", async () => {
    render(<Editor geracao={{ ...pronta, estilo_cadastrado: true }} />);
    await act(async () => {});
    const padrao = screen.getByRole("switch", { name: "Padrão" });
    fireEvent.click(padrao);
    expect(screen.getByRole("button", { name: "Atualizar loja" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Estilo cadastrado" })).toBeDisabled();
    fireEvent.click(padrao);
    expect(screen.queryByRole("button", { name: "Atualizar loja" })).toBeNull();
    expect(screen.getByRole("button", { name: "Estilo cadastrado" })).toBeDisabled();
  });

  it("começa em Atualizar loja quando a loja salva está diferente da gerada", async () => {
    const aoGerar = vi.fn();
    render(<Editor geracao={{ ...pronta, desatualizada: true }} aoGerar={aoGerar} />);
    await act(async () => {});

    const atualizar = screen.getByRole("button", { name: "Atualizar loja" });
    fireEvent.click(atualizar);
    expect(aoGerar).toHaveBeenCalledWith(expect.objectContaining({ enabled: true }));
  });

  it("aplica a configuração inteira do estilo cadastrado escolhido na lista", async () => {
    vi.spyOn(apiEstilosDeLoja, "listar").mockResolvedValue([estilo]);
    const aoMudar = vi.fn();
    render(<Editor geracao={null} aoMudar={aoMudar} />);

    fireEvent.click(screen.getByRole("button", { name: "Estilo da loja: Padrão" }));
    const grupo = screen.getByRole("group", { name: "Opções de Estilo da loja" });
    fireEvent.click(await within(grupo).findByRole("button", { name: "Meu estilo" }));

    expect(aoMudar).toHaveBeenLastCalledWith(expect.objectContaining({
      platform: "shopify", category: "info", format: "checkout",
      store_info: expect.objectContaining({
        brand: "Marca do estilo", store_theme: estilo.id, use_default_products: false,
        product_catalog: estilo.store_info.product_catalog,
      }),
    }));
    expect(screen.getByRole("button", { name: "Estilo da loja: Meu estilo" })).toBeTruthy();
  });
});
