import type { Profile } from '../lib/api';
import { tema } from '../lib/temaClocap';
import { FilaLaboratorio } from './FilaLaboratorio';

const estados = { aguardando: 'Aguardando você', manual: 'Controle temporário', transferindo: 'Transferindo', agente: 'Sessão do agente' };

export function CentralAgentes({ perfis, observar }: { perfis: Profile[]; observar: (id: string) => void }) {
  const ativos = perfis.filter(p => p.agente_interno && p.status === 'running' && !p.trava && !p.archived_at);
  const laboratorio = import.meta.env.VITE_LAB_FILA === '1' ? <FilaLaboratorio /> : null;
  if (!ativos.length) return laboratorio;
  const aguardando = ativos.filter(p => p.modo_agente === 'aguardando').length;
  return <>{laboratorio}<details className="bloco-painel mb-3">
    <summary className="cursor-pointer text-sm font-medium">
      Central de agentes · {ativos.length} {ativos.length === 1 ? 'sessão' : 'sessões'}
      <span role="status">{aguardando ? ` · ${aguardando} aguardando você` : ''}</span>
    </summary>
    {Object.entries(estados).map(([modo, nome]) => {
      const grupo = ativos.filter(p => (p.modo_agente ?? 'agente') === modo);
      return grupo.length > 0 && <section key={modo}>
        <h3 className="mt-3 text-sm">{nome} · {grupo.length}</h3>
        {grupo.map(p => <div key={p.id} className="linha-painel justify-between">
          <span className="truncate">{p.name}</span>
          <button type="button" className={tema.botaoSecundario} disabled={modo === 'transferindo'}
            aria-label={`Acompanhar ${p.name}`} onClick={() => observar(p.id)}>Acompanhar</button>
        </div>)}
      </section>;
    })}
  </details></>;
}
