import type { EstiloDeLoja, StoreGeneration } from "../lib/api";
import { resumoDoTema, temaAleatorio, temaPadrao, temasDaCombinacao } from "../lib/temasDaLoja";
import { OpcaoSeletorLoja, PainelSeletorLoja } from "./SeletorLoja";

interface Props {
  valor?: string;
  combinacao: Pick<StoreGeneration, "platform" | "category" | "format">;
  bloqueado?: boolean;
  onChange: (valor: string) => void;
  estilos?: EstiloDeLoja[];
  onAplicar?: (estilo: EstiloDeLoja) => void;
}

export function CampoTemaDaLoja({ valor, combinacao, bloqueado = false, onChange, estilos = [], onAplicar }: Props) {
  const temas = temasDaCombinacao(combinacao);
  const cadastrados = estilos.filter((estilo) => estilo.platform === combinacao.platform
    && estilo.category === combinacao.category && estilo.format === combinacao.format);
  const cadastrado = cadastrados.find((estilo) => estilo.id === valor);
  const selecionado = valor === temaAleatorio || temas.some((tema) => tema.id === valor) || cadastrado
    ? valor : temaPadrao;
  const escolher = (id: string, fechar: () => void) => {
    onChange(id);
    fechar();
  };

  return (
    <PainelSeletorLoja campo="Estilo da loja" resumo={cadastrado?.nome ?? resumoDoTema(valor, combinacao)}
      bloqueado={bloqueado} pesquisavel={false}>
      {(_, __, fechar) => (
        <>
          <OpcaoSeletorLoja nome="Padrão" selecionada={selecionado === temaPadrao}
            escolher={() => escolher(temaPadrao, fechar)} />
          <OpcaoSeletorLoja nome="Aleatório" selecionada={selecionado === temaAleatorio}
            escolher={() => escolher(temaAleatorio, fechar)} />
          {(temas.length > 0 || cadastrados.length > 0) && (
            <p className="mt-3 px-2 text-xs font-medium text-slate-400">Estilos cadastrados</p>
          )}
          {temas.map((tema) => (
            <OpcaoSeletorLoja key={tema.id} nome={tema.nome} selecionada={selecionado === tema.id}
              escolher={() => escolher(tema.id, fechar)} />
          ))}
          {cadastrados.map((estilo) => (
            <OpcaoSeletorLoja key={estilo.id} nome={estilo.nome} selecionada={selecionado === estilo.id}
              escolher={() => { onAplicar?.(estilo); fechar(); }} />
          ))}
          {temas.length === 0 && cadastrados.length === 0 && (
            <p className="p-2 text-sm">Nenhum estilo cadastrado para esta combinação.</p>
          )}
        </>
      )}
    </PainelSeletorLoja>
  );
}
