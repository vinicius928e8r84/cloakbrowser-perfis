import { useEffect, useState } from "react";
import { Loader2 } from "lucide-react";
import { iaApi } from "../lib/iaApi";

export function ChaveDaIa({ label = "Chave da IA" }: { label?: string }) {
  const [guardada, setGuardada] = useState<boolean | null>(null);
  const [chave, setChave] = useState("");
  const [guardando, setGuardando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    iaApi
      .ler()
      .then((situacao) => setGuardada(situacao.chave_guardada))
      .catch(() => setGuardada(null));
  }, []);

  const guardar = async () => {
    setErro(null);
    setGuardando(true);
    try {
      setGuardada((await iaApi.guardarChave(chave)).chave_guardada);
      setChave("");
    } catch (err) {
      setErro(err instanceof Error ? err.message : "Não consegui guardar a chave da IA.");
    } finally {
      setGuardando(false);
    }
  };

  return (
    <section className="mb-6 space-y-2 border-b border-border pb-5">
      <h3 className="text-sm font-semibold">{label}</h3>
      <p className="text-xs text-gray-400">
        Cole a chave uma vez. Ela vai para a pasta do servidor e o outro Mac recebe sozinho. A IA lê o nome, as
        notas, as etiquetas e o nome e o título dos sites do histórico, e descobre os gostos e a cidade da pessoa
        antes de aquecer um perfil que ainda não tem gostos. Nunca vai senha, cookie, anexo nem endereço completo.
      </p>
      <p className="text-xs text-gray-300" role="status">
        {guardada === null ? "" : guardada ? "Chave guardada." : "Nenhuma chave guardada."}
      </p>
      <div className="flex items-center gap-2">
        <input
          type="password"
          autoComplete="off"
          spellCheck={false}
          aria-label={label}
          placeholder={guardada ? "Colar uma chave nova" : "Colar a chave"}
          value={chave}
          onChange={(e) => setChave(e.target.value)}
          className="input min-w-0 flex-1"
        />
        <button type="button" className="btn-secondary" disabled={guardando || chave.trim() === ""} onClick={guardar}>
          {guardando ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : "Guardar chave"}
        </button>
      </div>
      {erro && (
        <p role="alert" className="text-xs text-red-400">
          {erro}
        </p>
      )}
    </section>
  );
}
