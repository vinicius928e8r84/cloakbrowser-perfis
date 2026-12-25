import '@testing-library/jest-dom/vitest';
import { fireEvent, render, screen, waitFor, cleanup } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { GravacaoShopify } from './GravacaoShopify';
import { request } from '../lib/api';

vi.mock('../lib/api', () => ({ api: {}, request: vi.fn() }));
afterEach(() => { cleanup(); vi.resetAllMocks(); });

it('para, retoma, salva e reabre os passos sem perder a parte anterior', async () => {
  let passos = ['Geral'];
  let revisao = 1;
  vi.mocked(request).mockImplementation(async (_url, opcoes) => {
    if (!opcoes?.method) return { passos, revisao } as never;
    const pedido = JSON.parse(opcoes.body as string);
    if (pedido.acao === 'parar') return { passos: ['Moeda'] } as never;
    if (pedido.acao === 'salvar') { passos = pedido.passos; revisao++; }
    return { passos: pedido.acao === 'gravar' ? [] : passos, revisao } as never;
  });
  const props = { perfil: 'perfil', etapa: 'moeda', nome: 'Moeda', fechar: vi.fn() };
  const tela = render(<GravacaoShopify {...props} />);
  fireEvent.click(await screen.findByRole('button', { name: 'Retomar gravação' }));
  fireEvent.click(await screen.findByRole('button', { name: 'Parar gravação' }));
  fireEvent.click(await screen.findByRole('button', { name: 'Salvar gravação' }));
  await screen.findByText('Gravação salva nesta etapa.');
  expect(passos).toEqual(['Geral', 'Moeda']);
  tela.unmount();
  render(<GravacaoShopify {...props} />);
  await screen.findByText('2. Moeda');
  expect(screen.getByText('1. Geral')).toBeTruthy();
});

it('mantém o rascunho e exibe o erro quando salvar falha', async () => {
  vi.mocked(request).mockImplementation(async (_url, opcoes) => {
    if (!opcoes?.method) return { passos: [], revisao: 0 } as never;
    const pedido = JSON.parse(opcoes.body as string);
    if (pedido.acao === 'salvar') throw new Error('Falha ao salvar');
    return { passos: pedido.acao === 'parar' ? ['Salvar'] : [] } as never;
  });
  render(<GravacaoShopify perfil="perfil" etapa="moeda" nome="Moeda" fechar={vi.fn()} />);
  await waitFor(() => expect(screen.getByRole('button', { name: 'Gravar processo' })).toBeEnabled());
  fireEvent.click(screen.getByRole('button', { name: 'Gravar processo' }));
  fireEvent.click(await screen.findByRole('button', { name: 'Parar gravação' }));
  fireEvent.click(await screen.findByRole('button', { name: 'Salvar gravação' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('Falha ao salvar');
  expect(screen.getByText('1. Salvar')).toBeTruthy();
});
