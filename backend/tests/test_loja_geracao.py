from __future__ import annotations

import base64
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend import loja_geracao_routes as rotas
from backend import loja_infoprodutos as info
from backend import loja_vitrine
from backend.informacoes_usuario_routes import (
    InformacoesUsuario,
    StoreGeneration,
    StoreInfo,
    StoreProduct,
)

PERFIL = "9d75ffa9-283d-42a5-821f-d1afb5f77730"
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+tO2kAAAAASUVORK5CYII=")


def plano_teste() -> dict:
    return {
        "marca": {
            "generated_brand": "Field and Folio", "generated_niche": "Nature journalling",
            "slogan": "Notice the details", "short_description": "Practical nature journals.",
            "about": "Make room for observation.", "logo_brief": "A book and a leaf.",
            "seo_title": "Field and Folio", "seo_description": "Guidebooks for nature journalling.",
            "primary_color": "#133F33", "accent_color": "#EFC682", "background_color": "#FAF8F4",
            "text_color": "#18231C", "secondary_colors": ["#46846C"],
        },
        "produtos": [{
            "titulo": f"Field notes {i + 1}", "subtitulo": "A journal for your next walk",
            "descricao": ["Use a notebook to organise observations.", "Follow the exercises in this PDF."],
            "capitulos": [f"Observation {j + 1}" for j in range(8 if i < 5 else (3 if i == 7 else 0))],
            "capa": "Illustrated leaves laid out beside a notebook.",
        } for i in range(8)],
        "rotulos": {k: k.title() for k in info.Rotulos.model_fields},
        "faq": [{"pergunta": f"Question {i + 1}", "resposta": "An answer."} for i in range(3)],
        "redes": [{"titulo": f"Post {i + 1}", "legenda": "Take notes on your walk.",
                   "hashtags": ["#naturejournalling", "#fieldnotes"], "imagem": "A field notebook."} for i in range(9)],
        "banner": "Notebook on a desk by the window.",
    }


def capitulos_teste(quantidade: int) -> dict:
    return {"capitulos": [{
        "paragrafos": [
            ("Before you try to name a plant, make a sketch from one angle. Compare the outline with what "
             "you see from a second angle and note what changed. Mark the date, the scale and the light. ") * 4,
        ] * 5,
        "checklist": ["Find a clear view.", "Note the date.", "Draw the outline.", "Compare two angles."],
        "exercicio": "Sketch the same leaf from two positions and compare your notes.",
    } for _ in range(quantidade)]}


class GeracaoDeLojaTest(TestCase):
    def test_precos_e_especificacao(self):
        loja = StoreInfo()
        pedidos = info.especificar(loja)
        self.assertEqual([p.preco for p in pedidos], [20, 40, 40, 60, 80, 100, 150, 200])
        catalogo = info.catalogo(info.Plano.model_validate(plano_teste()), loja, pedidos, "teste")
        self.assertEqual([len(p["inclui"]) for p in catalogo[-3:]], [3, 4, 5])
        self.assertEqual([p["variantes"][0]["comparar_com"] for p in catalogo[-3:]], [120, 200, 240])
        personalizado = StoreInfo(use_default_products=False, product_catalog=[
            StoreProduct(id="1", kind="Planilha", price="20", quantity=2),
            StoreProduct(id="2", kind="combo", price="100"),
        ])
        with self.assertRaisesRegex(info.ErroLoja, "soma"):
            info.especificar(personalizado)

    def test_token_e_obrigatorio_e_pacote_nao_envia_dados_pessoais(self):
        app = FastAPI()
        app.include_router(rotas.router)
        dados = InformacoesUsuario(
            first_name="Dado privado", ssn="Identificador fictício", company_name="Field Services",
            store_generation=StoreGeneration(
                enabled=True, category="info", format="checkout", platform="shopify",
                store_info=StoreInfo(use_defaults=False, language="en", market="GB", currency="GBP", timezone="Europe/London"),
            ),
        )
        comandos = []

        def responder(_chave, _modelo, provedor, _sistema, mensagens, **_opcoes):
            pedido = json.loads(mensagens[0]["content"])
            esperado = ("venice", "llm") if "escrever" in pedido else ("openai", "gpt-5.4-mini")
            self.assertEqual((provedor, _modelo), esperado)
            self.assertEqual(_chave, f"chave-{provedor}")
            comandos.append(pedido)
            return json.dumps(capitulos_teste(len(pedido["escrever"])) if "escrever" in pedido else plano_teste())

        def pdfs_ficticios(pasta, _plano, itens, *_):
            for produto in itens:
                info.gravar(pasta / "LOJA" / "PRODUTOS" / "PDFS" / f"{produto['handle']}.pdf", b"%PDF-1.4\n")

        with (
            TemporaryDirectory() as temporario,
            patch.object(rotas.database, "DATA_DIR", Path(temporario)),
            patch.object(rotas.database, "get_profile", return_value={"id": PERFIL, "name": "Perfil teste"}),
            patch.object(rotas.catalogo, "extras_de", return_value={PERFIL: {}}),
            patch.object(rotas, "carregar", return_value=dados),
            patch.object(rotas, "LojaShopify") as loja_shopify,
            patch.object(rotas.modelos_da_ia, "chave_do_provedor", side_effect=lambda origem: f"chave-{origem}"),
            patch.object(rotas.modelos_da_ia, "escolhas", return_value={
                "imagem": "venice:gpt-image-2-5-flare", "arquivos": "venice:llm",
            }),
            patch.object(info.gostos_ia, "responder", side_effect=responder),
            patch.object(rotas, "gerar_png", return_value=(PNG, "modelo-ficticio")) as imagens,
            patch.object(loja_vitrine, "carregar_limpador", return_value=lambda _: True),
            patch.object(loja_vitrine, "navegador", return_value="chrome-test"),
            patch.object(loja_vitrine, "pdfs", side_effect=pdfs_ficticios),
        ):
            skill = Path(temporario) / "skill"
            gerador = skill / "scripts" / "gerar_politicas.py"
            gerador.parent.mkdir(parents=True)
            gerador.write_text(
                "import sys\n"
                "from pathlib import Path\n"
                "saida = Path(sys.argv[3]) / 'SHOPIFY'\n"
                "saida.mkdir(parents=True)\n"
                "(saida.parent / 'UK.md').write_bytes(Path(sys.argv[1]).read_bytes())\n"
                "(saida / 'SHIPPING_POLICY.html').write_text('Politica de teste', encoding='utf-8')\n",
                encoding="utf-8",
            )
            with patch.dict("os.environ", {"CLOAKBROWSER_LOJA_SKILL": str(skill)}):
                cliente = TestClient(app, base_url="http://localhost", client=("127.0.0.1", 50001))
                rota = f"/api/profiles/{PERFIL}/store-generation"
                self.assertEqual(cliente.get(rota).json()["etapa"], "idle")
                recusado = cliente.post(rota)
                self.assertEqual(recusado.status_code, 409)
                self.assertEqual(recusado.json()["detail"]["reason"], "token_loja_online")
                loja_shopify.assert_not_called()
                imagens.assert_not_called()
                dados.logins = rotas.InformacoesUsuario.model_validate({"logins": {"shopify": {"apps": {
                    "online_store": {"domain": "teste.myshopify.com", "access_token": "ficticio"}
                }}}}).logins
                loja_shopify.return_value.consulta.side_effect = lambda query, campo: (
                    {"id": "loja"} if query == "{shop{id}}" else {"currencyCode": "GBP"}
                )
                loja_shopify.return_value.token = "ficticio"
                loja_shopify.return_value.host = "https://teste.myshopify.com"
                loja_shopify.return_value.tema.return_value = "gid://shopify/OnlineStoreTheme/1"
                self.assertEqual(cliente.post(rota).status_code, 202)
            estado = cliente.get(rota).json()
            self.assertEqual(estado["etapa"], "ready", estado)
            self.assertEqual(estado["shopify"], "pronto")
            arquivos = cliente.get(rota + '/arquivos').json()
            pdfs = [a for a in arquivos if a['nome'].endswith('.pdf')]
            self.assertEqual(len(pdfs), 8)
            self.assertEqual(pdfs[0]['pastas'][-2:], ['Produtos', 'PDFs'])
            self.assertTrue(cliente.get(rota + '/arquivos/' + pdfs[0]['id']).content.startswith(b'%PDF'))
            self.assertEqual(cliente.get(rota + '/arquivos/desconhecido').status_code, 404)
            self.assertEqual(cliente.post(rota + '?publicar=antiga').status_code, 409)
            loja_shopify.return_value.tema.side_effect = info.ErroLoja('Envio recusado (HTTP 403).')
            publicar = rota + '?publicar=' + estado['versao']
            self.assertEqual(cliente.post(publicar).status_code, 202)
            self.assertEqual(cliente.get(rota).json()['shopify'], 'rascunhos')
            logs = rotas.processos_perfil.ler(PERFIL)['shopify_checkout_info']['tema']['logs']
            self.assertEqual(logs[-1]['estado'], 'erro')
            self.assertIn('403', logs[-1]['mensagem'])
            loja_shopify.return_value.tema.side_effect = None
            with (patch.object(rotas.loja_publicacao, 'publicar_produtos') as produtos,
                  patch.object(rotas.loja_publicacao, 'publicar_tema') as tema):
                self.assertEqual(cliente.post(publicar).status_code, 202)
                self.assertEqual(cliente.get(rota).json()['shopify'], 'publicado')
                self.assertEqual(cliente.post(publicar).json()['shopify'], 'publicado')
                produtos.assert_called_once()
                tema.assert_called_once()
            self.assertEqual(loja_shopify.return_value.produto.call_count, 8)
            self.assertEqual(len(estado["produtos"]), 8)
            self.assertEqual(imagens.call_count, 17)
            self.assertEqual({c.kwargs["configuracao"] for c in imagens.call_args_list}, {
                ("chave-venice", "gpt-image-2-5-flare", "venice"),
            })
            self.assertEqual(cliente.post(rota).json()["etapa"], "ready")
            self.assertEqual(imagens.call_count, 17)
            self.assertNotIn("Dado privado", str(comandos))
            self.assertNotIn("Identificador fictício", str(comandos))
            self.assertNotIn("Field Services", str(comandos))
            self.assertTrue(all(c.get("currency") == "GBP" for c in comandos))
            primeiro = estado["produtos"][0]["handle"]
            pdf = cliente.get(f"{rota}/pdfs/{primeiro}")
            self.assertEqual(pdf.headers["content-type"], "application/pdf")
            pacote = cliente.get(f"{rota}/pacote")
            arquivo = Path(temporario) / "teste.zip"
            arquivo.write_bytes(pacote.content)
            with ZipFile(arquivo) as zipado:
                self.assertIsNone(zipado.testzip())
                nomes = zipado.namelist()
                self.assertIn("LOJA/TEMA/tema-shopify.zip", nomes)
                self.assertIn("LOJA/POLITICAS/UK/SHOPIFY/SHIPPING_POLICY.html", nomes)
                self.assertEqual(sum(n.endswith(".pdf") for n in nomes), 8)
                self.assertNotIn(b"Identificador fict", zipado.read("LOJA/POLITICAS/UK/UK.md"))

    def test_shopify_mantem_nova_variante_digital_em_rascunho_e_reusa_o_handle(self):
        import httpx

        from backend.informacoes_usuario_routes import ShopifyApp
        from backend.loja_shopify import LojaShopify

        enviados = []
        existentes = []

        def resposta(pedido):
            if pedido.url.path.endswith("/access_token"):
                return httpx.Response(200, json={"access_token": "token-ficticio"})
            if pedido.url.host == "storage.example.com":
                self.assertNotIn("X-Shopify-Access-Token", pedido.headers)
                return httpx.Response(201)
            dados = json.loads(pedido.content)
            query = dados["query"]
            if "productByIdentifier" in query:
                return httpx.Response(200, json={"data": {"productByIdentifier": existentes[0] if existentes else None}})
            if "stagedUploadsCreate" in query:
                return httpx.Response(200, json={"data": {"stagedUploadsCreate": {"stagedTargets": [{
                    "url": "https://storage.example.com/upload", "resourceUrl": "https://storage.example.com/asset",
                    "parameters": [{"name": "key", "value": "file"}],
                }], "userErrors": []}}})
            item = dados["variables"]["item"]
            enviados.append(item)
            variantes = [{"price": item["variants"][0]["price"],
                          "inventoryItem": {"requiresShipping": item["variants"][0]["inventoryItem"]["requiresShipping"]}}]
            produto = {"id": "gid://shopify/Product/1", "handle": item["handle"],
                       "vendor": item["vendor"], "status": item["status"], "variants": {"nodes": variantes},
                       "media": {"nodes": [{"id": "media-test", "status": "READY"}]}}
            existentes.append(produto)
            return httpx.Response(200, json={"data": {"productSet": {"product": produto, "userErrors": []}}})

        produto = {
            "handle": "campo-e-folio", "titulo": "Field Notes", "descricao_html": "<p>PDF guide.</p>",
            "tipo": "Digital guide", "variantes": [{"sku": "FF-01", "preco": 20}],
        }
        with TemporaryDirectory() as temp, httpx.Client(transport=httpx.MockTransport(resposta)) as cliente:
            capa = Path(temp) / "capa.png"
            capa.write_bytes(PNG)
            shopify = LojaShopify(cliente, ShopifyApp(domain="loja-teste.myshopify.com", client_id="id", client_secret="ficticio"))
            shopify.produto(produto, "Field and Folio", capa)
            shopify.produto(produto, "Field and Folio", capa)

        self.assertEqual(len(enviados), 1)
        self.assertEqual(enviados[0]["status"], "DRAFT")
        self.assertFalse(enviados[0]["variants"][0]["inventoryItem"]["requiresShipping"])
