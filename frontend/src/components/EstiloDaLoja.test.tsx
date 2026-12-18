import "@testing-library/jest-dom/vitest";

import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { useState } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { EstiloDeLoja, GeracaoLoja, StoreGeneration } from "../lib/api";
import * as servico from "../lib/api";
import { apiEstilosDeLoja } from "../lib/estilosDeLojaApi";
import * as progresso from "../hooks/useProcessosDoPerfil";
import { etapasCheckoutInfo, processoCheckoutInfo, type EstadoProcessos } from "../lib/processosDoPerfil";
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
  it("mantém Configurar loja após publicar até concluir a configuração, inclusive subetapas", () => {
    const etapas: EstadoProcessos[string] = {};
    const consulta = vi.spyOn(progresso, "useProcessosDoPerfil").mockReturnValue({
      dados: { [processoCheckoutInfo]: etapas }, erro: "", salvando: false, marcar: vi.fn(),
    });
    const tela = () => <ConfiguracaoLoja perfil={{}} profileId="p1" valor={inicio} disabled={false}
      imagensPendentes={{}} onImagemPendente={vi.fn()} onChange={vi.fn()} onGerar={vi.fn()}
      onConfigurarManual={vi.fn()} geracao={{ ...pronta, shopify: "publicado" }} />;
    const botao = () => screen.queryByRole("button", { name: "Configurar loja" });
    const { rerender } = render(tela());
    expect(screen.getByText("Loja publicada")).toBeVisible();
    expect(botao()?.previousElementSibling).toHaveTextContent("Cadastrar estilo de loja");
    expect(botao()?.nextElementSibling).toBeNull();
    expect(botao()).toBeEnabled();
    const concluida = { estado: "concluido", origem: "manual", atualizado_em: "" } as const;
    etapas.verificar_email = etapas['2fa'] = concluida;
    for (const [id] of etapasCheckoutInfo) {
      if (!["marca", "tema", "produtos", "imagens", "politicas", "cloudflare"].includes(id)) etapas[id] = concluida;
    }
    rerender(tela());
    expect(botao()).toBeEnabled();
    etapas.cloudflare = concluida;
    rerender(tela());
    expect(botao()).toBeNull();
    etapas.cloudflare = { ...concluida, estado: "pendente" };
    rerender(tela());
    expect(botao()).toBeEnabled();
    consulta.mockRestore();
  });
  it("leva ao prazo de entrega, mantém o erro até receber horas válidas e permite atualizar", async () => {
    const gerar = vi.fn();
    render(<Editor aoGerar={gerar} geracao={{ ...pronta, etapa: "error", publicando: true, pacote: true,
      erro: "Dados necessários para publicar: prazo de entrega. Confira Conta e Marketing." }} />);
    for (const name of ["Conta", "Marca", "Imagens", "Produtos", "Redes Sociais", "Contato"]) {
      fireEvent.click(screen.getByRole("button", { name }));
      expect(screen.queryByRole("region", { name: "Geração da loja" })).toBeNull();
    }
    const prazo = await screen.findByLabelText("Prazo de entrega digital (horas)");
    expect(prazo).toHaveValue("1");
    expect(screen.getByRole("button", { name: "Atualizar loja" })).toBeEnabled();
    fireEvent.change(prazo, { target: { value: "0" } });
    expect(prazo).toHaveAttribute("aria-invalid", "true");
    fireEvent.click(screen.getByRole("button", { name: "Atualizar loja" }));
    expect(gerar).not.toHaveBeenCalled();
    expect(prazo).toHaveFocus();
    fireEvent.change(prazo, { target: { value: "24" } });
    expect(prazo).not.toHaveAttribute("aria-invalid", "true");
    expect(screen.queryByRole("region", { name: "Geração da loja" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Atualizar loja" }));
    expect(gerar.mock.calls[0]?.[0].store_info.marketing_channels.delivery_hours).toBe("24");
  });

  it("aponta cada pendência e permite voltar ao campo na mesma aba", async () => {
    render(<Editor geracao={{ ...pronta, etapa: "error", publicando: true, pacote: true,
      erro: "Dados necessários para publicar: endereço, telefone, e-mail. Confira Conta e Marketing." }} />);
    for (const [nome, rotulo] of [["telefone", "Telefone público de suporte"], ["endereço", "Endereço comercial público completo"], ["e-mail", "E-mail"]] as const) {
      fireEvent.click(screen.getByRole("button", { name: `Preencher ${nome}` }));
      const campo = await screen.findByLabelText(rotulo);
      expect(campo).toHaveFocus();
      expect(campo).toBeEnabled();
      expect(campo).toHaveAttribute("aria-invalid", "true");
    }
  });
  it("só libera a publicação após retomar e concluir a criação", async () => {
    const gerar = vi.fn();
    const loja = { ...pronta, versao: "v1", pacote: true };
    const { rerender } = render(<Editor aoGerar={gerar} geracao={{ ...loja, etapa: "error", shopify: "rascunhos" }} />);
    expect(screen.queryByText("Publicar loja")).toBeNull();
    expect(await screen.findByText("Com erro")).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: "Criando loja" }));
    expect(gerar).toHaveBeenCalledOnce();

    rerender(<Editor geracao={{ ...loja, etapa: "running", fase: "Escrevendo guias e combos" }} />);
    expect(screen.queryByText(/Escrevendo guias e combos/)).toBeNull();
    expect(screen.queryByRole("button", { name: "Criando loja" })).toBeNull();
    expect(screen.getByRole("button", { name: "Pausar" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Apagar geração" })).toBeEnabled();
    expect(screen.getByText("Em andamento")).toBeVisible();
    expect(screen.queryByText("Publicar loja")).toBeNull();

    rerender(<Editor geracao={loja} />);
    expect(screen.queryByText("Criando loja")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Publicar loja" }));
    const escolha = screen.getByRole("dialog", { name: "Como deseja publicar a loja?" });
    expect(escolha).toHaveTextContent("Loja Online");
    expect(within(escolha).getByText("Pelo agente")).toBeDisabled();
    fireEvent.click(within(escolha).getByText("Pela API"));
    const dialogo = screen.getByRole("dialog", { name: "Publicar loja?" });
    fireEvent.click(within(dialogo).getByText("Cancelar"));
    expect(gerar).toHaveBeenCalledOnce();
  });

  it("permite pausar, retomar e confirmar a exclusão mesmo com os campos bloqueados", async () => {
    const solicitar = vi.spyOn(servico, "request").mockResolvedValue({ etapa: "running" });
    const rodando = { etapa: "running", versao: "v1" } as const;
    const { rerender } = render(<Editor geracao={rodando} />);
    const pausar = await screen.findByRole("button", { name: "Pausar" });
    expect(pausar).toBeEnabled();
    expect(screen.getByLabelText("Plataforma")).toBeDisabled();
    fireEvent.click(pausar);
    await waitFor(() => expect(solicitar).toHaveBeenCalledWith(expect.stringContaining("/controle?acao=pausar&versao=v1"), { method: "POST" }));
    rerender(<Editor geracao={{ ...rodando, etapa: "paused" }} />);
    fireEvent.click(screen.getByRole("button", { name: "Retomar" }));
    await waitFor(() => expect(solicitar).toHaveBeenCalledWith(expect.stringContaining("?retomar=v1"), { method: "POST" }));
    rerender(<Editor geracao={rodando} />);
    fireEvent.click(screen.getByRole("button", { name: "Apagar geração" }));
    const modal = screen.getByRole("dialog", { name: "Apagar geração da loja?" });
    expect(solicitar).toHaveBeenCalledTimes(2);
    fireEvent.click(within(modal).getByText("Apagar geração"));
    await waitFor(() => expect(solicitar).toHaveBeenCalledWith(expect.stringContaining("/controle?acao=apagar&versao=v1"), { method: "POST" }));
    rerender(<Editor geracao={{ etapa: "idle" }} />);
    expect(screen.getByRole("button", { name: "Gerar loja" })).toBeEnabled();
  });

  it("permite retomar a publicação recusada sem gerar outro catálogo", async () => {
    render(<Editor geracao={{ ...pronta, etapa: "error", publicando: true, pacote: true, versao: "v1" }} />);
    fireEvent.click(await screen.findByRole("button", { name: "Retomar publicação" }));
    const modal = screen.getByRole("dialog", { name: "Publicar loja?" });
    expect(modal).toHaveTextContent("substituir as políticas de reembolso, entrega, termos de serviço e contato");
    expect(modal).toHaveTextContent("A política de privacidade continuará sob o controle da Shopify");
    fireEvent.click(within(modal).getByText("Cancelar"));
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
