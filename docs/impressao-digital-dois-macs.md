# Impressão digital igual nos dois Macs

O mesmo perfil tem de parecer o mesmo aparelho em qualquer Mac do compartilhamento (issue 134). Este roteiro mede o que um site vê e compara um Mac com o outro.

## O que o perfil fixa

- Densidade da tela (`device_scale_factor`): gravada no perfil quando ele nasce (2 num perfil de macOS, 1 num de Windows) e forçada ao abrir (`--force-device-scale-factor`). Viaja com o perfil pelo compartilhamento.
- Perfis que já existiam recebem o valor do sistema deles na primeira abertura do Manager novo.
- No Docker (visualização por VNC) a densidade não é forçada.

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
