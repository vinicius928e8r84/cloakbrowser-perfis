export interface DraftAttachment {
  file: File;
  kind?: "folder";
}

export type SelecaoAnexo = { nome: string } & (
  { file: File } | { pasta: FileSystemEntry } | { conteudo: File[] }
);

const limite = 256 * 1024 * 1024;

export function selecionarArquivos(files: File[]): SelecaoAnexo[] {
  return files.map((file) => ({ nome: file.name, file }));
}

export function selecionarPastas(files: File[]): SelecaoAnexo[] {
  const pastas = new Map<string, File[]>();
  for (const file of files) {
    const nome = file.webkitRelativePath.split("/")[0];
    if (!nome || !file.webkitRelativePath.includes("/")) continue;
    const conteudo = pastas.get(nome) ?? [];
    conteudo.push(file);
    pastas.set(nome, conteudo);
  }
  return Array.from(pastas, ([nome, conteudo]) => ({ nome, conteudo }));
}

export function capturarAnexos(transfer: DataTransfer): SelecaoAnexo[] {
  const itens = Array.from(transfer.items).filter((item) => item.kind === "file");
  if (!itens.length) return selecionarArquivos(Array.from(transfer.files));
  return itens.flatMap<SelecaoAnexo>((item) => {
    const entry = item.webkitGetAsEntry?.();
    if (entry?.isDirectory) return [{ nome: entry.name, pasta: entry }];
    const file = item.getAsFile();
    return file ? [{ nome: file.name, file }] : [];
  });
}

function caminhoValido(path: string) {
  const partes = path.split("/");
  if (partes.some((parte) => !parte || parte === "." || parte === ".." || parte.includes("\\"))) {
    throw new Error("A pasta contém um caminho inválido.");
  }
  return path;
}

async function compactar(item: Exclude<SelecaoAnexo, { file: File }>) {
  const entries: Record<string, Uint8Array> = Object.create(null);
  let total = 0;

  async function adicionar(path: string, file: File) {
    total += file.size;
    if (total > limite) throw new Error("A pasta excede 256 MB.");
    entries[caminhoValido(path)] = new Uint8Array(await file.arrayBuffer());
  }

  async function ler(entry: FileSystemEntry) {
    const path = caminhoValido(entry.fullPath.slice(1));
    if (entry.isFile) {
      const file = await new Promise<File>((resolve, reject) => (entry as FileSystemFileEntry).file(resolve, reject));
      await adicionar(path, file);
    } else if (entry.isDirectory) {
      entries[`${path}/`] = new Uint8Array();
      const reader = (entry as FileSystemDirectoryEntry).createReader();
      for (;;) {
        const batch = await new Promise<FileSystemEntry[]>((resolve, reject) => reader.readEntries(resolve, reject));
        if (!batch.length) break;
        for (const child of batch) await ler(child);
      }
    }
  }

  if ("pasta" in item) await ler(item.pasta);
  else for (const file of item.conteudo) await adicionar(file.webkitRelativePath, file);

  const { zip } = await import("fflate");
  const bytes = await new Promise<Uint8Array>((resolve, reject) => {
    zip(entries, (error, data) => error ? reject(error) : resolve(data));
  });
  if (bytes.byteLength > limite) throw new Error("O ZIP da pasta excede 256 MB.");
  return new File([new Uint8Array(bytes)], `${item.nome}.zip`, { type: "application/zip" });
}

export async function processarAnexos(
  itens: SelecaoAnexo[], anexar: (item: DraftAttachment) => void | Promise<void>,
): Promise<string[]> {
  const erros = [];
  for (const item of itens) {
    try {
      await anexar("file" in item ? { file: item.file } : { file: await compactar(item), kind: "folder" });
    } catch (erro) {
      erros.push(`${item.nome} — ${erro instanceof Error ? erro.message : "Não foi possível anexar."}`);
    }
  }
  return erros;
}
