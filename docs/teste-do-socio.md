# Teste do acesso do sócio (issue #77)

Roteiro para o dono e para o sócio. O sócio roda **um comando** e manda de volta o resumo; o dono roda **um comando no servidor** para conferir as recusas nos logs.

Nada aqui fixa o nome do servidor nem da conta de arquivos: eles vão por argumento (ou pelas variáveis `CB_SERVIDOR`, `CB_CONTA` e `CB_ADMIN`). Nenhum script pede senha de administrador.

## O que o dono faz antes

1. Põe na política da rede privada a regra do sócio e convida o sócio (como descrito na #77).
2. Manda ao sócio: o nome do servidor na rede privada, a conta de arquivos e o endereço do repositório. A conta de **administrador** do dono é opcional: com ela o teste prova que ela é recusada; sem ela só se testa `root`.

## O que o sócio faz (Mac)

Abrir o Terminal e colar, trocando `SERVIDOR`, `CONTA` e `ENDERECO_DO_REPOSITORIO`:

```bash
cd "$(mktemp -d)" && curl -fsSL "ENDERECO_DO_REPOSITORIO/archive/refs/heads/main.zip" -o repo.zip && unzip -q repo.zip && bash */scripts/socio/configurar_socio.sh --servidor SERVIDOR --conta CONTA
```

O comando confere o Tailscale (se faltar, baixa o app oficial, confere a assinatura e instala) e, se o Mac ainda não estiver na rede privada, **para** e pede só duas coisas: "Permitir VPN" e o login. Depois disso, é só rodar o mesmo comando de novo (a pasta temporária mudou, mas nada se perde: o script pode ser repetido quantas vezes precisar).

Ele também escreve no Manager o servidor e a conta de arquivos, **sem ligar o compartilhamento**. No fim roda o teste e imprime o resumo entre `===== RESUMO` e `===== fim do resumo`. O sócio copia essa parte e manda ao dono. O resumo não contém nome de servidor, de conta, endereço nem e-mail.

Para rodar só o teste, sem configurar nada:

```bash
bash */scripts/socio/testar_acesso.sh --servidor SERVIDOR --conta CONTA --administrador CONTA_DO_ADMIN
```

### O que o teste confere

| Teste | Passa quando |
| --- | --- |
| SFTP da conta de arquivos | entra **sem nenhuma chave** e lista a pasta |
| Terminal (`ssh` interativo) | é recusado |
| Comando remoto (`ssh conta comando`) | é recusado |
| Repasse `-L` | o túnel não leva a lugar nenhum |
| Repasse `-R` | é recusado |
| Administrador | `root` (e a conta informada) é recusado |
| Outras portas do servidor | nenhuma das portas 80, 443, 445, 3389, 5900 e 8080 (a do Manager) conecta: o sócio só alcança a 22 |
| `tailscale status` | só mostra o servidor, nenhum outro aparelho do dono |

Cada teste imprime uma linha `OK` ou `FALHOU`. Se o Mac não alcança o servidor, os testes de recusa **falham** (não provam nada) em vez de passar.

### Plano B

Só se o servidor usar o sshd comum com chave (e não o SSH da rede privada): acrescentar `--plano-b` ao comando. Aí o script cria uma chave só para a conta de arquivos (arquivo próprio em `~/.ssh`, sem senha), grava um bloco marcado no `~/.ssh/config` só para esse servidor e imprime a chave **pública** para o sócio mandar ao dono. Rodar de novo deixa o `~/.ssh/config` igual; se ele tiver o marcador de início do bloco sem o de fim (ou o contrário), o script para sem mexer no arquivo e diz o que apagar. Sem `--plano-b` não existe chave.

## O que o dono faz no servidor

Com o resumo do sócio na mão, usar a "janela (UTC)" que está nele:

```bash
bash scripts/socio/conferir_logs_servidor.sh --de INICIO --ate FIM --conta CONTA --origem IP_DO_MAC_DO_SOCIO
```

Precisa poder ler o journal (`journalctl`). Imprime `OK`, `FALHOU`, `SEM` (sem registro para provar) ou `INFO` por conferência e não mostra conta nem endereço. Sai com 0 se tudo OK, 1 se algo falhou e 3 se faltou registro. O repasse de portas não deixa linha própria no log do Tailscale: vale o resultado `-L` e `-R` do Mac do sócio.

## Anotar na #77

Colar o resumo do sócio e a saída do servidor. O resumo já vem sem endereço, conta e e-mail; conferir de olho antes de colar.
