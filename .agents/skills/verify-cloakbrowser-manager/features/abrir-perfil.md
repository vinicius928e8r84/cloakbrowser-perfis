# Opening and closing a profile

A person selects a profile in the sidebar and presses **Launch**. The button reads `Launching...` (with `Cancelar`) while the browser starts, then the right side says **Opened in a native window**: the profile's browser runs in its own window on this computer, with a live preview image when one exists, and the button becomes **Stop**. The sidebar row gets a green dot and the header says `1 running`. **Stop** closes the browser and the button goes back to **Launch**.

## Autonomia local — Central de agentes

Na conta Pro de laboratório, crie um perfil manual descartável e abra pela API de automação. Registre duas tentativas fictícias pelo diário, com uma de duas etapas confirmadas e a seguinte `nao_confirmado`. Na Central de agentes escolha Acompanhar. Em Execuções recentes confira ID curto, versão, 50%, última etapa confirmada, próxima e aviso de conferência. O Histórico da loja é independente. Pausar agente deve indisponibilizar o canal do gerenciador; Liberar deve permitir reconexão. Abrir perfil exige confirmação de perda de alterações e mantém o canal bloqueado após reabrir. Não confundir disponibilidade do canal com prova de comportamento de um agente externo.

Na compilação de laboratório descrita em `docs/autonomia-local.md`, abra Perfis → Laboratório de autonomia. Salve um objetivo fictício, recarregue e verifique que o texto voltou sem enfileirar tarefas. Inicie três demonstrações de perfis distintos, pause uma, confira o uso da vaga pela terceira, cancele uma e retome a pausada. Na sessão de teste real, pause o agente, saia do visualizador por mais de 60 segundos e confira Aguardando você → Assumir para conferir → Liberar para o agente. O simulador não executa o rascunho.

## Sub-features

- `abrir-launch` Launch › `Opened in a native window` › Stop in the header; the status `running`; a real browser answering through the Manager's CDP address (`/api/profiles/<id>/cdp`); the browser writing to the profile's folder.
- `abrir-stop` Stop › Launch again; the status `stopped`; the CDP address no longer answers.
- `abrir-launch-error` the red banner when Launch fails (`LaunchErrorBanner`): recorded by the journey when it happens, with no journey that forces it.
- `abrir-cancel` **(no journey)** Cancelar during `Launching...`.
- `abrir-engine-stages` **(no journey; licensed engine only)** the `Launching...` stages that download or check the engine, the engine version in the header.

- `saude-conexao` In the Mac panel, open a test profile with a controlled proxy. Select its connection and press **Iniciar**. After the first sample, disconnect the test proxy and press **Testar de novo**. Verify **Falha na conexão** before the next scheduled sample. Restore the proxy after the monitor logs a failure and repeat the test. The panel and row should reflect the newest measurement, while the history keeps the scheduled failure and recovery. Press **Parar** to end the measurement.

## How to get to it (user POV)

- Sidebar › click the profile › **Launch** (top right of the profile screen). The browser window opens on its own; the Manager keeps the status.

## Driving it with verificar.py and Playwright

Preconditions: `doctor <run-id>` green; on Linux a display (`xvfb-run -n <fixed number>`), because the browser opens a real window. With no profile from this run, the journey creates one through the panel first.

- **Launch and Stop (`abrir-launch`, `abrir-stop`).** `verificar.py dirigir <run-id> abrir-perfil`. Observable: `a tela diz Opened in a native window`, `o botão vira Stop`, `a API diz running`, `o navegador do perfil responde pelo CDP do Manager`, `o navegador escreveu na pasta do perfil (Local State)`, then `o botão volta a Launch`, `a API diz stopped`, `o CDP do perfil não responde mais`. Evidence: `abrir-perfil/01-abrindo.png`, `02-perfil-aberto.png`, `03-perfil-parado.png`; `efeitos.json` › `segundos_para_abrir`, `navegador` (the browser's product string).
- **With the licensed engine.** Same command after `subir <run-id> --motor licenciado`. `efeitos.json` › `navegador` then names the CloakBrowser build. Do it only on a machine with a key ([`../motores.md`](../motores.md)).

## Gotchas

- On macOS, open a test profile named `Loja [13/12]`. Hover over the circular icon in the Dock and verify the profile name, including the slash. Open a new tab and check that the address bar stays native, with no profile label or screen recording prompt. Close the profile and verify the temporary app exits.

- The first Launch on a machine downloads the GeoIP database (~70 MB) into the test engine's cache; later runs reuse it. The journey waits up to 180 s.
- The test engine is stock Chromium: it proves the Manager's launch, status, CDP proxy and stop, not what the CloakBrowser build does inside the page.
- The journey never reads or records the user agent, timezone or language of the opened browser; `navegador` is the product string from `/json/version`, nothing else.
- On a GitHub runner the window opens on the runner's display (xvfb on Linux, the session's desktop on Mac and Windows); nobody sees it, the screenshots are of the panel.
