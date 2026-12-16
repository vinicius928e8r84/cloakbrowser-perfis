import { ShieldCheck } from "lucide-react";
import { volume, type Conta, type Painel } from "./api";

const nomes = { pro: "Usuário Pro", plus: "Usuário Plus", essencial: "Usuário Essencial" };

export function rotulo(conta: Conta) {
  return nomes[conta.plano.nome];
}

export function Assinatura({ conta, painel }: { conta: Conta; painel: Painel }) {
  const total = painel.perfis.filter(p => p.meu).length;
  const validade = conta.ate ? conta.ate.split("-").reverse().join("/") : "Sem vencimento";
  return <section className="caixa">
    <div className="par"><span className="tile azul"><ShieldCheck/></span><h2>{rotulo(conta)}</h2></div>
    <div className="linha divisao">Perfis próprios <strong>{total} de {painel.plano.perfis ?? "ilimitados"}</strong></div>
    <div className="linha divisao">Armazenamento <strong>{volume(painel.uso)} de {volume(painel.cota)}</strong></div>
    <div className="linha divisao">Validade <strong>{validade}</strong></div>
  </section>;
}
