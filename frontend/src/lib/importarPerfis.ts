import { strFromU8, unzipSync, zipSync } from "fflate";
import type { DraftAttachment } from "./anexosDoPerfil";
import { api, loginFields, loginServices, shopifyAppFields, shopifyApps, userInfoFields } from "./api";
import type { DadosUsuario, ProfileCreateData, ProxyTestResult, UserInfo } from "./api";
import { camposEndereco } from "./endereco";

type Preferencias = Pick<ProfileCreateData, "notes" | "search_engine" | "screen_width" | "screen_height" | "color_scheme">;
type AnexoImportado = DraftAttachment & { destino?: "user" };
export interface PerfilImportado {
  origem: string;
  user: UserInfo;
  perfil: Preferencias;
  anexos: AnexoImportado[];
}

const limiteUser = 128 * 1024;
const limitePasta = 256 * 1024 * 1024;
const ehUser = (nome: string) => nome.split("/").at(-1)?.toLowerCase() === "user.txt";
const pastaDe = (nome: string) => nome.slice(0, nome.lastIndexOf("/") + 1);
const nomeDaPasta = (pasta: string) => pasta.split("/").at(-2) || "Anexos";
const ehPastaUser = (pasta: string) => ["user", "users"].includes(nomeDaPasta(pasta).toLowerCase());

function objeto(valor: unknown): Record<string, unknown> {
  if (typeof valor !== "object" || !valor || Array.isArray(valor)) throw new Error("Seção inválida.");
  return valor as Record<string, unknown>;
}

function textos<F extends string>(dados: Record<string, unknown>, campos: readonly F[]): Partial<Record<F, string>> {
  const resultado: Partial<Record<F, string>> = {};
  for (const campo of campos) {
    const valor = dados[campo];
    if (valor === undefined || valor === null) continue;
    if (typeof valor !== "string") throw new Error(`O campo ${campo} precisa estar entre aspas.`);
    resultado[campo] = valor;
  }
  return resultado;
}

function organizarLogins(dados: Record<string, unknown>, emailDoPerfil?: string) {
  const logins = { ...dados };
  for (const chave of ["email", "gmail", "outlook"]) delete logins[chave];
  for (const chave of ["email", "gmail", "outlook"]) {
    if (dados[chave] == null) continue;
    const conta = objeto(dados[chave]);
    const email = conta.email ?? (chave === "email" ? emailDoPerfil : undefined);
    const dominio = typeof email === "string" ? /^[^@\s]+@([^@\s]+)$/.exec(email.trim().toLowerCase())?.[1] : undefined;
    let destino = chave;
    if (dominio === "gmail.com" || dominio === "googlemail.com") destino = "gmail";
    else if (dominio && ["outlook.com", "hotmail.com", "live.com", "msn.com", "outlook.com.br", "hotmail.com.br"].includes(dominio)) destino = "outlook";
    if (destino === "email") throw new Error("Não foi possível identificar o provedor. Informe gmail ou outlook em logins para este domínio.");
    if (logins[destino] != null) throw new Error(`Há duas entradas para ${destino} em logins. Mantenha apenas uma.`);
    logins[destino] = { ...conta, email: typeof email === "string" ? email.trim() : email };
  }
  return logins;
}

function lerUser(texto: string, origem: string): PerfilImportado {
  try {
    const dados = objeto(JSON.parse(texto.replace(/^\uFEFF/, "")) as unknown);
    const campos: DadosUsuario = textos(objeto(dados.user), [...userInfoFields.map(([campo]) => campo), "drive_link"]);
    if (!Object.values(campos).some((valor) => valor.trim())) throw new Error("Preencha a seção user.");
    const user: UserInfo = campos;
    if (user.address_country) {
      user.address_country = user.address_country.trim().toUpperCase();
      if (!/^[A-Z]{2}$/.test(user.address_country)) throw new Error("Use o código do país com duas letras.");
    }

    const logins = organizarLogins(objeto(dados.logins ?? {}), user.email);
    user.logins = {};
    for (const [servico] of loginServices) {
      if (logins[servico] == null) continue;
      const dadosLogin = objeto(logins[servico]);
      const login = textos(dadosLogin, [...loginFields.map(([campo]) => campo), ...(servico === "shopify" ? ["recovery_codes"] as const : [])]);
      if (servico === "shopify" && dadosLogin.apps != null) {
        const apps = objeto(dadosLogin.apps);
        user.logins.shopify = { ...login, apps: Object.fromEntries(shopifyApps.flatMap(([app]) =>
          apps[app] == null ? [] : [[app, textos(objeto(apps[app]), shopifyAppFields.filter(([campo]) => campo !== "access_token" || app === "online_store").map(([campo]) => campo))]]
        )) };
      } else {
        user.logins[servico] = login;
      }
    }

    const config = objeto(dados.perfil ?? {});
    const perfil: Preferencias = textos(config, ["notes"]);
    for (const campo of ["screen_width", "screen_height"] as const) {
      const valor = config[campo];
      if (valor === undefined) continue;
      if (typeof valor !== "number" || !Number.isSafeInteger(valor) || valor < 1) {
        throw new Error(`Resolução inválida em ${campo}.`);
      }
      perfil[campo] = valor;
    }
    const { search_engine: busca, color_scheme: tema } = config;
    if (busca === "google" || busca === "bing" || busca === "duckduckgo" || busca === "none") perfil.search_engine = busca;
    if (tema === "light" || tema === "dark" || tema === "no-preference") perfil.color_scheme = tema;
    return { origem, user, perfil, anexos: [] };
  } catch (erro) {
    const detalhe = erro instanceof SyntaxError ? "O conteúdo precisa ser um JSON válido."
      : erro instanceof Error ? erro.message : "Não foi possível interpretar o arquivo.";
    throw new Error(`${origem} — ${detalhe}`);
  }
}

function zipDaPasta(nome: string, arquivos: Record<string, Uint8Array>): DraftAttachment {
  const bytes = zipSync(arquivos, { level: 0 });
  return { file: new File([new Uint8Array(bytes)], `${nome}.zip`, { type: "application/zip" }), kind: "folder" };
}

function anexosDaPastaUser(arquivos: Record<string, Uint8Array>): AnexoImportado[] {
  const anexos: AnexoImportado[] = [];
  const subpastas = new Map<string, Record<string, Uint8Array>>();
  for (const [caminho, dados] of Object.entries(arquivos)) {
    const barra = caminho.indexOf("/");
    if (barra < 0) {
      anexos.push({ file: new File([new Uint8Array(dados)], caminho), destino: "user" });
      continue;
    }
    const nome = caminho.slice(0, barra);
    const grupo = subpastas.get(nome) ?? Object.create(null) as Record<string, Uint8Array>;
    grupo[caminho] = dados;
    subpastas.set(nome, grupo);
  }
  for (const [nome, grupo] of subpastas) {
    anexos.push({ ...zipDaPasta(nome, grupo), destino: "user" });
  }
  return anexos;
}

async function lerPasta(anexo: DraftAttachment) {
  const bytes = new Uint8Array(await anexo.file.arrayBuffer());
  const caminhos = new Set<string>();
  let total = 0;
  const usuarios = unzipSync(bytes, { filter: ({ name, originalSize }) => {
    const segmentos = name.replace(/\/$/, "").split("/");
    if (segmentos.some((parte) => !parte || parte === "." || parte === ".." || /[\\:]/.test(parte)) || caminhos.has(name)) {
      throw new Error("A pasta contém um caminho inválido ou duplicado.");
    }
    caminhos.add(name);
    total += originalSize;
    if (total > limitePasta || caminhos.size > 10_000) throw new Error("A pasta excede o limite de anexos.");
    if (!ehUser(name)) return false;
    if (originalSize > limiteUser) throw new Error("O user.txt excede 128 KB.");
    return true;
  } });
  const perfis = new Map<string, PerfilImportado>();
  for (const [path, dados] of Object.entries(usuarios)) {
    const pasta = pastaDe(path);
    if (perfis.has(pasta)) throw new Error(`Há mais de um user.txt em ${pasta || anexo.file.name}.`);
    perfis.set(pasta, lerUser(strFromU8(dados), path));
  }
  if (!perfis.size) return { perfis: [], avulsos: 0 };

  const arquivos = unzipSync(bytes, { filter: ({ name }) => !ehUser(name) });
  const porPerfil = new Map<string, Record<string, Uint8Array>>();
  let avulsos = 0;
  for (const [path, dados] of Object.entries(arquivos)) {
    const diretorio = path.endsWith("/");
    let pasta = pastaDe(diretorio ? path.slice(0, -1) : path);
    while (pasta && !perfis.has(pasta)) pasta = pastaDe(pasta.slice(0, -1));
    if (!perfis.has(pasta)) {
      if (!diretorio && !path.endsWith("/.DS_Store")) avulsos++;
      continue;
    }
    if (diretorio && perfis.has(path)) continue;
    const grupo = porPerfil.get(pasta) ?? Object.create(null) as Record<string, Uint8Array>;
    grupo[path.slice(pasta.length)] = dados;
    porPerfil.set(pasta, grupo);
  }
  for (const [pasta, perfil] of perfis) {
    const grupo = porPerfil.get(pasta);
    if (ehPastaUser(pasta)) {
      const nome = perfil.origem.slice(pasta.length);
      const dados = usuarios[perfil.origem];
      if (dados) perfil.anexos.push({ file: new File([new Uint8Array(dados)], nome, { type: "text/plain" }), destino: "user" });
      if (grupo) perfil.anexos.push(...anexosDaPastaUser(grupo));
    } else if (grupo) {
      const nome = nomeDaPasta(pasta);
      const comRaiz = Object.fromEntries(Object.entries(grupo).map(([path, conteudo]) => [`${nome}/${path}`, conteudo]));
      perfil.anexos.push(zipDaPasta(nome, comRaiz));
    }
  }
  return { perfis: Array.from(perfis.values()), avulsos };
}

export async function lerLoteDePerfis(anexos: DraftAttachment[]) {
  const perfis: PerfilImportado[] = [];
  const avulsos: DraftAttachment[] = [];
  let semPastaDeUsuario = 0;
  for (const anexo of anexos) {
    if (anexo.kind === "folder") {
      const encontrados = await lerPasta(anexo);
      if (encontrados.perfis.length) perfis.push(...encontrados.perfis);
      else avulsos.push(anexo);
      semPastaDeUsuario += encontrados.avulsos;
    } else if (ehUser(anexo.file.name)) {
      if (anexo.file.size > limiteUser) throw new Error("O user.txt excede 128 KB.");
      const perfil = lerUser(await anexo.file.text(), anexo.file.name);
      perfil.anexos.push({ ...anexo, destino: "user" });
      perfis.push(perfil);
    } else {
      avulsos.push(anexo);
    }
  }
  if (perfis.length === 1) perfis[0]?.anexos.push(...avulsos);
  return { perfis, avulsos: semPastaDeUsuario + (perfis.length > 1 ? avulsos.length : 0) };
}

function idiomaDoProxy(geo: ProxyTestResult) {
  if (geo.locale) return geo.locale;
  if (!geo.country || !/^[A-Z]{2}$/.test(geo.country)) return null;
  return `${new Intl.Locale(`und-${geo.country}`).maximize().language}-${geo.country}`;
}

export async function redeDoPerfil(user: UserInfo) {
  const country = user.address_country ?? "";
  const region = user.address_region?.trim() ?? "";
  const { regioes }: { regioes: Record<string, string> } = camposEndereco(country);
  const { proxy } = await api.pushProxyEvomi({
    country,
    city: user.city?.trim() ?? "",
    region: Object.hasOwn(regioes, region) ? regioes[region] ?? region : region,
  });
  const geo = await api.testProxy(proxy);
  if (!geo.ok) throw new Error("O SOCKS5 da Evomi não respondeu.");
  return { proxy, timezone: geo.timezone ?? null, locale: idiomaDoProxy(geo), geoip: true, transparent_proxy: false };
}
