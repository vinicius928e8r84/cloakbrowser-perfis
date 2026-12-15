import { useCallback, useEffect, useState } from "react";
import { caminhoDoCadastro, caminhoDoLogin, EntrarNaConta, observarTroca } from "./components/EntrarNaConta";
import { DocumentacaoCloud, caminhoDocumentacao } from "./components/DocumentacaoCloud";
import { AppContent } from "./AppContent";
import { PlanoDaConta } from "./lib/planoDaConta";
import { LoginPage } from "./components/LoginPage";
import { api, setOnUnauthorized } from "./lib/api";

type AuthState = "checking" | "required" | "conta" | "ok" | "error";

export default function App() {
  const [authState, setAuthState] = useState<AuthState>("checking");
  const [authRequired, setAuthRequired] = useState(false);

  const conferirAcesso = useCallback(() => {
    void api.authStatus()
      .then(({ auth_required, authenticated, conta_obrigatoria }) => {
        setAuthRequired(auth_required);
        setAuthState(auth_required && !authenticated ? "required" : conta_obrigatoria ? "conta" : "ok");
      })
      .catch((err) => {
        console.warn("[auth] status check failed:", err);
        setAuthState("error");
      });

  }, []);

  useEffect(observarTroca, []);
  useEffect(() => {
    setOnUnauthorized(conferirAcesso);
    conferirAcesso();
    return () => setOnUnauthorized(null);
  }, [conferirAcesso]);

  if (authState === "checking") {
    return (
      <div className="h-screen flex items-center justify-center">
        <div className="text-gray-500 text-sm">Carregando…</div>
      </div>
    );
  }

  if (authState === "error") {
    return (
      <div className="h-screen flex items-center justify-center bg-surface-0">
        <div className="text-center">
          <p className="text-red-400 text-sm mb-2">Não foi possível conectar ao servidor</p>
          <button
            onClick={() => {
              setAuthState("checking");
              conferirAcesso();
            }}
            className="text-xs text-gray-400 hover:text-gray-200 underline"
          >
            Tentar novamente
          </button>
        </div>
      </div>
    );
  }

  if (authState === "required") {
    return <LoginPage onSuccess={conferirAcesso} />;
  }

  if (window.location.pathname === caminhoDoCadastro) return <EntrarNaConta cadastro />;
  if (authState === "conta" || window.location.pathname === caminhoDoLogin) return <EntrarNaConta />;

  if (window.location.pathname === caminhoDocumentacao) return <DocumentacaoCloud />;

  return (
    <PlanoDaConta><AppContent
      authRequired={authRequired}
      onLogout={async () => {
        await api.logout();
        setAuthState("required");
      }}
    /></PlanoDaConta>
  );
}
