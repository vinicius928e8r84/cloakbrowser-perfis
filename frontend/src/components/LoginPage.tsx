import { useState, type FormEvent } from "react";
import { api } from "../lib/api";

interface LoginPageProps {
  onSuccess: () => void;
}

export function LoginPage({ onSuccess }: LoginPageProps) {
  const [token, setToken] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      await api.login(token);
      onSuccess();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Falha ao entrar");
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="acesso-clocap min-h-dvh grid place-items-center bg-[#f6f7fa] p-4">
      <section className="w-full max-w-[420px] rounded-[20px] border border-border bg-white text-[#191d26] shadow-sm">
        <header className="flex flex-col items-center">
          <img src="/clocap.svg" alt="" width="44" height="44" className="mb-3" />
          <h1 className="text-center font-semibold">
            Entrar no Clocap
          </h1>
          <p className="text-sm text-[#717885] mt-1">Digite seu token de acesso</p>
        </header>
        <form onSubmit={handleSubmit}>
          <div className="corpo-modal campos-modal">
            <input
              type="password"
              className="input"
              aria-label="Token de acesso" placeholder="Token de acesso"
              value={token}
              onChange={(e) => setToken(e.target.value)}
              autoFocus
            />
            {error && <p role="alert" className="text-red-400 text-xs">{error}</p>}
          </div>
          <footer className="rodape-modal">
            <button type="submit" disabled={loading || !token} className="btn-primary disabled:opacity-50">
              {loading ? "Autenticando…" : "Entrar"}
            </button>
          </footer>
        </form>
      </section>
    </main>
  );
}
