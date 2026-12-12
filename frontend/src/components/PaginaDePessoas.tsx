import { GestaoDeUsuarios } from "./GestaoDeUsuarios";
import { GestaoDeGrupos } from "./GestaoDeGrupos";
import { ModalDoPainel } from "./ModalDoPainel";
import { useCallback, useEffect, useState } from "react";
import { Pencil, Search, UserPlus, Users } from "lucide-react";
import { crmApi, type PessoaDoCrm } from "../lib/crmApi";
import { FormularioDePessoa } from "./FormularioDePessoa";
import { coresDaEtiqueta, iniciais, tema } from "../lib/temaClocap";

export function PaginaDePessoas() {
  const [pessoas, setPessoas] = useState<PessoaDoCrm[]>([]);
  const [membros, setMembros] = useState(false);
  const [busca, setBusca] = useState("");
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState("");
  const [formulario, setFormulario] = useState<{ pessoa: PessoaDoCrm | null } | null>(null);

  const carregar = useCallback(async () => {
    setErro("");
    try {
      const { itens } = await crmApi.listarPessoas();
      setPessoas(itens);
    } catch (falha) {
      setErro(falha instanceof Error ? falha.message : "Não consegui carregar as pessoas.");
    } finally {
      setCarregando(false);
    }
  }, []);

  useEffect(() => { void carregar(); }, [carregar]);

  const termo = busca.trim().toLocaleLowerCase("pt-BR");
  const lista = pessoas.filter((pessoa) =>
    !termo || [pessoa.nome, pessoa.email, pessoa.papel, pessoa.papel === "operador" ? "Membro" : "", ...pessoa.equipes.map((equipe) => equipe.nome)]
      .some((valor) => valor?.toLocaleLowerCase("pt-BR").includes(termo)));

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-3">
        <div className="flex items-center gap-3">
          <h1 className="text-[31px] font-semibold leading-tight tracking-tight text-[#191d26]">Pessoas</h1>
          <span className="rounded-[8px] bg-[#f1f3f6] px-2.5 py-1 text-sm font-medium text-[#697282]">{pessoas.length}</span>
        </div>
        <div className="ml-auto flex flex-wrap items-center gap-2">
          <button type="button" className={tema.botaoSecundario} onClick={() => setMembros(true)}>
            <Users size={17} aria-hidden="true" /> Membros por grupo
          </button>
          <button type="button" className={tema.botaoPrimario} onClick={() => setFormulario({ pessoa: null })}>
            <UserPlus size={17} aria-hidden="true" /> Cadastrar pessoa
          </button>
        </div>
      </div>

      <section className={`${tema.cartao} p-5`}>
        <div className="flex flex-wrap items-center gap-3">
          <h2 className="text-[16px] font-semibold text-[#191d26]">Equipe</h2>
          <label className="ml-auto flex h-[38px] w-[252px] items-center gap-2 rounded-[10px] border border-[#e4e7ed] bg-white px-3 text-[#818895] focus-within:border-[#0672ea]">
            <Search size={17} aria-hidden="true" />
            <input
              type="search"
              aria-label="Pesquisar pessoas"
              placeholder="Buscar pessoas"
              className="h-full w-full bg-transparent text-[13px] text-[#191d26] outline-none placeholder:text-[#818895]"
              value={busca}
              onChange={(evento) => setBusca(evento.target.value)}
            />
          </label>
        </div>

        {erro && <p role="alert" className="mt-3 text-[13px] text-[#bf3854]">{erro}</p>}

        {carregando ? (
          <p className="mt-4 text-[13px] text-[#717885]">Carregando pessoas…</p>
        ) : lista.length === 0 ? (
          <div className="mt-6 flex flex-col items-center gap-2 py-10 text-center">
            <Users size={24} aria-hidden="true" className="text-[#0672ea]" />
            <p className="text-sm font-semibold text-[#191d26]">{termo ? "Nenhuma pessoa encontrada" : "Ninguém cadastrado ainda"}</p>
            <p className="text-[13px] text-[#717885]">{termo ? "Tente outro nome, e-mail ou equipe." : "Cadastre a primeira pessoa da equipe."}</p>
          </div>
        ) : (
          <ul className="mt-3 divide-y divide-[#ebedf1]">
            {lista.map((pessoa) => {
              const equipe = pessoa.equipes[0]?.nome;
              const cor = coresDaEtiqueta(equipe ?? pessoa.papel);
              return (
                <li key={pessoa.id} className="flex flex-wrap items-center gap-3 py-3">
                  <span className="grid size-[34px] shrink-0 place-items-center rounded-full text-[12px] font-semibold" style={{ background: cor.fundo, color: cor.texto }}>
                    {iniciais(pessoa.nome)}
                  </span>
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-[#191d26]">{pessoa.nome}</p>
                    <p className="truncate text-[13px] text-[#717885]">{pessoa.papel === "admin" ? "Administrador" : pessoa.papel === "operador" ? "Membro" : pessoa.papel}</p>
                  </div>
                  {equipe && (
                    <span className="ml-auto rounded-[6px] px-2 py-1 text-[12px] font-medium" style={{ background: cor.fundo, color: cor.texto }}>{equipe}</span>
                  )}
                  <button type="button" className={tema.botaoIcone} aria-label={"Editar " + pessoa.nome} onClick={() => setFormulario({ pessoa })}>
                    <Pencil size={15} />
                  </button>
                  <span className={`text-[12px] ${pessoa.ativo ? "text-[#148654]" : "text-[#bf3854]"}`}>{pessoa.ativo ? "Ativo" : "Inativo"}</span>
                </li>
              );
            })}
          </ul>
        )}
      </section>

      {membros && (
        <ModalDoPainel title="Membros por grupo" onClose={() => setMembros(false)} wide>
          <div className="grid gap-5 p-5">
            <p className="text-sm text-[#626c7a]">As associações de grupos ficam neste navegador.</p>
            <GestaoDeGrupos pessoas={pessoas} />
            <GestaoDeUsuarios />
          </div>
        </ModalDoPainel>
      )}
      {formulario && (
        <FormularioDePessoa pessoa={formulario.pessoa} onFechar={() => setFormulario(null)} onSalvo={() => { setFormulario(null); void carregar(); }} />
      )}
    </div>
  );
}
