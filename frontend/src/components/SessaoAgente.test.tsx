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

it('separa a tentativa do histórico e oculta dados da execução anterior ao trocar de perfil', async () => {
  const tentativa = { execucao: '01234567-privado', versao: 2, estado: 'nao_confirmado', progresso: 50,
    atualizado_em: '2026-10-01', ultima: 'moeda', proxima: 'idioma', mensagem: 'não exibir' };
  vi.mocked(request).mockResolvedValueOnce({}).mockResolvedValueOnce([tentativa])
    .mockResolvedValueOnce({}).mockRejectedValueOnce(new Error('offline'));
  const tela = render(<ProgressoAgente key="a" id="a" />);
  expect(await screen.findByText('50%')).toBeTruthy();
  expect(screen.getByText(/Última confirmada: Configurar moeda/)).toBeTruthy();
  expect(screen.getByText(/Próxima: Configurar idioma/)).toBeTruthy();
  expect(screen.getByText(/Confira o resultado/)).toBeTruthy();
  expect(screen.queryByText(/privado|não exibir|Histórico da loja/)).toBeNull();
  tela.rerender(<ProgressoAgente key="b" id="b" />);
  expect(screen.queryByText('50%')).toBeNull();
  expect(await screen.findByRole('alert')).toBeTruthy();
});

it('exige assumir e conferir antes de liberar uma sessão abandonada', async () => {
  const espera = { ...quadro, modo: 'aguardando' };
  vi.mocked(checkedResponse).mockResolvedValue(new Response('', { headers: { 'X-Sessao': JSON.stringify(espera) } }));
  vi.mocked(request).mockResolvedValueOnce({ ...quadro, modo: 'manual', revisao: '2' });
  render(<SessaoAgente id="p" />);
  const assumir = await screen.findByText('Assumir para conferir');
  expect(screen.queryByText('Liberar para o agente')).toBeNull();
  fireEvent.click(screen.getByLabelText('Recarregar'));
  expect(request).not.toHaveBeenCalled();
  fireEvent.click(assumir);
  await screen.findByText('Liberar para o agente');
  expect(JSON.parse(String(vi.mocked(request).mock.calls[0][1]?.body)).tipo).toBe('pausar');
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
