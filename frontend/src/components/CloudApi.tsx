import { useState } from "react";
import { BookOpen, Copy, KeyRound } from "lucide-react";
import { request } from "../lib/api";
import { tema } from "../lib/temaClocap";
import { ModalDoPainel } from "./ModalDoPainel";

export function CloudApi() {
  const [documentacao, setDocumentacao] = useState(false);
  const [gerando, setGerando] = useState(false);
  const [token, setToken] = useState("");
  const [erro, setErro] = useState("");
  const [copia, setCopia] = useState<"pendente" | "copiado" | "manual">("pendente");

  async function gerar() {
    setErro("");
    setCopia("pendente");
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
      setCopia("copiado");
    } catch {
      setCopia("manual");
    }
  }

  return <section className="bloco-painel" aria-labelledby="cloud-api-titulo">
    <h2 id="cloud-api-titulo">Cloud API</h2>
    <p className="mt-2 text-sm text-[#697180]">Consulte os perfis da sua conta por API. Gerar um token substitui o anterior.</p>
    <div className="mt-4 flex flex-wrap gap-2">
      <button type="button" className={tema.botaoSecundario} onClick={() => setDocumentacao(true)}><BookOpen size={16} />Ver documentação</button>
      <button type="button" className={tema.botaoPrimario} onClick={gerar} disabled={gerando}><KeyRound size={16} />{gerando ? "Gerando…" : "Gerar token API"}</button>
    </div>
    {erro && <p role="alert" className="mt-2 text-sm text-red-700">{erro}</p>}
    {documentacao && <ModalDoPainel title="Documentação da Cloud API" onClose={() => setDocumentacao(false)}>
      <div className="corpo-modal space-y-3 text-sm">
        <h3 className="font-semibold">Listar perfis</h3>
        <p>Envie uma requisição GET ao endereço abaixo com o token no cabeçalho de autenticação.</p>
        <code className="block break-all">{window.location.origin}/cloud-api/v1/perfis</code>
        <code className="block">Authorization: Bearer SEU_TOKEN</code>
        <p>A resposta é uma lista JSON com os campos <code>id</code> e <code>name</code> dos perfis ativos que você pode ver.</p>
      </div>
    </ModalDoPainel>}
    {token && <ModalDoPainel title="Token da Cloud API" onClose={() => setToken("")}>
      <div className="corpo-modal campos-modal">
        <label><span className="label">Token API</span><input className="input" type={copia === "manual" ? "text" : "password"} autoComplete="off" readOnly value={token} onFocus={e => e.currentTarget.select()} /></label>
        <p className="text-sm">Copie o token antes de fechar. Ele só é exibido uma vez.</p>
        <button type="button" className={tema.botaoSecundario} onClick={copiar}><Copy size={16} />Copiar token</button>
        {copia !== "pendente" && <p role="status">{copia === "copiado" ? "Token copiado." : "Selecione o token e copie manualmente."}</p>}
      </div>
    </ModalDoPainel>}
  </section>;
}
