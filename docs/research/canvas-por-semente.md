# Canvas, measureText e DOMRect só pela semente do perfil: pesquisa

Pesquisa da issue [#134](https://github.com/vinicius928e8r84/cloakbrowser-perfis/issues/134), ligada à PR [#136](https://github.com/vinicius928e8r84/cloakbrowser-perfis/pull/136). Só documento: nada foi implementado. Fontes consultadas em 10/12/2026.

## Recomendação curta

Não existe no CloakBrowser um modo em que o texto do canvas, o `measureText` e o DOMRect saiam só da semente; o fabricante faz o contrário de propósito (usa o desenho real do Mac e soma um ruído da semente). Criar esse modo exige um navegador próprio, sem o CloakBrowser, e um canvas sintético tende a ser mais fácil de detectar do que a diferença que ele resolveria. **Recomendo deixar os dois Macs na mesma versão exata do macOS** (subir o Mac do 15.6.1 para o 26.6.2, que é o caminho que a Apple permite sem apagar o disco) e atualizar os dois sempre juntos, depois de conferir o diff com o comparador da PR #136.

## O problema

Na prova da PR #136 (CloakBrowser 158.0.8127.36.1, mesmo perfil, mesma semente, um Mac por vez) saíram iguais tela, áudio, fontes, WebGL, hardware e os desenhos geométricos do canvas (retângulo, círculo, emoji, transparência). Diferem o texto do canvas (Arial e Times) e o DOMRect, entre um Mac com macOS 15.6.1 e outro com 26.6.2. As flags `--disable-accelerated-2d-canvas`, `--disable-lcd-text` e `--disable-font-subpixel-positioning` não igualaram.

Isso bate com o que o Tor Browser escreve sobre canvas: diferenças sutis em placa de vídeo, pacotes de fontes "e até versões de fontes e de bibliotecas gráficas" mudam a imagem ([Tor Browser design, Canvas](https://2019.www.torproject.org/projects/torbrowser/design/)). O mesmo vale para medidas de texto, que já foram usadas sozinhas como impressão digital ([Fifield e Egelman, Fingerprinting web users through font metrics](https://www.bamsoftware.com/papers/fontfp.pdf); [Mowery e Shacham, Pixel Perfect](https://hovav.net/ucsd/dist/canvas.pdf)). O FingerprintJS separa a imagem de texto da geométrica justamente porque o texto é a parte instável ([canvas.ts](https://github.com/fingerprintjs/fingerprintjs/blob/master/src/sources/canvas.ts)).

## 1. O CloakBrowser tem um modo "só semente"?

**Não, em nada que seja público.** O que as fontes mostram:

- **Flags documentadas** ([README, Fingerprint Management](https://github.com/CloakHQ/CloakBrowser#fingerprint-management)): `--fingerprint=<semente>` é a "semente mestra para canvas, WebGL, áudio e fontes"; `--fingerprint-noise=false` desliga o ruído e mantém a semente; `--fingerprint=off` mostra a impressão real da máquina. Nenhuma flag troca o desenho do sistema por um valor calculado.
- **A semente é ruído por cima do desenho real.** O fabricante confirmou que `getImageData()` e `measureText()` mudam com a semente ([issue #33](https://github.com/CloakHQ/CloakBrowser/issues/33)) e que `getBoundingClientRect()` varia por semente ([issue #185](https://github.com/CloakHQ/CloakBrowser/issues/185)). Com a mesma semente o ruído é o mesmo nos dois Macs, mas a base (o texto desenhado pelo macOS) muda, e o resultado muda junto. É o que a prova mostrou.
- **No Mac, o desenho nativo é proposital.** Sobre o build de macOS, o fabricante escreveu que ele foi feito para "apresentar um Mac genuíno quando roda num Mac: fontes reais, GPU real, plataforma nativa, sem incoerência entre APIs", e que imitar outro sistema é "um caminho inerentemente mais fraco" ([issue #370](https://github.com/CloakHQ/CloakBrowser/issues/370)). Também disse que superfícies constantes em máquinas reais ficam constantes, porque variar por semente "é em si um sinal detectável" ([issue #600](https://github.com/CloakHQ/CloakBrowser/issues/600)).
- **Changelog e notas de versão**: a 158 diz "canvas, gráficos e fontes ajustados às máquinas Chrome reais mais novas" ([release 158.0.8127.36.1](https://github.com/CloakHQ/CloakBrowser/releases/tag/chromium-v158.0.8127.36.1-pro)); nenhuma versão anuncia canvas independente do sistema ([CHANGELOG](https://github.com/CloakHQ/CloakBrowser/blob/main/CHANGELOG.md)). Duas flags de fonte aparecem no histórico e não resolvem: `--fingerprint-windows-font-metrics` era só para a persona Windows em Linux e foi aposentada (commit [b2d7789](https://github.com/CloakHQ/CloakBrowser/commit/b2d778926e82181bdeff364627c2bdeae730d034)); `--fingerprint-fonts-dir` (changelog de 02/03/2026) escolhe arquivos de fonte, não o desenho, e saiu do README atual, então não sei se ainda existe na 158.
- **Código-fonte**: o wrapper é MIT e não tem nada de canvas (procurei `canvas`, `measureText` e `font` no pacote Python 0.7.3 e no repositório). Os patches do Chromium são fechados: a licença do binário diz que "os patches e o binário são propriedade da CloakHQ" ([BINARY-LICENSE](https://github.com/CloakHQ/CloakBrowser/blob/main/BINARY-LICENSE.md)).
- **Strings do binário: não conferi.** Não há binário do CloakBrowser na VPS (`~/.cloakbrowser` não existe), a release 158 no GitHub só publica as somas de verificação, e desde o wrapper 0.8.0 o download pede chave Pro. Além disso, a licença proíbe engenharia reversa (item 3 de Restrictions). Não baixei nem abri o binário.

## 2. Dá para criar isso nativamente?

| Caminho | A licença permite? | Custo | Observação |
| --- | --- | --- | --- |
| Patch no binário do CloakBrowser | **Não.** Restrictions 3 e 4: não pode fazer engenharia reversa nem modificar o binário | — | Descartado |
| Pedir à CloakHQ (issue pública ou suporte) | Sim | Uma mensagem; resposta incerta | Vai contra a direção declarada deles (Mac genuíno). Publicar é ação externa: decisão do dono |
| Navegador próprio a partir do Chromium ou do ungoogled-chromium | Sim: ambos são BSD-3 ([Chromium](https://chromium.googlesource.com/chromium/src/+/main/LICENSE), [ungoogled-chromium](https://github.com/ungoogled-software/ungoogled-chromium)) | Alto, contínuo | Perde os mais de 100 patches fechados do CloakBrowser |
| CloakBrowser em contêiner Linux com persona macOS | Uso interno em Docker é permitido pela licença | Médio | Detectável como máquina virtual (abaixo) |

**Navegador próprio, em detalhe.** O CloakBrowser não poderia ser a base: os patches dele são fechados. Seria preciso refazer toda a camada de camuflagem (GPU, áudio, WebRTC, tela, sinais de automação), não só o canvas. Dentro desse build há duas formas de tirar o macOS do caminho:

1. *Texto sintético*: trocar o desenho e as medidas dos glifos por valores derivados da semente. Esbarra nos problemas de detecção da seção 3.
2. *Desenho portátil*: no Mac, o Chromium usa o CoreText da Apple pelo Skia (`fontmgr_mac_ct`); o Skia também sabe desenhar com FreeType e fontes de uma pasta (`fontmgr_custom_directory`), hoje ligado por padrão só em Linux e Android ([skia.gni](https://skia.googlesource.com/skia/+/main/gn/skia.gni), [BUILD.gn](https://skia.googlesource.com/skia/+/main/BUILD.gn)). Com fontes empacotadas, o texto sairia igual em qualquer macOS, mas com cara de FreeType, que nenhum Mac real produz.

Custo de manter, pelos documentos do Chromium: um Mac com Xcode e SDK novo ([mac_build_instructions](https://chromium.googlesource.com/chromium/src/+/main/docs/mac_build_instructions.md)); o espelho do código tem cerca de 30 GB e baixar leva de 30 minutos a muitas horas; a doc de Linux pede pelo menos 100 GB livres e 16 GB de RAM ou mais ([linux build_instructions](https://chromium.googlesource.com/chromium/src/+/main/docs/linux/build_instructions.md)). O Chrome lança uma versão principal a cada duas semanas e correções de segurança toda semana ([release_cycle](https://chromium.googlesource.com/chromium/src/+/main/docs/process/release_cycle.md)): cada uma pede reaplicar os patches e recompilar, ou o navegador fica para trás e isso também vira sinal. Distribuir para os Macs exige assinar e notarizar (Apple Developer Program, US$ 99 por ano, [developer.apple.com/programs](https://developer.apple.com/programs/)). Minha estimativa, sem fonte que dê número: semanas até o primeiro build com o patch de canvas, meses até chegar perto da camuflagem do CloakBrowser, e uma pessoa dedicada para acompanhar as versões.

**Contêiner Linux.** No Linux o desenho é do FreeType e não depende do macOS do Mac, e o fabricante diz ter uma persona macOS "muito mais convincente" no Linux ([release 156.0.8078.47.1](https://github.com/CloakHQ/CloakBrowser/releases/tag/chromium-v156.0.8078.47.1-pro)). Contra: no Mac o Docker roda dentro de uma máquina virtual, e o FingerprintJS marcou `virtual_machine` nesse arranjo; o fabricante respondeu que "nenhum patch do navegador conserta isso" ([issue #327](https://github.com/CloakHQ/CloakBrowser/issues/327)). A persona exige copiar as fontes do Mac para o Linux, e o contrato do macOS inclui as fontes no "Apple Software", licenciado "para uso em sistemas da marca Apple" ([SLA do macOS Sequoia](https://www.apple.com/legal/sla/docs/macOSSequoia.pdf)): pergunta jurídica antes de qualquer passo. E o Manager hoje só roda em Docker quando o computador é Linux (`backend/runtime.py`).

## 3. Detectabilidade de cada caminho

O que os detectores públicos conferem:

- **Coerência entre APIs.** O CreepJS cruza o DOMRect com contas e posições (`right - left == width`, deslocar e voltar, elementos iguais com medidas iguais, um elemento girado com hash conhecido quando a densidade é 1) e acusa ruído quando a medida de um texto vazio no `measureText` vem com casas decimais ("metric noise detected") ([domrect](https://github.com/abrahamjuliot/creepjs/blob/master/src/domrect/index.ts), [canvas](https://github.com/abrahamjuliot/creepjs/blob/master/src/canvas/index.ts)). Detectores de fonte medem o texto com `measureText` e comparam com fontes de reserva ([exemplo na issue #474](https://github.com/CloakHQ/CloakBrowser/issues/474)). Texto desenhado, medidas e caixas têm de contar a mesma história.
- **Protótipo adulterado.** O CreepJS testa `toString`, descritores (`getOwnPropertyDescriptor`), chaves próprias e vários erros típicos de `Proxy` em cada função ([lies](https://github.com/abrahamjuliot/creepjs/blob/master/src/lies/index.ts)). Mudança em C++ não deixa nada disso; script de página deixa, e por isso ficou fora.
- **Plausibilidade.** O CreepJS deduz o sistema a partir dos hashes de texto do canvas, das medidas de texto e do DOMRect ([prediction](https://github.com/abrahamjuliot/creepjs/blob/master/src/prediction/index.ts)) e manda para o "lixo" ("suspicious pixel data") um canvas cujos pixels de teste não batem com nenhum padrão conhecido. O Fingerprint (FingerprintJS Pro) declara detecção de "assinaturas raras demais em relação à população" e de navegadores antidetecção por regras e aprendizado de máquina ([Smart Signals](https://docs.fingerprint.com/docs/smart-signals-reference)). O próprio README do CloakBrowser já recomendou `--fingerprint-noise=false` contra "Browser tampering: ruído detectado por ML" (commit [b2d7789](https://github.com/CloakHQ/CloakBrowser/commit/b2d778926e82181bdeff364627c2bdeae730d034), trecho removido). O FingerprintJS também desenha duas vezes e descarta o canvas que muda entre as duas ([canvas.ts](https://github.com/fingerprintjs/fingerprintjs/blob/master/src/sources/canvas.ts)).

| Caminho | Coerência entre APIs | Protótipo | Plausível para macOS? | Igual nos dois Macs? |
| --- | --- | --- | --- | --- |
| Hoje (desenho real + ruído da semente) | Sim, é desenho real | Limpo (C++) | Sim | Não: alterna entre dois valores conforme o Mac |
| Texto sintético num build próprio | Só se texto, medidas e caixas vierem do mesmo modelo; difícil de acertar em todas as fontes e tamanhos | Limpo se for em C++ | **Improvável**: hash que nenhum Mac real produz, fácil de marcar como raro | Sim |
| Desenho FreeType num build próprio | Sim | Limpo | **Improvável**: texto com cara de Linux num navegador que diz ser Mac | Sim |
| Contêiner Linux com persona macOS | Sim | Limpo | Depende do ajuste do fabricante; a máquina virtual aparece | Sim |
| Mesmo macOS nos dois Macs | Sim | Limpo | Sim, é um Mac real | Sim, se versão e fontes forem idênticas |

O risco que o dono quer evitar não é ter um canvas raro, e sim ter um canvas que muda de um dia para o outro e volta, como dois aparelhos se revezando. Um Mac real que atualiza o sistema muda o texto do canvas uma vez e não volta. Nenhum detector público documenta uma regra para esse revezamento; é uma inferência minha.

Não testei em sites de terceiros (fora do pedido). O CreepJS e o FingerprintJS de código aberto são MIT e podem rodar numa página local, como o inventário da PR #136 já faz.

## 4. "Mesmo macOS nos dois Macs": o que se sustenta

- **Faz sentido técnico**: é o único caminho que deixa o texto igual sem inventar nada. Na prova, tudo o que não é texto já saiu igual.
- **Precisa ser a versão exata.** A prova comparou 15 contra 26; não há medida de 15.6.1 contra 15.7, por exemplo. Atualizações menores também podem trocar fontes ou o CoreText, então a regra é "mesmo número de build", conferido pelo comparador.
- **Subir é mais fácil do que descer.** Voltar do 26 para o 15 exige apagar o Mac e reinstalar, e um Mac não instala macOS anterior ao que veio de fábrica ([Apple, baixar e instalar macOS](https://support.apple.com/en-us/102662); [reinstalar pelo Recovery](https://support.apple.com/en-us/102655)). Subir o Mac do 15.6.1 para o 26.6.2 não apaga nada, e ficar na versão mais nova mantém as correções de segurança ([Apple security releases](https://support.apple.com/en-us/100100)).
- **Custo contínuo**: desligar a atualização automática nos dois e atualizar os dois juntos; todo Mac novo que entrar no compartilhamento entra na mesma versão. No dia em que um atualizar antes do outro, a diferença volta.
- **Limites**: não sei se basta a versão. Se o arquivo de fonte (Arial, Times) for o mesmo e o texto ainda diferir, a causa é o CoreText; se o arquivo diferir, são as fontes. Um teste local separa as duas coisas (próxima seção). Tipos de chip diferentes (Intel e Apple Silicon) também podem mudar o resultado; não achei fonte pública que meça isso.

## Teste barato antes de decidir

Nos dois Macs, sem abrir site nenhum: `sw_vers` e `shasum -a 256` dos arquivos de Arial, Times e Times New Roman (em `/System/Library/Fonts/` e `/System/Library/Fonts/Supplemental/`). Arquivos iguais com texto diferente apontam para o CoreText; arquivos diferentes apontam para as fontes. Depois de alinhar o macOS, rodar `python -m scripts.impressao.comparar` (PR #136) e esperar o diff zerado no texto do canvas e no DOMRect.

## Opções para o dono

1. **Mesmo macOS nos dois Macs** (recomendada): subir o Mac do 15.6.1 para o 26.6.2, atualizar sempre juntos, provar com o comparador. Custo: uma atualização e uma regra de operação.
2. **Opção 1 e mais um pedido à CloakHQ**: perguntar se há ou haverá um jeito de fixar o texto entre versões do macOS. É publicação externa; resposta incerta.
3. **Aceitar a diferença**: registrar o texto do canvas e o DOMRect como diferença conhecida da #134 quando os Macs estiverem em versões diferentes. Custo zero; o revezamento continua visível.
4. **Navegador próprio** (não recomendada): Chromium ou ungoogled-chromium com patch de texto. Custo alto e contínuo, perde o CloakBrowser, e o canvas resultante é improvável para um Mac.
5. **Contêiner Linux com persona macOS** (não recomendada): independe do macOS, mas aparece como máquina virtual, depende de copiar fontes da Apple e muda o produto no Mac.
