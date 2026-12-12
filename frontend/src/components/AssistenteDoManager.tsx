import { useState, type FormEvent } from "react";
import { request } from "../lib/api";
import { ModalDoPainel } from "./ModalDoPainel";

interface Mensagem {
  role: "user" | "assistant";
  content: string;
}

export function AssistenteDoManager({ onClose }: { onClose: () => void }) {
  const [aba, setAba] = useState<"respostas" | "imagem">("respostas");
  const [historico, setHistorico] = useState<Mensagem[]>([]);
  const [pergunta, setPergunta] = useState("");
  const [prompt, setPrompt] = useState("");
  const [imagem, setImagem] = useState("");
  const [modeloResposta, setModeloResposta] = useState("");
  const [modeloImagem, setModeloImagem] = useState("");
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState("");

  async function enviar(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const texto = (aba === "imagem" ? prompt : pergunta).trim();
    if (!texto || ocupado) return;
    setErro("");
    setOcupado(true);
    try {
      if (aba === "imagem") {
        const resultado = await request<{ imagem: string; modelo: string }>("/api/assistente/imagem", {
          method: "POST", body: JSON.stringify({ prompt: texto }),
        });
        setImagem(`data:image/png;base64,${resultado.imagem}`);
        setModeloImagem(resultado.modelo);
      } else {
        const mensagens: Mensagem[] = [...historico.slice(-20), { role: "user", content: texto }];
        const resultado = await request<{ texto: string; modelo: string }>("/api/assistente/respostas", {
          method: "POST", body: JSON.stringify({ mensagens }),
        });
        setHistorico([...mensagens, { role: "assistant", content: resultado.texto }]);
        setPergunta("");
        setModeloResposta(resultado.modelo);
      }
    } catch (error) {
      setErro(error instanceof Error ? error.message : "Não consegui completar o pedido.");
    } finally {
      setOcupado(false);
    }
  }

  return (
    <ModalDoPainel title="Assistente" wide onClose={onClose}>
      <div className="space-y-4 p-5">
        <div className="flex flex-wrap gap-2" aria-label="Funções do assistente">
          <button type="button" className="btn-secondary" aria-pressed={aba === "respostas"} disabled={ocupado}
            onClick={() => { setAba("respostas"); setErro(""); }}>Conversa</button>
          <button type="button" className="btn-secondary" aria-pressed={aba === "imagem"} disabled={ocupado}
            onClick={() => { setAba("imagem"); setErro(""); }}>Gerar imagem</button>
        </div>
        {aba === "respostas" && historico.length > 0 && (
          <div className="space-y-3" role="log" aria-label="Conversa">
            {historico.map((mensagem, index) => (
              <div key={index} className="rounded border border-border p-3 text-sm">
                <p className="font-medium">{mensagem.role === "user" ? "Você" : "Assistente"}</p>
                <p className="whitespace-pre-wrap break-words">{mensagem.content}</p>
              </div>
            ))}
            <p className="text-xs text-gray-400">Último modelo usado · {modeloResposta}</p>
          </div>
        )}
        {aba === "imagem" && imagem && (
          <figure className="space-y-2">
            <img src={imagem} alt="Imagem gerada" className="max-h-[50dvh] rounded object-contain" />
            <figcaption className="text-xs text-gray-400">Modelo usado · {modeloImagem}</figcaption>
            <a className="btn-secondary inline-block" href={imagem} download="multilogin-imagem.png">Baixar PNG</a>
          </figure>
        )}
        <form className="space-y-3" onSubmit={enviar}>
          {aba === "imagem" ? (
            <label className="label">Descrição da imagem
              <textarea className="input mt-1" rows={3} maxLength={4000} required value={prompt} disabled={ocupado}
                onChange={(e) => setPrompt(e.target.value)} />
            </label>
          ) : (
            <label className="label">Mensagem
              <textarea className="input mt-1" rows={3} maxLength={4000} required value={pergunta} disabled={ocupado}
                onChange={(e) => setPergunta(e.target.value)} />
            </label>
          )}
          {erro && <p role="alert" className="text-sm text-red-400">{erro}</p>}
          <button type="submit" className="btn-primary" disabled={ocupado}>
            {ocupado ? "Aguardando modelo…" : aba === "imagem" ? "Gerar" : "Enviar"}
          </button>
        </form>
      </div>
    </ModalDoPainel>
  );
}
