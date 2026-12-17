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
  const temas = temasDaCombinacao(combinacao);
  const selecionado = valor === temaAleatorio || temas.some((tema) => tema.id === valor) ? valor : temaPadrao;
  const escolher = (id: string, fechar: () => void) => {
    onChange(id);
    fechar();
  };

  return (
    <PainelSeletorLoja campo="Estilo da loja" resumo={resumoDoTema(valor, combinacao)}
      bloqueado={bloqueado} pesquisavel={false}>
      {(_, __, fechar) => (
        <>
          <OpcaoSeletorLoja nome="Padrão" selecionada={selecionado === temaPadrao}
            escolher={() => escolher(temaPadrao, fechar)} />
          <OpcaoSeletorLoja nome="Aleatório" selecionada={selecionado === temaAleatorio}
            escolher={() => escolher(temaAleatorio, fechar)} />
          {temas.length > 0 && (
            <p className="mt-3 px-2 text-xs font-medium text-slate-400">Estilos cadastrados</p>
          )}
          {temas.map((tema) => (
            <OpcaoSeletorLoja key={tema.id} nome={tema.nome} selecionada={selecionado === tema.id}
              escolher={() => escolher(tema.id, fechar)} />
          ))}
          {temas.length === 0 && (
            <p className="p-2 text-sm">Nenhum estilo cadastrado para esta combinação.</p>
          )}
        </>
      )}
    </PainelSeletorLoja>
  );
}
