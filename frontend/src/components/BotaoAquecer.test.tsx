import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { aquecimentoApi, rotuloDoAquecimento, type EstadoDoAquecimento } from "../lib/aquecimentoApi";
import { ApiError } from "../lib/api";
import { BotaoAquecer } from "./BotaoAquecer";

afterEach(() => vi.restoreAllMocks());

const SEM_MARCA = { dias: 0, ultimo: null, aquecido: false, texto: null };

function estado(parcial: Partial<EstadoDoAquecimento> = {}): EstadoDoAquecimento {
  return { marca: SEM_MARCA, andamento: null, ultimo: null, cronograma: null, ...parcial };
}

describe("rotuloDoAquecimento", () => {
  it("diz cada fase em português", () => {
    expect(rotuloDoAquecimento({ fase: "abrindo", site: 0, de: 6, visitados: 0 })).toBe("Abrindo para aquecer…");
    expect(rotuloDoAquecimento({ fase: "aquecendo", site: 3, de: 6, visitados: 2 })).toBe("Aquecendo: site 3 de 6");
    expect(rotuloDoAquecimento({ fase: "enviando", site: 6, de: 6, visitados: 6 })).toBe("Fechando e guardando…");
    expect(rotuloDoAquecimento({ fase: "pausado", site: 3, de: 6, visitados: 2 })).toBe(
      "Pausado: você mexeu na janela. Volta sozinho depois de 1 minuto sem mexer.",
    );
  });
});

describe("BotaoAquecer", () => {
  it("mostra a marca do perfil e o botão Aquecer", async () => {
    const marca = { dias: 2, ultimo: "2026-11-26", aquecido: false, texto: "Aquecendo: 2 de 3 dias" };
    vi.spyOn(aquecimentoApi, "ler").mockResolvedValue(estado({ marca }));

    render(<BotaoAquecer profileId="p1" rodando={false} onErro={() => {}} onResultado={() => {}} />);

    expect(await screen.findByText("Aquecendo: 2 de 3 dias")).toBeTruthy();
    expect(screen.getByRole("button", { name: /Aquecer/ })).toBeTruthy();
  });

  it("mostra a sessão do perfil que já está aquecendo", async () => {
    vi.spyOn(aquecimentoApi, "ler").mockResolvedValue(estado({
      andamento: { fase: "aquecendo", site: 2, de: 6, visitados: 1, pode_mostrar_janela: true },
    }));
    const mostrar = vi.spyOn(aquecimentoApi, "mostrar").mockResolvedValue({ aberta: true });
    const aquecer = vi.spyOn(aquecimentoApi, "aquecer");
    render(<BotaoAquecer profileId="p1" rodando={true} onErro={() => {}} onResultado={() => {}} />);
    fireEvent.click(await screen.findByRole("button", { name: "Abrir perfil" }));
    expect(mostrar).toHaveBeenCalledWith("p1");
    expect(aquecer).not.toHaveBeenCalled();
  });

  it("mostra o andamento e deixa parar agora", async () => {
    vi.spyOn(aquecimentoApi, "ler").mockResolvedValue(
      estado({ andamento: { fase: "aquecendo", site: 2, de: 6, visitados: 1 } }),
    );
    const parar = vi.spyOn(aquecimentoApi, "parar").mockResolvedValue({ parado: true });

    render(<BotaoAquecer profileId="p1" rodando={true} onErro={() => {}} onResultado={() => {}} />);

    expect(await screen.findByText("Aquecendo: site 2 de 6")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Parar agora/ }));
    expect(parar).toHaveBeenCalledWith("p1");
  });

  it("mostra a pausa só no Manager e deixa assumir a janela", async () => {
    vi.spyOn(aquecimentoApi, "ler").mockResolvedValue(
      estado({ andamento: { fase: "pausado", site: 2, de: 6, visitados: 1 } }),
    );
    const assumir = vi.spyOn(aquecimentoApi, "assumir").mockResolvedValue({ assumido: true });

    render(<BotaoAquecer profileId="p1" rodando={true} onErro={() => {}} onResultado={() => {}} />);

    expect(await screen.findByText(/Pausado: você mexeu na janela/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Assumir esta janela/ }));
    expect(assumir).toHaveBeenCalledWith("p1");
  });

  it("não oferece assumir a janela enquanto ninguém mexeu", async () => {
    vi.spyOn(aquecimentoApi, "ler").mockResolvedValue(
      estado({ andamento: { fase: "aquecendo", site: 2, de: 6, visitados: 1 } }),
    );

    render(<BotaoAquecer profileId="p1" rodando={true} onErro={() => {}} onResultado={() => {}} />);

    await screen.findByText("Aquecendo: site 2 de 6");
    expect(screen.queryByRole("button", { name: /Assumir esta janela/ })).toBeNull();
  });

  it("depois de fechar a janela no meio, o botão vira Aquecer de novo", async () => {
    const ultimo = { contou: false, mensagem: "A janela foi fechada no meio.", janela_fechada: true };
    vi.spyOn(aquecimentoApi, "ler").mockResolvedValue(estado({ ultimo }));

    render(<BotaoAquecer profileId="p1" rodando={false} onErro={() => {}} onResultado={() => {}} />);

    expect(await screen.findByRole("button", { name: /Aquecer de novo/ })).toBeTruthy();
  });

  it("repassa a recusa do servidor em português", async () => {
    vi.spyOn(aquecimentoApi, "ler").mockResolvedValue(estado());
    vi.spyOn(aquecimentoApi, "aquecer").mockRejectedValue(new ApiError(409, "O proxy não respondeu."));
    const onErro = vi.fn();

    render(<BotaoAquecer profileId="p1" rodando={false} onErro={onErro} onResultado={() => {}} />);
    fireEvent.click(await screen.findByRole("button", { name: /Aquecer/ }));

    await waitFor(() => expect(onErro).toHaveBeenLastCalledWith("O proxy não respondeu."));
  });

  it("não aparece com o perfil aberto por outro motivo", async () => {
    vi.spyOn(aquecimentoApi, "ler").mockResolvedValue(estado());

    render(<BotaoAquecer profileId="p1" rodando={true} onErro={() => {}} onResultado={() => {}} />);

    await waitFor(() => expect(aquecimentoApi.ler).toHaveBeenCalled());
    expect(screen.queryByRole("button")).toBeNull();
  });

  it("avisa o resultado quando o aquecimento acaba e não repete ao reabrir a tela", async () => {
    const andando = estado({ andamento: { fase: "aquecendo", site: 6, de: 6, visitados: 6 } });
    const fim = estado({ ultimo: { contou: true, mensagem: "Aquecimento concluído: 6 de 6 sites visitados." } });
    vi.spyOn(aquecimentoApi, "ler").mockResolvedValueOnce(andando).mockResolvedValue(fim);
    const onResultado = vi.fn();

    const tela = render(<BotaoAquecer profileId="p1" rodando={true} onErro={() => {}} onResultado={onResultado} />);
    await screen.findByText(/Aquecendo: site/);
    tela.rerender(<BotaoAquecer profileId="p1" rodando={false} onErro={() => {}} onResultado={onResultado} />);

    await waitFor(() => expect(onResultado).toHaveBeenCalledWith("Aquecimento concluído: 6 de 6 sites visitados."), {
      timeout: 4000,
    });

    const outra = vi.fn();
    render(<BotaoAquecer profileId="p1" rodando={false} onErro={() => {}} onResultado={outra} />);
    await waitFor(() => expect(aquecimentoApi.ler).toHaveBeenCalledTimes(3));
    expect(outra).not.toHaveBeenCalled();
  });
});

describe("cronograma do perfil", () => {
  it("mostra o cronograma do perfil e guarda a mudança", async () => {
    vi.spyOn(aquecimentoApi, "ler").mockResolvedValue(estado({ cronograma: "novo" }));
    const definir = vi.spyOn(aquecimentoApi, "definirCronograma").mockResolvedValue(estado({ cronograma: "manter" }));

    render(<BotaoAquecer profileId="p1" rodando={false} onErro={() => {}} onResultado={() => {}} />);
    const escolha = (await screen.findByLabelText("Cronograma de aquecimento")) as HTMLSelectElement;
    expect(escolha.value).toBe("novo");
    fireEvent.change(escolha, { target: { value: "manter" } });

    await waitFor(() => expect(definir).toHaveBeenCalledWith("p1", "manter"));
    await waitFor(() => expect(escolha.value).toBe("manter"));
  });

  it("Sem cronograma tira o cronograma", async () => {
    vi.spyOn(aquecimentoApi, "ler").mockResolvedValue(estado({ cronograma: "manter" }));
    const definir = vi.spyOn(aquecimentoApi, "definirCronograma").mockResolvedValue(estado());

    render(<BotaoAquecer profileId="p1" rodando={false} onErro={() => {}} onResultado={() => {}} />);
    fireEvent.change(await screen.findByLabelText("Cronograma de aquecimento"), { target: { value: "" } });

    await waitFor(() => expect(definir).toHaveBeenCalledWith("p1", null));
  });

  it("mostra a recusa do servidor em português e mantém o cronograma de antes", async () => {
    vi.spyOn(aquecimentoApi, "ler").mockResolvedValue(estado({ cronograma: "novo" }));
    vi.spyOn(aquecimentoApi, "definirCronograma").mockRejectedValue(
      new ApiError(409, "Este perfil está em uso por Mac B desde 14:32."),
    );
    const onErro = vi.fn();

    render(<BotaoAquecer profileId="p1" rodando={false} onErro={onErro} onResultado={() => {}} />);
    const escolha = (await screen.findByLabelText("Cronograma de aquecimento")) as HTMLSelectElement;
    fireEvent.change(escolha, { target: { value: "manter" } });

    await waitFor(() => expect(onErro).toHaveBeenLastCalledWith("Este perfil está em uso por Mac B desde 14:32."));
    expect(escolha.value).toBe("novo");
  });
});
