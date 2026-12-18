import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { api, type ProfileFile } from "../lib/api";
import { ProfileFilesButton, ProfileFilesSection, formatSize } from "./ProfileFiles";

const file = (over: Partial<ProfileFile> = {}): ProfileFile => ({
  id: "a1", profile_id: "p1", name: "weekly report.csv", size: 2048,
  kind: "upload", state: "ready", content_type: "text/csv",
  created_at: "2026-09-12T00:00:00Z", container_path: "/data/artifacts/p1/a1/weekly report.csv",
  ...over,
});

function renderButton(over: Partial<Parameters<typeof ProfileFilesButton>[0]> = {}) {
  const onUpload = vi.fn().mockResolvedValue(undefined);
  const onRemove = vi.fn().mockResolvedValue(undefined);
  render(
    <ProfileFilesButton
      profileId="p1"
      profileName="Work profile"
      files={[file()]}
      uploading={false}
      error={null}
      onUpload={onUpload}
      onRemove={onRemove}
      onRefresh={vi.fn().mockResolvedValue(undefined)}
      onClearError={vi.fn()}
      {...over}
    />,
  );
  return { onUpload, onRemove };
}

describe("formatSize", () => {
  it.each([[512, "512 B"], [2048, "2.0 KB"], [5 * 1024 * 1024, "5.0 MB"], [20 * 1024, "20 KB"]])(
    "%i -> %s", (bytes, expected) => expect(formatSize(bytes as number)).toBe(expected),
  );
});

describe("ProfileFilesButton", () => {
  it("shows how many files the profile has", () => {
    renderButton();
    expect(screen.getByText("1")).toBeTruthy();
  });

  it("lists the files with their real names once opened", () => {
    renderButton();
    fireEvent.click(screen.getByTitle("Files available to this profile"));
    expect(screen.getByText("weekly report.csv")).toBeTruthy();
    expect(screen.getByText("2.0 KB")).toBeTruthy();
    // The hint names the sidebar entry the page's own file dialog will show.
    expect(screen.getByText(/Uploads — Work profile/)).toBeTruthy();
  });

  it("uploads every chosen file, not just the first", () => {
    const { onUpload } = renderButton();
    fireEvent.click(screen.getByTitle("Files available to this profile"));
    const a = new File([new Uint8Array([1])], "a.csv");
    const b = new File([new Uint8Array([2])], "b.csv");
    fireEvent.change(screen.getByTestId("profile-file-input"), { target: { files: [a, b] } });
    expect(onUpload).toHaveBeenCalledWith([a, b]);
  });

  it("names itself for a screen reader without collapsing to the badge count", () => {
    renderButton();
    expect(screen.getByLabelText("Profile files, 1 file")).toBeTruthy();
  });

  it("refreshes as soon as the panel opens instead of waiting for the poll", () => {
    const onRefresh = vi.fn().mockResolvedValue(undefined);
    renderButton({ onRefresh });
    fireEvent.click(screen.getByTitle("Files available to this profile"));
    expect(onRefresh).toHaveBeenCalled();
  });

  it("uploads the chosen file", () => {
    const { onUpload } = renderButton();
    fireEvent.click(screen.getByTitle("Files available to this profile"));
    const chosen = new File([new Uint8Array([1])], "menu.csv", { type: "text/csv" });
    fireEvent.change(screen.getByTestId("profile-file-input"), { target: { files: [chosen] } });
    expect(onUpload).toHaveBeenCalledWith([chosen]);
  });

  it("removes a file", () => {
    const { onRemove } = renderButton();
    fireEvent.click(screen.getByTitle("Files available to this profile"));
    fireEvent.click(screen.getByLabelText("Remove weekly report.csv"));
    expect(onRemove).toHaveBeenCalledWith("a1");
  });

  it("offers a download link straight to the bytes", () => {
    renderButton();
    fireEvent.click(screen.getByTitle("Files available to this profile"));
    expect(screen.getByTitle("Download to this computer").getAttribute("href")).toBe(
      "/api/profiles/p1/files/a1",
    );
  });

  it("says what to do when the profile has no files", () => {
    renderButton({ files: [] });
    fireEvent.click(screen.getByTitle("Files available to this profile"));
    expect(screen.getByText(/drop it onto the screen, or download one in the browser/)).toBeTruthy();
  });

  it("Escape closes the panel and returns focus to the trigger", () => {
    renderButton();
    const trigger = screen.getByTitle("Files available to this profile");
    fireEvent.click(trigger);
    expect(screen.getByRole("dialog")).toBeTruthy();
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(document.activeElement).toBe(trigger);
  });

  it("shows a download still in flight, with no way to fetch it yet", () => {
    renderButton({ files: [file({ kind: "download", state: "pending", size: 0, name: "export.xlsx" })] });
    fireEvent.click(screen.getByTitle("Files available to this profile"));
    expect(screen.getByText("Downloading...")).toBeTruthy();
    expect(screen.queryByTitle("Download to this computer")).toBeNull();
    expect(screen.getByLabelText("Downloaded by the browser")).toBeTruthy();
  });

  it("shows a failed download", () => {
    renderButton({ files: [file({ kind: "download", state: "failed" })] });
    fireEvent.click(screen.getByTitle("Files available to this profile"));
    expect(screen.getByText("Download failed")).toBeTruthy();
    expect(screen.queryByTitle("Download to this computer")).toBeNull();
  });

  it("marks an uploaded file differently from a downloaded one", () => {
    renderButton();
    fireEvent.click(screen.getByTitle("Files available to this profile"));
    expect(screen.getByLabelText("Uploaded")).toBeTruthy();
  });

describe("panel steadiness", () => {
  it("gives its controls a real hit target, not a 14px one", () => {
    renderButton();
    fireEvent.click(screen.getByTitle("Files available to this profile"));
    for (const label of ["Fechar", "Remove weekly report.csv"]) {
      expect(screen.getByLabelText(label).className).toContain("p-1");
    }
  });

  it("Close returns focus to the trigger, like Escape does", () => {
    renderButton();
    const trigger = screen.getByTitle("Files available to this profile");
    fireEvent.click(trigger);
    fireEvent.click(screen.getByLabelText("Fechar"));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(document.activeElement).toBe(trigger);
  });
});
});

it("agrupa a geração em Loja e envia arquivos diretamente à pasta fechada escolhida", async () => {
  vi.spyOn(api, "arquivosDaLoja").mockResolvedValue([{ id: "abc", nome: "tema.zip", pastas: ["Loja · Aurora"] }]);
  vi.spyOn(api, "listProfileFiles").mockResolvedValue(["Loja", "User", "Logins"].map(name =>
    file({ id: name, name, kind: "folder", default_folder: true })));
  vi.spyOn(api, "getProfileFileFolder").mockResolvedValue({ name: "Perfil" });
  vi.spyOn(api, "listAttachmentFolder").mockResolvedValue([]);
  const enviar = vi.spyOn(api, "uploadProfileFile").mockResolvedValue(file({}));
  try {
    render(<ProfileFilesSection profileId="p1" profileName="Perfil" nativePicker={false} />);
    const loja = await screen.findByText("Loja");
    expect(screen.queryByText(/Loja · Aurora/)).toBeNull();
    fireEvent.click(loja);
    const pasta = within(loja.closest("li")!);
    fireEvent.click(await pasta.findByText(/Loja · Aurora/));
    expect(pasta.getByText("tema.zip")).toBeTruthy();
    expect(pasta.queryByText("Pasta vazia.")).toBeNull();
    const doc = new File(["a"], "doc.txt");
    fireEvent.drop(screen.getByText("Usuário"), { dataTransfer: { items: [], files: [doc] } });
    await waitFor(() => expect(enviar).toHaveBeenCalledWith("p1", doc, undefined, { folderId: "User", path: "" }));
    expect(enviar).toHaveBeenCalledTimes(1);
  } finally {
    vi.restoreAllMocks();
  }
});

it("anexa dois arquivos e duas pastas numa única soltura em Arquivos", async () => {
  const loja = vi.spyOn(api, "arquivosDaLoja").mockResolvedValue([]);
  const listar = vi.spyOn(api, "listProfileFiles").mockResolvedValue([]);
  const consultarPasta = vi.spyOn(api, "getProfileFileFolder").mockResolvedValue({ name: "Perfil" });
  const enviar = vi.spyOn(api, "uploadProfileFile").mockImplementation(async (_id, anexo, kind) => file({
    id: anexo.name, name: anexo.name, kind: kind ?? "upload", content_type: anexo.type,
  }));
  try {
    render(<ProfileFilesSection profileId="p1" profileName="Perfil" nativePicker={false} />);
    await screen.findByText("Nenhum arquivo salvo neste perfil.");
    const pastas = ["A", "B"].map((nome) => ({
      kind: "file", webkitGetAsEntry: () => ({
        name: nome, fullPath: `/${nome}`, isFile: false, isDirectory: true,
        createReader: () => ({ readEntries: (callback: (entries: unknown[]) => void) => callback([]) }),
      }),
    }));
    const arquivos = ["c.txt", "d.txt"].map((nome) => ({
      kind: "file", getAsFile: () => new File(["texto"], nome),
    }));
    fireEvent.drop(screen.getByRole("region", { name: "Arquivos" }), { dataTransfer: { items: [...pastas, ...arquivos] } });
    await waitFor(() => expect(enviar).toHaveBeenCalledTimes(4));
    expect(enviar.mock.calls.map(([, arquivo, kind]) => [arquivo.name, kind])).toEqual([
      ["A.zip", "folder"], ["B.zip", "folder"], ["c.txt", undefined], ["d.txt", undefined],
    ]);
  } finally {
    loja.mockRestore();
    listar.mockRestore();
    consultarPasta.mockRestore();
    enviar.mockRestore();
  }
});

it("mantém o download direto e abre a prévia quando o Mac não pode abrir o arquivo", async () => {
  const listar = vi.spyOn(api, "listProfileFiles").mockResolvedValue([
    file({ name: "exemplo.txt" }),
    file({ id: "padrao", name: "Contestação", kind: "folder", default_folder: true }),
  ]);
  const pasta = vi.spyOn(api, "getProfileFileFolder").mockResolvedValue({ name: "Perfil" });
  const abrir = vi.spyOn(api, "openProfileFile").mockResolvedValue({ opened: false });
  const visualizar = vi.spyOn(api, "previewProfileFile").mockResolvedValue(
    new Response("Conteúdo do anexo", { headers: { "Content-Type": "text/plain" } }),
  );
  try {
    render(<ProfileFilesSection profileId="p1" profileName="Perfil" nativePicker />);
    expect((await screen.findByRole("link", { name: "Baixar Contestação" })).getAttribute("download")).toBe("Contestação.zip");
    expect(screen.getByRole("link", { name: "Baixar ZIP" }).getAttribute("download")).toBe("Perfil.zip");
    expect(screen.queryByRole("button", { name: "Ações de Contestação" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Ações de exemplo.txt" }));
    const menu = screen.getByRole("group", { name: "Ações de exemplo.txt" });
    const opcoes = within(menu).getAllByRole("button");
    expect(opcoes.map((opcao) => opcao.textContent)).toEqual(["Abrir no Mac", "Editar nome", "Baixar", "Excluir"]);
    const clique = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) {
      expect(this.download).toBe("exemplo.txt");
      expect(this.getAttribute("href")).toBe(api.profileFileUrl("p1", "a1"));
    });
    try {
      fireEvent.click(opcoes[2]);
      expect(clique).toHaveBeenCalledOnce();
    } finally { clique.mockRestore(); }
    fireEvent.click(screen.getByRole("button", { name: "Ações de exemplo.txt" }));
    fireEvent.click(screen.getByRole("button", { name: "Abrir no Mac" }));
    expect(await screen.findByText("Conteúdo do anexo")).toBeTruthy();
    expect(abrir).toHaveBeenCalledWith("p1", "a1", undefined);
  } finally {
    listar.mockRestore();
    pasta.mockRestore();
    abrir.mockRestore();
    visualizar.mockRestore();
  }
});

it("abre subpastas sob demanda e preserva relatórios e a prévia na pasta certa", async () => {
  const listar = vi.spyOn(api, "listProfileFiles").mockResolvedValue([
    file({ kind: "folder", name: "Materiais.zip", content_type: "application/zip" }),
  ]);
  const pasta = vi.spyOn(api, "getProfileFileFolder").mockResolvedValue({ name: "Perfil" });
  const entradas = vi.spyOn(api, "listAttachmentFolder").mockResolvedValueOnce([
    { path: "Resumo", name: "Resumo", directory: true },
    { path: "relatorio", name: "Notas", directory: false, report: true },
  ]).mockResolvedValueOnce([
    { path: "Resumo/texto.txt", name: "texto.txt", directory: false },
  ]);
  const previa = vi.spyOn(api, "previewProfileFile").mockResolvedValue(
    new Response("Em revisão", { headers: { "Content-Type": "text/plain" } }),
  );
  try {
    render(<ProfileFilesSection profileId="p1" profileName="Perfil" nativePicker={false} />);
    const principal = await screen.findByText("Materiais");
    expect(entradas).not.toHaveBeenCalled();
    expect(screen.getByText("1 pasta")).toBeTruthy();
    fireEvent.click(principal);
    const resumo = await screen.findByText("Resumo");
    expect(entradas).toHaveBeenCalledWith("p1", "a1", "");
    const relatorio = screen.getByRole("link", { name: "Baixar relatório Notas" });
    expect(relatorio.hasAttribute("download")).toBe(true);
    expect(relatorio.getAttribute("href")).toBe(api.profileReportUrl("p1", "a1"));
    fireEvent.click(resumo);
    fireEvent.click(await screen.findByRole("button", { name: "Ações de texto.txt" }));
    expect(entradas).toHaveBeenCalledWith("p1", "a1", "Resumo");
    fireEvent.click(screen.getByRole("button", { name: "Abrir arquivo" }));
    expect(await screen.findByText("Em revisão")).toBeTruthy();
    expect(previa).toHaveBeenCalledWith("p1", "a1", "Resumo/texto.txt", expect.any(AbortSignal));
    fireEvent.click(screen.getByRole("button", { name: "Fechar" }));
    fireEvent.click(principal);
    await waitFor(() => expect(screen.queryByText("texto.txt")).toBeNull());
  } finally {
    listar.mockRestore();
    pasta.mockRestore();
    entradas.mockRestore();
    previa.mockRestore();
  }
});

it("mostra a prévia na própria página ao clicar no nome, mesmo no Mac", async () => {
  const listar = vi.spyOn(api, "listProfileFiles").mockResolvedValue([file({ name: "Notas.txt" })]);
  const pasta = vi.spyOn(api, "getProfileFileFolder").mockResolvedValue({ name: "Perfil" });
  const abrir = vi.spyOn(api, "openProfileFile").mockResolvedValue({ opened: true });
  const visualizar = vi.spyOn(api, "previewProfileFile").mockResolvedValue(
    new Response("Texto de teste", { headers: { "Content-Type": "text/plain" } }),
  );
  try {
    render(<ProfileFilesSection profileId="p1" profileName="Perfil" nativePicker />);
    fireEvent.click(await screen.findByRole("button", { name: "Pré-visualizar Notas.txt" }));
    expect(await screen.findByText("Texto de teste")).toBeTruthy();
    expect(abrir).not.toHaveBeenCalled();
    expect(visualizar).toHaveBeenCalledWith("p1", "a1", undefined, expect.any(AbortSignal));
  } finally {
    listar.mockRestore();
    pasta.mockRestore();
    abrir.mockRestore();
    visualizar.mockRestore();
  }
});

it("usa o mesmo formulário de nome na pasta principal, no anexo e nos itens internos", async () => {
  vi.spyOn(api, "listProfileFiles").mockResolvedValue([
    file({ name: "Tabela.csv" }), file({ id: "lista", kind: "folder", name: "Materiais" }),
  ]);
  vi.spyOn(api, "getProfileFileFolder").mockResolvedValue({ name: "Perfil" });
  vi.spyOn(api, "listAttachmentFolder").mockResolvedValue([{ name: "Foto", directory: true, path: "Foto" }]);
  const pasta = vi.spyOn(api, "renameProfileFileFolder").mockResolvedValue({ name: "Acervo" });
  const arquivo = vi.spyOn(api, "renameProfileFile").mockRejectedValueOnce(new Error("Nome já utilizado"))
    .mockResolvedValue(file({ name: "Tabela nova.csv" }));
  const item = vi.spyOn(api, "renameAttachmentEntry").mockResolvedValue({ name: "Imagens", directory: true, path: "Imagens" });
  const botao = (name: string) => screen.getByRole("button", { name });
  const digitar = (value: string) => fireEvent.change(screen.getByLabelText("Nome"), { target: { value } });
  try {
    const enviar = vi.fn();
    render(<form onSubmit={enviar}><ProfileFilesSection profileId="p1" profileName="Perfil" nativePicker={false} /></form>);
    const materiais = await screen.findByText("Materiais");
    fireEvent.click(botao("Renomear pasta"));
    expect(screen.getByDisplayValue("Perfil")).toBeTruthy();
    fireEvent.click(botao("Cancelar"));
    expect(pasta).not.toHaveBeenCalled();
    fireEvent.click(botao("Renomear pasta"));
    digitar(" Acervo ");
    fireEvent.click(botao("Salvar"));
    await screen.findByText("Acervo");
    expect(pasta).toHaveBeenCalledWith("p1", "Acervo");
    fireEvent.click(botao("Ações de Tabela.csv"));
    fireEvent.click(botao("Editar nome"));
    digitar("  ");
    expect(botao("Salvar").hasAttribute("disabled")).toBe(true);
    digitar("Tabela nova.csv");
    fireEvent.click(botao("Salvar"));
    await screen.findByText("Nome já utilizado");
    expect(screen.getByDisplayValue("Tabela nova.csv")).toBeTruthy();
    fireEvent.click(botao("Salvar"));
    await screen.findByText("Tabela nova.csv");
    expect(arquivo).toHaveBeenLastCalledWith("p1", "a1", "Tabela nova.csv");
    fireEvent.click(materiais);
    fireEvent.click(await screen.findByRole("button", { name: "Ações de Foto" }));
    fireEvent.click(botao("Editar nome"));
    digitar("Imagens");
    fireEvent.click(botao("Salvar"));
    await screen.findByText("Imagens");
    expect(item).toHaveBeenCalledWith("p1", "lista", "Foto", "Imagens");
    expect(enviar).not.toHaveBeenCalled();
  } finally {
    vi.restoreAllMocks();
  }
});
