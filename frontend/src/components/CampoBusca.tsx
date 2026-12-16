import { Search, X } from "lucide-react";
import { useEffect, useId, useRef, type KeyboardEventHandler, type RefObject } from "react";
import { tema } from "../lib/temaClocap";

interface Props {
  rotulo: string;
  valor: string;
  alterar: (texto: string) => void;
  dica?: string;
  className?: string;
  atalho?: boolean;
  ref?: RefObject<HTMLInputElement | null>;
  onKeyDown?: KeyboardEventHandler<HTMLInputElement>;
}

export function CampoBusca({ rotulo, valor, alterar, dica = rotulo, className = "", atalho, ref, onKeyDown }: Props) {
  const id = useId();
  const interno = useRef<HTMLInputElement>(null);
  const campo = ref ?? interno;

  useEffect(() => {
    if (!atalho) return;
    function focar(evento: KeyboardEvent) {
      if (evento.defaultPrevented || evento.isComposing || !(evento.metaKey || evento.ctrlKey)
        || evento.key.toLowerCase() !== "f" || !campo.current?.offsetWidth
        || document.querySelector('dialog[open], [role="dialog"][aria-modal="true"]')) return;
      evento.preventDefault();
      campo.current.focus();
      campo.current.select();
    }
    document.addEventListener("keydown", focar);
    return () => document.removeEventListener("keydown", focar);
  }, [atalho, campo]);

  function limpar() {
    campo.current?.focus({ preventScroll: true });
    alterar("");
  }

  return <div className={`busca-painel ui-busca ${className}`} onKeyDown={evento => {
    if (evento.key !== "Escape" || !valor || evento.defaultPrevented || evento.nativeEvent.isComposing) return;
    evento.preventDefault();
    evento.stopPropagation();
    limpar();
  }}>
    <label>
      <Search size={16} aria-hidden="true" />
      <input ref={campo} id={id} type="search" aria-label={rotulo} placeholder={dica}
        aria-keyshortcuts={atalho ? "Meta+F Control+F" : undefined} autoComplete="off"
        value={valor} onChange={evento => alterar(evento.target.value)} onKeyDown={onKeyDown} />
      {atalho && !valor && <kbd className="atalho-busca" aria-hidden="true">
        {/Mac|iPad|iPhone/.test(navigator.platform) ? "⌘ F" : "Ctrl F"}
      </kbd>}
    </label>
    {valor && <button type="button" className={tema.botaoIcone} aria-label="Limpar busca"
      aria-description={rotulo} aria-controls={id} title="Limpar busca"
      onMouseDown={evento => evento.preventDefault()} onClick={limpar}>
      <X size={15} aria-hidden="true" />
    </button>}
  </div>;
}
