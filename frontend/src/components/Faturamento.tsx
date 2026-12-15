import { ArrowLeft, ArrowUpRight, Check, CreditCard, Layers, ShieldCheck, Sparkles } from "lucide-react";
import { usePlano, type Plano } from "../lib/planoDaConta";
import { tema } from "../lib/temaClocap";
import { GastosDeApis } from "./GastosDeApis";

const planos = {
  essencial: {
    nome: "Essencial", Icone: Layers, resumo: "Para organizar seus perfis e acompanhar a equipe",
    recursos: ["Até 25 perfis próprios", "Criação manual nas abas Perfil e Logins", "Perfis compartilhados fora da sua cota",
      "Tarefas e Metas da equipe", "Perfis pessoais para contas Essencial"],
    restricoes: ["Lojas e Membros indisponíveis", "Sem convites nem acesso à API própria"],
  },
  plus: {
    nome: "Plus", Icone: Sparkles, resumo: "Para coordenar grupos e operar lojas",
    recursos: ["Até 100 perfis próprios, incluindo os criados em grupos", "Até 5 pessoas nos seus grupos, incluindo sua conta e convites pendentes",
      "Até 50 conexões de loja", "Até 20 operações", "Criação manual e automática", "Gestão de perfis e tarefas nos grupos delegados"],
    restricoes: ["Sem acesso à API própria"],
  },
  pro: {
    nome: "Pro", Icone: ShieldCheck, resumo: "Para administrar todo o painel",
    recursos: ["Perfis, equipes e convites de membros sem limite", "Conexões de loja e operações sem limite",
      "Acesso a todos os módulos do painel", "Gestão de contas conforme a patente", "Acesso à API própria quando disponível"],
    restricoes: [],
  },
};

export function Faturamento({ comparar, abrir, voltar }: { comparar: boolean; abrir: () => void; voltar: () => void }) {
  const { plano, conta, admin, carregado } = usePlano();
  const mostrarPlanos = Boolean(carregado && !admin && comparar);
  return <section aria-labelledby="titulo-faturamento" className="space-y-5">
    <header>
      {mostrarPlanos && <button type="button" className={tema.botaoSecundario + " mb-4"} onClick={voltar}>
        <ArrowLeft size={16} /> Voltar para Faturamento
      </button>}
      <h2 id="titulo-faturamento" className="text-[23px] font-semibold tracking-tight">{mostrarPlanos ? "Planos" : "Faturamento"}</h2>
      <p className="mt-1 text-sm text-[#697180]">{mostrarPlanos ? "Compare os recursos e os limites de cada plano." : "Consulte seu plano e os gastos da sua conta."}</p>
    </header>

    {!mostrarPlanos ? <>
      <div className="bloco-painel">
        <div className="flex items-center gap-3">
          <span className="icone-tile" data-cor="2"><CreditCard size={20} /></span>
          <div>
            <p className="text-sm text-[#697180]">Plano atual</p>
            <p className="text-lg font-semibold">{carregado ? (admin ? "Admin" : planos[plano].nome) : "Carregando…"}</p>
            {carregado && !conta && <p className="text-sm text-[#697180]">Acesso local</p>}
          </div>
        </div>
        {carregado && !admin && <button type="button" className={tema.botaoPrimario + " mt-5"} onClick={abrir}><ArrowUpRight size={17} /> Fazer upgrade</button>}
      </div>
      <GastosDeApis />
    </> : <div className="grid items-stretch gap-4 lg:grid-cols-3">
      {(Object.keys(planos) as Plano[]).map(id => {
        const { nome, Icone, resumo, recursos, restricoes } = planos[id];
        return <article key={id} className={`bloco-painel flex min-w-0 flex-col gap-4 !p-5 ${id === plano && carregado ? "!border-[#0672ea]" : ""}`}>
          <header className="flex items-start gap-3">
            <span className="icone-tile" data-cor={id === "pro" ? 2 : id === "plus" ? 1 : 5}><Icone size={19} /></span>
            <div>
              <h3 className="!text-lg">{nome}</h3>
              <p className="text-sm text-[#697180]">{resumo}</p>
              {id === plano && carregado && <span className="text-xs font-medium text-[#0672ea]">Plano atual</span>}
            </div>
          </header>
          <ul className="space-y-3 border-t border-[#e4e7ed] pt-4 text-sm">
            {recursos.map(item => <li key={item} className="flex items-start gap-2"><Check aria-hidden="true" size={16} className="mt-0.5 shrink-0 text-[#08794c]" />{item}</li>)}
            {restricoes.map(item => <li key={item} className="text-[#697180]">{item}</li>)}
          </ul>
          <footer className="mt-auto border-t border-[#e4e7ed] pt-4">
            <button type="button" className={tema.botaoSecundario + " w-full cursor-not-allowed opacity-60"} disabled>Assinar<span className="sr-only"> {nome}</span></button>
            <p className="mt-2 text-center text-xs text-[#697180]">Assinatura indisponível no momento.</p>
          </footer>
        </article>;
      })}
    </div>}
  </section>;
}
