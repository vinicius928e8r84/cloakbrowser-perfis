import { Blocks, CalendarDays, Folder, Monitor, SlidersHorizontal } from "lucide-react";
import type { Profile, ProfileCreateData } from "../lib/api";
import { situacaoDoPerfil, tema } from "../lib/temaClocap";
import { Etiqueta } from "./LinhaDaHome";

interface Props {
  profile: Profile | null;
  form: ProfileCreateData;
  grupo?: string;
  secao: string;
  selecionar: (secao: string) => void;
  cronograma?: () => void;
  children: React.ReactNode;
}

export function ResumoDoPerfil({ profile, form, grupo, secao, selecionar, cronograma, children }: Props) {
  const situacao = profile && situacaoDoPerfil(profile);
  return (
    <aside className="resumo-perfil grid min-w-0 content-start gap-4">
      <div className={tema.cartao + " atalhos-perfil grid gap-1 p-4"}>
        {[
          { nome: "Geral", Icone: SlidersHorizontal },
          { nome: "Preferências", Icone: Monitor },
          { nome: "Extensões", Icone: Blocks },
        ].map(({ nome, Icone }) => (
          <button key={nome} type="button" aria-pressed={secao === nome} onClick={() => selecionar(nome)}
            className="flex items-center gap-3 rounded-[10px] px-3 py-2.5 text-sm font-medium text-[#454c59] hover:bg-[#f6f7fa] aria-pressed:bg-[#eaf3ff] aria-pressed:text-[#0672ea]">
            <Icone size={17} />{nome}
          </button>
        ))}
        {profile && cronograma && <button type="button" onClick={cronograma}
          className="flex items-center gap-3 rounded-[10px] px-3 py-2.5 text-sm font-medium text-[#454c59] hover:bg-[#f6f7fa]">
          <CalendarDays size={17} /> Cronograma
        </button>}
      </div>
      <section className={tema.cartao + " grid gap-4 p-5 text-sm"}>
        <h3 className="text-base font-semibold">Resumo</h3>
        {children}
        <div>
          <p className="font-semibold">{form.name || "Novo perfil"}</p>
          <p className="mt-1 line-clamp-3 whitespace-pre-wrap text-[13px] text-[#68707e]">{form.notes}</p>
        </div>
        {!!form.tags?.length && <div className="flex flex-wrap gap-1">
          {form.tags.map(item => <Etiqueta key={item.tag} {...item} />)}
        </div>}
        {grupo && <div className="flex items-center justify-between gap-3">
          Grupo <span className="flex min-w-0 items-center gap-2 rounded-lg border border-border px-2 py-1"><Folder size={15} />{grupo}</span>
        </div>}
        {situacao && <div className="flex items-center justify-between border-t border-border pt-4">
          Status <span style={{ color: situacao.corDoTexto }}>{situacao.rotulo}</span>
        </div>}
      </section>
    </aside>
  );
}
