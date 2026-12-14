import { Check, Star } from "lucide-react";
import { idiomasLoja } from "../lib/catalogoLoja";
import { OpcoesSeletorLoja, PainelSeletorLoja } from "./SeletorLoja";

const favorito = "pt-BR";
const nomeFavorito = "Português (Brasil)";
const variantes = ["en-US", "en-GB", "en-CA", "en-AU", "es-ES", "es-MX", "es-419", "fr-CA", "pt-PT", "zh-Hans", "zh-Hant"];
const nomes = new Intl.DisplayNames("pt-BR", { type: "language" });

function nomeIdioma(codigo: string) {
  if (codigo === favorito) return nomeFavorito;
  try {
    return nomes.of(codigo) ?? codigo;
  } catch {
    return codigo;
  }
}

const lista = [...idiomasLoja, ...variantes.map((codigo) => [codigo, nomeIdioma(codigo)] as const)]
  .filter(([codigo]) => codigo !== favorito)
  .sort((a, b) => a[1].localeCompare(b[1], "pt-BR"));

const codigos = new Set(lista.map(([codigo]) => codigo));

function codigoDaBusca(busca: string) {
  try {
    const [codigo] = Intl.getCanonicalLocales(busca.trim().replaceAll("_", "-"));
    return codigo && (codigos.has(new Intl.Locale(codigo).language) || codigo === favorito) ? codigo : undefined;
  } catch {
    return undefined;
  }
}

export function IdiomaDoNavegador({ valor, detectado, bloqueado, onChange }: {
  valor: string | null;
  detectado: string | null;
  bloqueado: boolean;
  onChange: (codigo: string | null) => void;
}) {
  const automatico = detectado ? `Automático · ${nomeIdioma(detectado)} (${detectado})` : "Automático (pelo IP)";
  const escolhido = valor ? `${nomeIdioma(valor)} (${valor})` : automatico;
  return (
    <PainelSeletorLoja campo="Idioma do navegador" resumo={escolhido} bloqueado={bloqueado}
      dica="Pesquisar idioma ou código, como en-US">
      {(coincide, filtrando, fechar, busca) => {
        const escolher = (codigo: string | null) => { onChange(codigo); fechar(); };
        const codigo = codigoDaBusca(busca);
        const opcoes = valor && valor !== favorito && !codigos.has(valor)
          ? [[valor, nomeIdioma(valor)] as const, ...lista]
          : lista;
        const varianteNova = codigo && codigo !== favorito && !opcoes.some(([id]) => id === codigo) ? codigo : null;
        return (
          <>
            <button type="button" className="flex w-full items-center justify-between gap-2 rounded-md px-2 py-1.5 text-left hover:bg-slate-800 aria-pressed:bg-teal-950 aria-pressed:text-teal-200"
              aria-pressed={valor === favorito} onClick={() => escolher(favorito)}>
              <span className="flex items-center gap-2"><Star size={15} aria-hidden="true" className="text-amber-300" /> {nomeFavorito} (pt-BR)</span>
              {valor === favorito && <Check size={15} aria-hidden="true" />}
            </button>
            {(!filtrando || coincide("Automático", automatico)) && (
              <button type="button" className="flex w-full items-center justify-between gap-2 rounded-md px-2 py-1.5 text-left hover:bg-slate-800 aria-pressed:bg-teal-950 aria-pressed:text-teal-200"
                aria-pressed={!valor} onClick={() => escolher(null)}>
                {automatico}
                {!valor && <Check size={15} aria-hidden="true" />}
              </button>
            )}
            {varianteNova && (
              <button type="button" className="w-full rounded-md px-2 py-1.5 text-left hover:bg-slate-800"
                onClick={() => escolher(varianteNova)}>{nomeIdioma(varianteNova)} ({varianteNova})</button>
            )}
            {(!varianteNova || opcoes.some(([id, nome]) => coincide(id, nome))) && (
              <OpcoesSeletorLoja key={busca} lista={opcoes} valor={valor ?? ""} coincide={coincide} onChange={escolher} />
            )}
          </>
        );
      }}
    </PainelSeletorLoja>
  );
}
