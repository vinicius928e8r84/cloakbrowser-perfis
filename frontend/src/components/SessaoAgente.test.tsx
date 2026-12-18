import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { SessaoAgente } from './SessaoAgente';
import { ProgressoAgente } from './ProgressoAgente';
import { checkedResponse, request } from '../lib/api';

vi.mock('../lib/api', () => ({ checkedResponse: vi.fn(), request: vi.fn() }));
const quadro = { aba: 'a', revisao: '1', modo: 'agente', ocupado: false, conectado: true, abas: [{ id: 'a', dominio: 'loja.test' }] };
afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.resetAllMocks(); });

it('pausa sem abrir janela e libera com a revisão atual', async () => {
  vi.mocked(checkedResponse).mockResolvedValue(new Response('', { headers: { 'X-Sessao': JSON.stringify(quadro) } }));
  vi.mocked(request).mockResolvedValueOnce({ ...quadro, revisao: '2', modo: 'manual' }).mockResolvedValueOnce(quadro);
  render(<SessaoAgente id="p" />);
  fireEvent.click(await screen.findByText('Pausar agente'));
  fireEvent.click(await screen.findByText('Liberar para o agente'));
  await waitFor(() => expect(request).toHaveBeenCalledTimes(2));
  expect(vi.mocked(request).mock.calls.map(([, op]) => JSON.parse(String(op?.body)))).toEqual([
    { aba: 'a', revisao: '1', tipo: 'pausar' }, { aba: 'a', revisao: '2', tipo: 'retomar' },
  ]);
});

it('bloqueia controles de outro operador', async () => {
  vi.mocked(checkedResponse).mockResolvedValue(new Response('', { headers: { 'X-Sessao': JSON.stringify({ ...quadro, ocupado: true }) } }));
  render(<SessaoAgente id="p" />);
  await screen.findByText('Outro operador no controle');
  fireEvent.click(screen.getByText('Pausar agente'));
  expect(request).not.toHaveBeenCalled();
});

it('distingue etapas concluídas e em espera sem exibir conteúdo dos registros', async () => {
  vi.mocked(request).mockResolvedValue({ shopify_checkout_info: {
    moeda: { estado: 'concluido', atualizado_em: '2026-10-01', mensagem: 'não exibir' },
    idioma: { estado: 'aguardando', atualizado_em: '2026-10-02' },
  } });
  render(<ProgressoAgente id="p" />);
  expect(await screen.findByText(/concluída: Configurar moeda/)).toBeTruthy();
  expect(screen.getByText('Aguardando você')).toBeTruthy();
  expect(screen.queryByText('não exibir')).toBeNull();
});
