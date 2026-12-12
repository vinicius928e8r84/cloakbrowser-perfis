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
    <div className="min-h-dvh flex items-center justify-center bg-[#f6f7fa] p-4">
      <div className="w-full max-w-sm rounded-[20px] border border-border bg-white p-8 shadow-sm">
        <div className="flex flex-col items-center mb-6">
          <img src="/clocap.svg" alt="" width="44" height="44" className="mb-3" />
          <h1 className="text-lg font-semibold text-gray-100">
            Clocap Browser
          </h1>
          <p className="text-xs text-gray-500 mt-1">Digite seu token de acesso</p>
        </div>
        <form onSubmit={handleSubmit}>
          <input
            type="password"
            className="input mb-3"
            aria-label="Token de acesso" placeholder="Token de acesso"
            value={token}
            onChange={(e) => setToken(e.target.value)}
            autoFocus
          />
          {error && <p className="text-red-400 text-xs mb-3">{error}</p>}
          <button
            type="submit"
            disabled={loading || !token}
            className="btn-primary w-full disabled:opacity-50"
          >
            {loading ? "Autenticando…" : "Entrar"}
          </button>
        </form>
      </div>
    </div>
  );
}
