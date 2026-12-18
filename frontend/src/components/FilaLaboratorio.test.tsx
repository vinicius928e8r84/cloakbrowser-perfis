import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { request } from '../lib/api';
import { FilaLaboratorio } from './FilaLaboratorio';

vi.mock('../lib/api', () => ({ request: vi.fn() }));
afterEach(() => { cleanup(); vi.resetAllMocks(); });

it('separa o objetivo da demonstração e exige todos os critérios', async () => {
  const dados = { objetivo: 'Contar', resultado: 'Três itens', limites: 'Somente leitura', revisao: 1 };
  vi.mocked(request).mockImplementation(async (url, op) => {
    if (url.endsWith('/objetivo')) return op?.method === 'PUT' ? dados : null;
    return [];
  });
  render(<FilaLaboratorio />);
  fireEvent.click(screen.getByText(/Laboratório de autonomia/));
  const objetivo = screen.getByLabelText('O que o agente deve fazer?') as HTMLTextAreaElement;
  await waitFor(() => expect(objetivo.disabled).toBe(false));
  const salvar = screen.getByText('Salvar rascunho') as HTMLButtonElement;
  expect(salvar.disabled).toBe(true);
  fireEvent.change(objetivo, { target: { value: dados.objetivo } });
  fireEvent.change(screen.getByLabelText('Como confirmar o resultado?'), { target: { value: dados.resultado } });
  expect(salvar.disabled).toBe(true);
  fireEvent.change(screen.getByLabelText('Quando parar e pedir sua aprovação?'), { target: { value: dados.limites } });
  fireEvent.click(salvar);
  await screen.findByText(/Nenhuma execução foi iniciada/);
  expect(vi.mocked(request).mock.calls.some(([, op]) => op?.method === 'POST')).toBe(false);
  fireEvent.click(screen.getByText('Iniciar demonstração'));
  const envio = vi.mocked(request).mock.calls.find(([, op]) => op?.method === 'POST');
  expect(JSON.parse(String(envio?.[1]?.body))).toEqual({ acao: 'incluir', perfil: 1, id: expect.any(String) });
  await waitFor(() => expect(salvar.disabled).toBe(false));
});
