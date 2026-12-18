import { Menu, Square, SquareCheck } from "lucide-react";
import { useState } from "react";
import { MenuDeAcoes } from "./MenuDeAcoes";

const titulos = {
  ligar: "Ligar e desligar", selecionar: "Marcar e desmarcar", perfil: "Perfil", conexao: "Conexão",
  tag: "Tag", descricao: "Descrição", processo: "Processo", fixar: "Fixar",
};
type Campo = keyof typeof titulos;
const campos = Object.keys(titulos) as Campo[];
const chave = "clocap:perfis:ocultos";

function ler(): Campo[] {
  try {
    const dados = JSON.parse(localStorage.getItem(chave) ?? "[]");
    return Array.isArray(dados) ? campos.filter(c => dados.includes(c)) : [];
  } catch {
    return [];
  }
}

export function useColunasDosPerfis(lixeira: boolean, limparSelecao: () => void, avisar: (texto: string) => void) {
  const [ocultos, definir] = useState(ler);
  const visivel = (c: Campo) => !ocultos.includes(c);
  function alternar(c: Campo) {
    const novos = visivel(c) ? [...ocultos, c] : ocultos.filter(v => v !== c);
    if (c === "selecionar" && visivel(c)) limparSelecao();
    definir(novos);
    try { localStorage.setItem(chave, JSON.stringify(novos)); }
    catch { avisar("Não foi possível guardar a visualização dos perfis neste dispositivo."); }
  }
  const colunas = {
    ligar: !lixeira && visivel("ligar"), selecionar: visivel("selecionar"), perfil: visivel("perfil"),
    conexao: visivel("conexao"), tag: visivel("tag"), descricao: lixeira || visivel("descricao"),
    processo: !lixeira && visivel("processo"), fixar: !lixeira && visivel("fixar"),
  };
  const larguras = [
    colunas.selecionar && "16px",
    colunas.perfil ? "minmax(190px,1.55fr)" : colunas.ligar && "34px",
    colunas.conexao && "minmax(150px,1.2fr)", colunas.tag && "minmax(110px,1fr)",
    colunas.descricao && "minmax(120px,1.35fr)", colunas.processo && "minmax(110px,1fr)",
    lixeira ? "var(--largura-acoes,68px)" : colunas.fixar ? "68px" : "32px",
  ].filter(Boolean);
  const menu = <MenuDeAcoes rotulo="Personalizar colunas" icone={Menu} itens={campos
    .filter(c => !lixeira || ["selecionar", "perfil", "conexao", "tag"].includes(c))
    .map(c => ({ title: titulos[c], marcado: visivel(c), icon: visivel(c) ? SquareCheck : Square, action: () => alternar(c) }))} />;
  return { colunas, menu, larguras };
}

export type ColunasDosPerfis = ReturnType<typeof useColunasDosPerfis>["colunas"];
