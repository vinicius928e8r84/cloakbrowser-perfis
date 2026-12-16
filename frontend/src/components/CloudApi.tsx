import { useId, useState } from "react";
import { BotaoDeCopia, BotaoDeVisibilidade } from "./AcoesDoCampo";
import { BarraComAcoes } from "./CampoComAcoes";
import { useAvisoDeCopia } from "../hooks/useAvisoDeCopia";
import { request } from "../lib/api";
import { tema } from "../lib/temaClocap";
import { ModalDoPainel } from "./ModalDoPainel";

import { caminhoDocumentacao } from "./DocumentacaoCloud";

export function CloudApi() {
  const [gerando, setGerando] = useState(false);
  const [token, setToken] = useState("");
  const [erro, setErro] = useState("");
  const id = useId();
  const [visivel, setVisivel] = useState(false);
  const [copia, setCopia] = useAvisoDeCopia<"pendente" | "copiado" | "manual">("pendente");

  async function gerar() {
    setErro("");
    setCopia("pendente");
    setVisivel(false);
    setGerando(true);
    try {
      const resposta = await request<{ token: string }>("/api/publica/token", { method: "POST" });
      setToken(resposta.token);
    } catch (e) {
      setErro(e instanceof Error ? e.message : "Não foi possível gerar o token.");
    } finally {
      setGerando(false);
    }
  }

  async function copiar() {
    try {
      await navigator.clipboard.writeText(token);
      setCopia("copiado", true);
    } catch {
      setCopia("manual");
      setVisivel(true);
    }
  }

  return <section className="bloco-painel" aria-labelledby="cloud-api-titulo">
    <h2 id="cloud-api-titulo">Cloud API</h2>
    <p className="mt-2 text-sm text-[#697180]">O token permite gerenciar perfis e grupos, mover perfis, conceder acesso, editar cadastros e anexos, restaurar e excluir definitivamente perfis da Lixeira. Gerar um token substitui o anterior.</p>
    <div className="mt-4 flex flex-wrap gap-2">
      <a className={tema.botaoSecundario} href={caminhoDocumentacao}>Ver documentação</a>
      <button type="button" className={tema.botaoPrimario} onClick={gerar} disabled={gerando}>{gerando ? "Gerando…" : "Gerar token API"}</button>
    </div>
    {erro && <p role="alert" className="mt-2 text-sm text-red-700">{erro}</p>}
    {token && <ModalDoPainel title="Token da Cloud API" onClose={() => setToken("")}>
      <div className="corpo-modal campos-modal">
        <div>
          <label htmlFor={id} className="label">Token API</label>
          <BarraComAcoes protegido acoes={<>
            <BotaoDeVisibilidade campo={id} rotulo="Token API" visivel={visivel} onClick={() => setVisivel(!visivel)} />
            <BotaoDeCopia rotulo="Copiar token" copiado={copia === "copiado"} onClick={copiar} />
          </>}>
            <input id={id} className="input" type={visivel ? "text" : "password"} autoComplete="off"
              readOnly value={token} onFocus={e => e.currentTarget.select()} />
          </BarraComAcoes>
        </div>
        <p className="text-sm">Copie o token antes de fechar. Ele só é exibido uma vez.</p>
        {copia !== "pendente" && <p role="status">{copia === "copiado" ? "Token copiado." : "Selecione o token e copie manualmente."}</p>}
      </div>
    </ModalDoPainel>}
  </section>;
}
