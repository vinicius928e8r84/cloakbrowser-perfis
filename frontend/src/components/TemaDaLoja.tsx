import { useId } from "react";
import type { StoreGeneration } from "../lib/api";
import { resumoDoTema, temaAleatorio, temaPadrao, temasDaCombinacao } from "../lib/temasDaLoja";
import { OpcaoSeletorLoja, PainelSeletorLoja } from "./SeletorLoja";

interface Props {
  valor?: string;
  combinacao: Pick<StoreGeneration, "platform" | "category" | "format">;
  bloqueado?: boolean;
  onChange: (valor: string) => void;
}

export function CampoTemaDaLoja({ valor, combinacao, bloqueado = false, onChange }: Props) {
  const nome = useId();
  const temas = temasDaCombinacao(combinacao);
  const selecionado = valor === temaPadrao || temas.some((tema) => tema.id === valor) ? valor : temaAleatorio;

  return (
    <PainelSeletorLoja campo="Tema da loja" resumo={resumoDoTema(valor, combinacao)}
      bloqueado={bloqueado} pesquisavel={false}>
      {(_, __, fechar) => (
        <>
          <fieldset aria-label="Tema da loja" className="space-y-2 p-2 text-sm text-slate-200">
            <label className="flex items-center gap-2">
              <input type="radio" className="accent-teal-300" name={nome}
                checked={selecionado === temaAleatorio} onChange={() => onChange(temaAleatorio)} />
              Aleatório
            </label>
            <label className="flex items-center gap-2">
              <input type="radio" className="accent-teal-300" name={nome}
                checked={selecionado === temaPadrao} onChange={() => onChange(temaPadrao)} />
              Padrão
            </label>
          </fieldset>
          {temas.length > 0 && (
            <p className="mt-3 px-2 text-xs font-medium text-slate-400">Temas cadastrados</p>
          )}
          {temas.map((tema) => (
            <OpcaoSeletorLoja key={tema.id} nome={tema.nome} selecionada={selecionado === tema.id}
              escolher={() => { onChange(tema.id); fechar(); }} />
          ))}
          {temas.length === 0 && (
            <p className="p-2 text-sm">Nenhum tema cadastrado para esta combinação.</p>
          )}
        </>
      )}
    </PainelSeletorLoja>
  );
}
