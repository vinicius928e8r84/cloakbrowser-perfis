import dadosPostais from "./dados-postais.json" with { type: "json" };

const estados = {
  AL: "Alabama", AK: "Alaska", AZ: "Arizona", AR: "Arkansas", CA: "California",
  CO: "Colorado", CT: "Connecticut", DE: "Delaware", DC: "District of Columbia",
  FL: "Florida", GA: "Georgia", HI: "Hawaii", ID: "Idaho", IL: "Illinois",
  IN: "Indiana", IA: "Iowa", KS: "Kansas", KY: "Kentucky", LA: "Louisiana",
  ME: "Maine", MD: "Maryland", MA: "Massachusetts", MI: "Michigan", MN: "Minnesota",
  MS: "Mississippi", MO: "Missouri", MT: "Montana", NE: "Nebraska", NV: "Nevada",
  NH: "New Hampshire", NJ: "New Jersey", NM: "New Mexico", NY: "New York",
  NC: "North Carolina", ND: "North Dakota", OH: "Ohio", OK: "Oklahoma", OR: "Oregon",
  PA: "Pennsylvania", RI: "Rhode Island", SC: "South Carolina", SD: "South Dakota",
  TN: "Tennessee", TX: "Texas", UT: "Utah", VT: "Vermont", VA: "Virginia",
  WA: "Washington", WV: "West Virginia", WI: "Wisconsin", WY: "Wyoming",
};

const enderecosComRegrasProprias = {
  BR: {
    regioes: {
      AC: "Acre", AL: "Alagoas", AP: "Amapá", AM: "Amazonas", BA: "Bahia",
      CE: "Ceará", DF: "Distrito Federal", ES: "Espírito Santo", GO: "Goiás",
      MA: "Maranhão", MT: "Mato Grosso", MS: "Mato Grosso do Sul", MG: "Minas Gerais",
      PA: "Pará", PB: "Paraíba", PR: "Paraná", PE: "Pernambuco", PI: "Piauí",
      RJ: "Rio de Janeiro", RN: "Rio Grande do Norte", RS: "Rio Grande do Sul",
      RO: "Rondônia", RR: "Roraima", SC: "Santa Catarina", SP: "São Paulo",
      SE: "Sergipe", TO: "Tocantins",
    },
  },
  CA: {
    regioes: {
      AB: "Alberta", BC: "British Columbia", MB: "Manitoba", NB: "New Brunswick",
      NL: "Newfoundland and Labrador", NT: "Northwest Territories", NS: "Nova Scotia",
      NU: "Nunavut", ON: "Ontario", PE: "Prince Edward Island", QC: "Quebec",
      SK: "Saskatchewan", YT: "Yukon",
    },
  },
  US: { regioes: estados },
};

type PaisComRegrasProprias = keyof typeof enderecosComRegrasProprias;

type DadosPostais = { formatos: string[]; codigoPostal: string; regioes: Record<string, string[]> };
const catalogo: Record<string, DadosPostais> = dadosPostais;
const nomesEmPortugues = new Intl.DisplayNames("pt-BR", { type: "region" });
const nomesEmIngles = new Intl.DisplayNames("en", { type: "region" });
const ordenarNomes = new Intl.Collator("en");

export const paisesEndereco = Object.keys(catalogo)
  .map((codigo) => ({ codigo, nome: nomesEmIngles.of(codigo) ?? codigo }))
  .sort((a, b) => ordenarNomes.compare(a.nome, b.nome));

export function paisEndereco(codigo: string | undefined) {
  return codigo && Object.hasOwn(catalogo, codigo) ? codigo : "US";
}

function temRegraPropria(pais: string): pais is PaisComRegrasProprias {
  return pais === "US" || pais === "BR" || pais === "CA";
}

export function camposEndereco(pais: string) {
  if (temRegraPropria(pais)) return enderecosComRegrasProprias[pais];
  const regioes = Object.fromEntries(Object.entries(catalogo[pais]?.regioes ?? {})
    .map(([codigo, [nome]]) => [codigo, nome ?? codigo]));
  return { regioes };
}

const complemento = "(?:(?:APT|APARTMENT|UNIT|STE|SUITE|BLDG|FL|RM)\\.?\\s+|#\\s*)[A-Z0-9-]+";
const inicioComplemento = new RegExp(`^(${complemento})\\s+(?=\\d)`, "i");
const fimComplemento = new RegExp(`\\s+(${complemento})$`, "i");
const ruaComCidade = new RegExp(
  `^(\\d+\\S*\\s+.+?\\s+(?:RD|ROAD|ST|STREET|AVE|AVENUE|DR|DRIVE|LN|LANE|BLVD|BOULEVARD|CT|COURT|WAY|PL|PLACE|CIR|CIRCLE|TER|TERRACE|PKWY|PARKWAY|HWY|HIGHWAY)\\.?(?:\\s+(?:NE|NW|SE|SW))?)(?:\\s+(${complemento}))?\\s+(.+)$`,
  "i",
);

const formatos = {
  US: { pais: /(?:[,\s]+)(?:USA|US|United States(?: of America)?)\.?$/i, final: /^(.*?)[\s,]+([A-Z]{2})[\s,]+(\d{5}(?:-\d{4})?)$/is },
  CA: { pais: /(?:[,\s]+)(?:Canada|Canadá|CA)\.?$/i, final: /^(.*?)[\s,]+([A-Z]{2})[\s,]+([A-Z]\d[A-Z]\s?\d[A-Z]\d)$/is },
  BR: { pais: /(?:[,\s]+)(?:Brasil|Brazil|BR)\.?$/i, final: /^(.*?)[\s,/-]+([A-Z]{2})[\s,–-]+(?:CEP[:\s]*)?(\d{5}-?\d{3})$/is },
};

function separarEnderecoRegional(texto: string, pais: PaisComRegrasProprias) {
  const formato = formatos[pais];
  const final = texto.trim().replace(formato.pais, "").match(formato.final);
  if (!final) return;
  const [, corpo = "", sigla = "", codigo = ""] = final;
  const address_region = sigla.toUpperCase();
  if (!Object.hasOwn(enderecosComRegrasProprias[pais].regioes, address_region)) return;
  const caracteres = codigo.replace(/[\s-]/g, "").toUpperCase();
  const postal_code = pais === "BR" ? `${caracteres.slice(0, 5)}-${caracteres.slice(5)}`
    : pais === "CA" ? `${caracteres.slice(0, 3)} ${caracteres.slice(3)}` : codigo;

  if (pais === "BR") {
    const partes = corpo.trim().split(/[,\r\n]+|\s+[–-]\s+/).map((parte) => parte.trim()).filter(Boolean);
    const city = partes.pop();
    const rua = partes.join(", ").match(/^(.+?\b\d+\p{L}?|.+?\bs\/n)(?:[\s,]+(.*))?$/iu);
    if (!city || !rua?.[1]) return;
    return { address: rua[1], address_complement: rua[2] ?? "", city, address_region, postal_code };
  }

  const partes = corpo.split(/[,\r\n]+/).map((parte) => parte.trim()).filter(Boolean);
  const normalizado = partes.join(" ").replace(/\s+/g, " ");
  const unidadeCanadense = pais === "CA" ? normalizado.match(/^([A-Z0-9]+)-(?=\d+\s)/i)?.[0] : undefined;
  const prefixo = unidadeCanadense?.slice(0, -1) ?? normalizado.match(inicioComplemento)?.[1] ?? "";
  if (partes.length > 1) {
    const city = partes.pop()!;
    const rua = partes.join(" ").replace(/\s+/g, " ").slice(unidadeCanadense?.length ?? 0).replace(inicioComplemento, "");
    const unidade = rua.match(fimComplemento)?.[1] ?? prefixo;
    const address = rua.replace(fimComplemento, "");
    if (/^\d+\S*\s+\S/.test(address) && /^\p{L}/u.test(city) && !fimComplemento.test(` ${city}`)) {
      return { address, address_complement: unidade, city, address_region, postal_code };
    }
  }

  const separado = normalizado.slice(unidadeCanadense?.length ?? 0).replace(inicioComplemento, "").match(ruaComCidade);
  if (!separado) return;
  const [, address = "", sufixo, city = ""] = separado;
  if (!/^\p{L}/u.test(city)) return;
  return { address, address_complement: prefixo || sufixo || "", city, address_region, postal_code };
}

const escapar = (texto: string) => texto.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

function separarEnderecoPostal(texto: string, pais: string) {
  const dados = catalogo[pais];
  if (!dados) return;
  const { formatos, codigoPostal: padraoPostal, regioes } = dados;
  const entradas = Object.entries(regioes);
  const aliases = new Map(entradas.flatMap(([codigo, nomes]) =>
    [...nomes, `${pais}-${codigo}`, ...(codigo.length > 1 ? [codigo] : [])]
      .map((nome) => [nome.toLocaleLowerCase(), codigo] as const)));
  const nomesDeRegioes = [...aliases.keys()].sort((a, b) => b.length - a.length).map(escapar).join("|");
  const linhas = texto.trim().split(/\r?\n/).map((linha) => linha.trim()).filter(Boolean);
  const paisColado = linhas.at(-1)?.toLocaleLowerCase();
  if (linhas.length > 1 && [nomesEmPortugues.of(pais), nomesEmIngles.of(pais), pais]
    .some((nome) => nome?.toLocaleLowerCase() === paisColado)) linhas.pop();

  const valores: Record<string, string> = {
    A: ".+?", C: "[^,\\n]+?", D: "[^,\\n]+?",
    S: nomesDeRegioes || "[^,\\n]+?",
    Z: padraoPostal || "[\\p{L}\\d][\\p{L}\\d -]*\\d[\\p{L}\\d]*",
  };
  for (const original of formatos.length ? formatos : ["%A%n%C"]) {
    const formato = original.split("%n").filter((linha) => /^.*%[ACDSZ]/.test(linha)).join("%n")
      .replace(/ *%X/g, "");
    // Also accept explicit separators when the pasted format omits a postal subdivision or district.
    const variantes = [formato, formato.replace(/%n%S(?=%n|$)/, ""), formato.replace(/%n%D(?=%n|$)/, "")];
    for (const variante of new Set(variantes)) {
      const padrao = variante.split(/(%[ACDSZn]|[ ,]+|〒)/).filter(Boolean).map((token, index, tokens) => {
        if (token === "%n") {
          // Um código postal reconhecível também pode separar os campos em uma linha.
          return padraoPostal && (tokens[index + 1] === "%Z" || tokens[index - 1] === "%Z")
            ? "[,\\s]+" : "(?:[ \\t]*[,\\n]+[ \\t]*)";
        }
        if (token === "〒") return "〒?";
        if (/^[ ,]+$/.test(token)) return "[,\\s]+";
        const campo = token.slice(1);
        if (token.startsWith("%") && valores[campo]) return `(?<${campo}>${campo === "Z" ? `(?:${valores[campo]})` : valores[campo]})`;
        return escapar(token);
      }).join("");
      let campos: Record<string, string> | undefined;
      try {
        campos = linhas.join("\n").match(new RegExp(`^${padrao}$`, "isu"))?.groups;
      } catch {
        continue;
      }
      if (!campos?.A || !(campos.C || campos.S || campos.Z)) continue;
      const [address, ...resto] = campos.A.trim().split(/\r?\n|,\s*/);
      if (!address) continue;
      return {
        address,
        address_complement: [...resto, campos.D].filter(Boolean).join(", "),
        city: campos.C?.trim() ?? "",
        address_region: campos.S ? aliases.get(campos.S.trim().toLocaleLowerCase()) ?? campos.S.trim() : "",
        postal_code: campos.Z?.trim() ?? "",
      };
    }
  }
}

export function separarEndereco(texto: string, pais: string) {
  return (temRegraPropria(pais) ? separarEnderecoRegional(texto, pais) : undefined) ??
    separarEnderecoPostal(texto, pais);
}
