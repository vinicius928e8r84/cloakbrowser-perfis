import { KeyRound, Loader2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { api, type PreparacaoShopify, type UserInfo } from "../lib/api";
import { ModalDoPainel } from "./ModalDoPainel";

export function AvisoTokenLoja({ mensagem, perfil, logins, fechar, abrirLogins, aoAtualizar }: {
  mensagem: string;
  perfil?: string;
  logins: UserInfo["logins"];
  fechar: () => void;
  abrirLogins: (aplicativo: boolean) => void;
  aoAtualizar?: () => void | Promise<void>;
}) {
  const [status, setStatus] = useState<PreparacaoShopify | null>(null);
  const [iniciando, setIniciando] = useState(false);
  const [erro, setErro] = useState("");
  const atualizado = useRef(false);
  const atualizar = useRef(aoAtualizar);
  atualizar.current = aoAtualizar;
  const temOutlook = Boolean(perfil && logins?.outlook?.email?.trim() && logins?.outlook?.password);

  useEffect(() => {
    if (!perfil) return;
    let vivo = true;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const consultar = async () => {
      try {
        const resposta = await api.statusPreparacaoShopify(perfil);
        if (!vivo) return;
        setStatus(resposta);
        if (resposta.etapa === "ready" && !atualizado.current) {
          atualizado.current = true;
          void atualizar.current?.();
        }
      } catch {
        if (vivo) timer = setTimeout(consultar, 4000);
      }
    };
    void consultar();
    return () => { vivo = false; clearTimeout(timer); };
  }, [perfil]);

  useEffect(() => {
    if (!perfil || status?.etapa !== "running") return;
    const timer = setInterval(async () => {
      try {
        const resposta = await api.statusPreparacaoShopify(perfil);
        setStatus(resposta);
        if (resposta.etapa === "ready" && !atualizado.current) {
          atualizado.current = true;
          void atualizar.current?.();
        }
      } catch { /* a próxima consulta tenta de novo */ }
    }, 2000);
    return () => clearInterval(timer);
  }, [perfil, status?.etapa]);

  async function iniciar() {
    if (!perfil || iniciando) return;
    setIniciando(true);
    setErro("");
    try {
      setStatus(await api.iniciarPreparacaoShopify(perfil));
    } catch (falha) {
      setErro(falha instanceof Error ? falha.message : "Não consegui iniciar a preparação automática.");
    } finally {
      setIniciando(false);
    }
  }

  const rodando = status?.etapa === "running";
  const pronto = status?.etapa === "ready";
  const falhou = status?.etapa === "error";
  const titulo = rodando ? (status?.mensagem || "Preparando a conta Shopify…")
    : pronto ? "Aplicativo Loja online configurado."
      : falhou ? "A preparação automática parou." : mensagem;
  return <ModalDoPainel title="Token da Loja online" onClose={fechar}>
    <div className="space-y-4 p-5 text-sm">
      <p role="status">{titulo}</p>
      {!rodando && !pronto && !falhou && <>
        <p>Escolha como preparar as credenciais do aplicativo Loja online.</p>
        {perfil ? <p>O modo automático entra no perfil, usa o Outlook cadastrado, cria a conta Shopify, confirma o e-mail, ativa o 2FA e cria e instala o aplicativo. Se aparecer captcha ou verificação, resolva na janela do perfil.</p>
          : <p>Salve este perfil primeiro para poder gerar automaticamente.</p>}
      </>}
      {rodando && <p className="flex items-center gap-2 text-slate-300">
        <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
        Trabalhando no navegador do perfil. Se aparecer captcha ou verificação, resolva na janela. Você pode fechar este aviso; a preparação continua.
      </p>}
      {pronto && <p>A conta Shopify (domínio <strong>{status?.dominio}</strong>) e o aplicativo Loja online estão prontos. As credenciais foram salvas no perfil. Feche e clique em Gerar loja novamente.</p>}
      {falhou && <p role="alert" className="text-red-400">{status?.erro || "Não consegui concluir a preparação automática."}</p>}
      {falhou && status?.manual && <p>Resolva a pendência na janela do perfil e tente novamente, ou configure manualmente.</p>}
      {erro && <p role="alert" className="text-red-400">{erro}</p>}
      {!temOutlook && !rodando && !pronto && <p role="status">Cadastre o e-mail e a senha do Outlook para gerar automaticamente.</p>}
      {pronto ? (
        <div className="flex flex-wrap gap-2">
          <button type="button" className="btn-primary" onClick={fechar}>Fechar</button>
        </div>
      ) : (
        <div className="flex flex-wrap gap-2">
          {!rodando && (
            <button type="button" className="btn-primary inline-flex items-center gap-2"
              disabled={!temOutlook || iniciando} onClick={() => void iniciar()}>
              {iniciando ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : <KeyRound size={16} />}
              {falhou ? "Tentar novamente" : "Gerar automaticamente"}
            </button>
          )}
          <button type="button" className="btn-secondary" onClick={() => abrirLogins(true)}>Configurar manualmente</button>
        </div>
      )}
    </div>
  </ModalDoPainel>;
}
