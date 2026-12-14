import { useEffect, useState } from "react";
import { crmApi } from "../lib/crmApi";

interface Conta {
  id?: string;
  senhaTemporaria?: boolean;
  nome: string;
  papel: string;
}

export function useResumoDoPainel(editandoTarefas: boolean, editandoPessoas: boolean) {
  const [conta, setConta] = useState<Conta>({ nome: "Acesso local", papel: "admin" });
  const [contaCarregada, setContaCarregada] = useState(false);
  const [abertas, setAbertas] = useState<number>();

  useEffect(() => {
    let ativo = true;
    crmApi.sessao().then(({ pessoa }) => {
      if (!ativo || !pessoa?.nome) return;
      setConta({
        id: pessoa.virtual ? undefined : pessoa.id,
        nome: pessoa.nome,
        senhaTemporaria: pessoa.deve_trocar_senha,
        papel: pessoa.papel,
      });
    }).catch(() => {}).finally(() => { if (ativo) setContaCarregada(true); });
    return () => { ativo = false; };
  }, [editandoPessoas]);

  useEffect(() => {
    if (editandoTarefas) return;
    let ativo = true;
    crmApi.listarTarefas().then(({ itens }) => {
      if (ativo) setAbertas(itens.filter(t => t.estado !== "feito" && t.estado !== "cancelada").length);
    }).catch(() => {});
    return () => { ativo = false; };
  }, [editandoTarefas]);

  return { conta, contaCarregada, abertas, setAbertas };
}
