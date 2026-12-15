import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { SaudeDaConexao } from "./SaudeDaConexao";
import { ProfileNetworkFields } from "./ProfileNetworkFields";
import { profile } from "./ProfileForm.fixture";
import { alertaDeRede, type Saude } from "../lib/saudeConexao";

const inicial: Saude = {
  ativo: false, minutos: 0, segundos: 0, amostras: 0, trocas: 0, falhas: 0, lacunas: 0,
  inicial: null, leitura: null, historico: [],
};

function painel(dados: Saude, editar = true, rodando = true) {
  const executar = vi.fn();
  render(<SaudeDaConexao nome="Perfil de teste" tipo="SOCKS5" editar={editar}
    testar={vi.fn()} fechar={vi.fn()} testando={false}
    monitor={{ dados, executar, ocupado: false, erro: "", rodando }} />);
  return executar;
}

it("inicia uma medição somente a pedido e separa a leitura da aba", () => {
  const executar = painel(inicial);
  expect(executar).not.toHaveBeenCalled();
  const duracao = screen.getByRole("combobox", { name: "Duração do monitor" });
  expect(duracao).toHaveValue("15");
  expect(screen.getAllByRole("option")).toHaveLength(4);
  fireEvent.change(duracao, { target: { value: "1440" } });
  fireEvent.click(screen.getByText("Iniciar"));
  expect(executar).toHaveBeenCalledWith({ acao: "iniciar", minutos: 1440 });
  fireEvent.click(screen.getByText("Ler IPLeak"));
  expect(executar).toHaveBeenLastCalledWith({ acao: "ler" });
});

it("distingue uma falha atual de uma troca anterior e permite parar", () => {
  const dados: Saude = {
    ...inicial, ativo: true, inicial: "192.0.2.1", trocas: 1, falhas: 1, minutos: 60,
    historico: [{ ip: null, evento: "falha", ms: null, quando: 1 }],
    leitura: { ips: ["192.0.2.1"], webrtc: ["192.0.2.2"], dns: 2, resolvedores: ["192.0.2.4", "192.0.2.5"], ipv6: "indisponivel", quando: 1 },
  };
  const executar = painel(dados);
  expect(screen.getByRole("alert")).toHaveTextContent("Falha na medição");
  expect(screen.getByText(/WebRTC e página/)).toBeVisible();
  expect(screen.getByText("Inacessível")).toBeVisible();
  expect(screen.getByText(/1 troca · 1 falha/)).toBeVisible();
  fireEvent.click(screen.getByText(/Endereços DNS observados/));
  expect(screen.getByText("192.0.2.4, 192.0.2.5")).toBeVisible();
  expect(alertaDeRede({ ...dados, historico: [] })).toBe("Mudança de IP");
  expect(alertaDeRede({ ...inicial, leitura: dados.leitura })).toBe("WebRTC divergente");
  expect(alertaDeRede({ ...inicial, lacunas: 1 })).toBe("Medição incompleta");
  fireEvent.click(screen.getByRole("button", { name: "Parar" }));
  expect(executar).toHaveBeenCalledWith({ acao: "parar" });
});

it.each([[false, true], [true, false]])("sem comandos se editar=%s e rodando=%s", (editar, rodando) => {
  painel(inicial, editar, rodando);
  expect(screen.queryByText("Iniciar")).toBeNull();
  expect(screen.queryByText("Ler IPLeak")).toBeNull();
});

it("a opção da Evomi é desligada por padrão e só vale ao puxar", () => {
  const puxar = vi.fn();
  render(<ProfileNetworkFields form={profile("stopped")} formId="teste" set={vi.fn()} setForm={vi.fn()}
    pushingProxy={false} pushFeedback={null} setPushFeedback={vi.fn()} pushProxy={puxar}
    testingProxy={false} proxyTest={null} consultarProxy={vi.fn()} />);
  const opcao = screen.getByRole("checkbox", { name: /Ao puxar da Evomi/ });
  expect(opcao).not.toBeChecked();
  fireEvent.click(screen.getByText("Puxar"));
  expect(puxar).toHaveBeenCalledWith(false);
  fireEvent.click(opcao);
  expect(puxar).toHaveBeenCalledTimes(1);
  fireEvent.click(screen.getByText("Puxar"));
  expect(puxar).toHaveBeenLastCalledWith(true);
});

it("usa o teste mais recente até a próxima amostra da proxy", () => {
  const dados: Saude = {
    ...inicial, ativo: true, minutos: 15,
    historico: [{ ip: "192.0.2.1", evento: "inicio", ms: 20, quando: 100 }],
  };
  const props = {
    nome: "Teste", tipo: "HTTP", editar: true, testar: vi.fn(), fechar: vi.fn(), testando: false,
    monitor: { dados, executar: vi.fn(), ocupado: false, erro: "", rodando: true },
  };
  const falha = { ok: false, quando: 200 };
  const tela = render(<SaudeDaConexao {...props} resultado={falha} />);
  expect(screen.getByText("Falha na conexão")).toBeVisible();
  const retorno = { ...dados, historico: [{ ...dados.historico[0], quando: 300 }] };
  tela.rerender(<SaudeDaConexao {...props} resultado={falha} monitor={{ ...props.monitor, dados: retorno }} />);
  expect(screen.getByText("Conectada")).toBeVisible();
});
