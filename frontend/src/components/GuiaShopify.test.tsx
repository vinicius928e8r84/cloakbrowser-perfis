import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { api, request } from '../lib/api';
import { GuiaShopify } from './GuiaShopify';

vi.mock('../lib/api', () => ({ api: { getProfile: vi.fn(), launchProfile: vi.fn() }, request: vi.fn() }));
afterEach(() => { cleanup(); vi.resetAllMocks(); });
const props = { perfil: 'p', fechar: vi.fn(), manual: vi.fn(), editou: false, marcar: vi.fn() };
const prontas = { verificar_email: true, '2fa': true, criar_loja: true, dados: true };

it('aguarda login e não abre o navegador sem os pré-requisitos', () => {
  render(<GuiaShopify {...props} marcadas={{}} />);
  fireEvent.click(screen.getByText('Com agente'));
  expect(screen.getByText(/Login Shopify/)).toBeTruthy();
  expect(screen.queryByText('Abrir perfil e orientar')).toBeNull();
  expect(request).not.toHaveBeenCalled();
});

it('usa a primeira etapa pendente e só avança após confirmação explícita', async () => {
  vi.mocked(api.getProfile).mockResolvedValue({ status: 'stopped' } as Awaited<ReturnType<typeof api.getProfile>>);
  vi.mocked(request).mockResolvedValueOnce({ modelo: 'teste' }).mockResolvedValueOnce({ orientacao: 'Confira a moeda.' });
  props.marcar.mockResolvedValue(true);
  const tela = render(<GuiaShopify {...props} marcadas={prontas} />);
  fireEvent.click(screen.getByText('Com agente'));
  expect(screen.getByText(/2 de 20 etapas/)).toBeTruthy();
  fireEvent.click(screen.getByText('Abrir perfil e orientar'));
  await screen.findByText('Confira a moeda.');
  expect(api.launchProfile).toHaveBeenCalledWith('p');
  expect(props.marcar).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText('Conferi e concluí'));
  await waitFor(() => expect(props.marcar).toHaveBeenCalledWith('moeda', true));
  tela.rerender(<GuiaShopify {...props} marcadas={{ ...prontas, moeda: true }} />);
  expect(screen.getByText(/Configurar idioma/)).toBeTruthy();
  expect(screen.queryByText('Confira a moeda.')).toBeNull();
});
