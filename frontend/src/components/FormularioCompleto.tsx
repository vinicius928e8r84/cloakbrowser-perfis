import { X } from "lucide-react";
import { useState, type ComponentProps } from "react";
import type { EditorDePerfil } from "../lib/perfilEmEdicao";
import { tema } from "../lib/temaClocap";
import { ProfileForm } from "./ProfileForm";
import { AvisoSoLeitura } from "./EstadoDoCatalogo";

type Props = Pick<EditorDePerfil, "profile" | "erro" | "systemStatus" | "aba" | "onVerSessao" | "onFechar" | "salvando"> &
  Pick<ComponentProps<typeof ProfileForm>, "onSave" | "groupFields" | "availableTags" | "grupo" | "cronograma">;

export function FormularioCompleto({ profile, erro, systemStatus, aba, onFechar, salvando, ...campos }: Props) {
  const [actions, setActions] = useState<HTMLDivElement | null>(null);
  const titulo = profile ? "Perfil" : "Novo perfil";
  return (
    <section aria-label={titulo} className="editor-perfil mx-auto max-w-[1280px] px-9 pb-10">
      <header className="sticky top-0 z-10 flex flex-wrap items-center gap-3 bg-white py-5">
        <div className="titulo-editor">
          <h1 className="text-[30px] font-semibold tracking-tight">{titulo}</h1>
          {profile && <span title={profile.name} className="truncate">{profile.name}</span>}
        </div>
        <div className="ml-auto flex items-center gap-2">
          <div ref={setActions} className="flex items-center gap-2" />
          <button type="button" className={tema.botaoIcone} disabled={salvando} onClick={onFechar} aria-label="Cancelar"><X size={16} /></button>
        </div>
      </header>
      {erro && <p role="alert" className="mb-3 text-sm text-red-400">{erro}</p>}
      {profile && <AvisoSoLeitura profile={profile} />}
      <fieldset disabled={Boolean(profile?.trava)} className="min-w-0">
        <ProfileForm
          profile={profile}
          abrirLoja={aba === "Loja" || aba === "Produtos" || typeof aba === "object"}
          abrirProdutos={aba === "Produtos"}
          rascunhoLoja={typeof aba === "object" ? aba.loja : undefined}
          abrirArquivos={aba === "Arquivos"}
          headerActions={actions}
          hostOs={systemStatus?.host_os ?? null}
          viewerMode={systemStatus?.viewer_mode ?? null}
          onCancel={onFechar}
          {...campos}
        />
      </fieldset>
    </section>
  );
}
