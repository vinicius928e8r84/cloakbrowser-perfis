# Impressão digital igual nos dois Macs

O mesmo perfil tem de parecer o mesmo aparelho em qualquer Mac do compartilhamento (issue 134). Este roteiro mede o que um site vê e compara um Mac com o outro.

## O que o perfil fixa

- Densidade da tela (`device_scale_factor`): gravada no perfil quando ele nasce (2 num perfil de macOS, 1 num de Windows) e forçada ao abrir (`--force-device-scale-factor`). Viaja com o perfil pelo compartilhamento.
- Perfis que já existiam recebem o valor do sistema deles na primeira abertura do Manager novo.
- No Docker (visualização por VNC) a densidade não é forçada.
- Profundidade de cor (`screen.colorDepth` e `pixelDepth`): o Manager instala, ao abrir o perfil, um script que a fixa pelo sistema do perfil (30 no macOS, 24 no Windows). Sem isso, a página via 30 num Mac e 24 em outro, conforme o monitor onde a janela caía. No Docker não é instalado.

## Medir num Mac

Com o perfil aberto pelo Manager, na pasta do Manager (o endereço de depuração é o `cdp_url` que a API do perfil mostra):

```bash
.venv/bin/python -m scripts.impressao.coletar --rotulo mac1 --cdp http://127.0.0.1:PORTA
```

Sem `--cdp`, o comando mostra um endereço local para abrir à mão numa aba do navegador do perfil. O arquivo `inventarios/inventario-mac1.json` guarda, por item, o valor e o hash. Ele traz o IP público e o IP local do Mac: não vai para o repositório nem para o chat.

Itens: tela (com `devicePixelRatio`), janela, preferências (claro/escuro, movimento), canvas, WebGL, áudio, fontes, idioma, fuso, hardware (núcleos, memória, agente), mídia, permissões, WebRTC, rede (IP público) e cabeçalhos. A janela é só informativa: o tamanho da aba muda com o Mac e não reprova.

## Comparar

Copie o arquivo de um Mac para o outro e rode:

```bash
.venv/bin/python -m scripts.impressao.comparar inventarios/inventario-mac1.json inventarios/inventario-mac2.json
```

Sai com 0 e "DIFF ZERADO" quando todos os itens têm o mesmo hash; com 1 e a lista de chaves que mudaram quando algum difere.

## O que a prova nos dois Macs mostrou

Medido com o CloakBrowser 158.0.8127.36.1, o mesmo perfil aberto no MacBook Air do dono (macOS 15.6.1, tela única) e no Mac do sócio (macOS 26.6.2, três telas):

- Igual nos dois: tela (densidade 2 e profundidade 30), áudio, fontes, idioma, fuso, hardware, mídia, permissões, preferências, WebGL, WebRTC (sem proxy), bateria e cabeçalhos.
- Diferente: o texto do canvas (Arial e Times New Roman, a medida de texto do DOMRect no CreepJS) e o IP público. O retângulo, o círculo, o emoji e a transparência do canvas saem iguais. O texto é rasterizado pelo CoreText de cada macOS e muda entre as duas versões, com os mesmos arquivos de fonte; desligar o canvas acelerado, o LCD e o posicionamento subpixel (`launch_args`) mudou o hash nos dois Macs, mas não o igualou.
- O IP público muda porque cada Mac sai pela sua internet. Só um proxy no perfil iguala; a prova com proxy ainda não foi feita.
- No CreepJS o FP ID saiu igual nos dois Macs.
