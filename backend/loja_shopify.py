from __future__ import annotations

import re
import time
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from .informacoes_usuario_routes import ShopifyApp
from .loja_infoprodutos import ErroLoja

VERSAO = "2026-10"
DOMINIO = re.compile(r"[a-z0-9][a-z0-9-]{0,62}\.myshopify\.com")
PRODUTO = """
query($id:ProductIdentifierInput!){
  productByIdentifier(identifier:$id){
    id handle vendor status media(first:1){nodes{id status}}
    variants(first:2){nodes{price inventoryItem{requiresShipping}}}
  }
}"""
RASCUNHO = """
mutation($item:ProductSetInput!,$id:ProductSetIdentifiers){
  productSet(input:$item,identifier:$id,synchronous:true){
    product{id handle status variants(first:2){nodes{price inventoryItem{requiresShipping}}}}
    userErrors{message code}
  }
}"""


def dominio_app(valor: str) -> str:
    dominio = valor.strip().lower().removeprefix("https://").rstrip("/")
    if not DOMINIO.fullmatch(dominio):
        raise ErroLoja("Em Logins → Shopify → Aplicativos → API online, use o domínio original .myshopify.com.")
    return dominio


class CredencialLojaRecusada(ErroLoja):
    pass


class LojaShopify:
    def __init__(self, cliente: httpx.Client, app: ShopifyApp, *, token: str = ""):
        self.cliente = cliente
        self.host = f"https://{dominio_app(app.domain)}"
        if token:
            self.token = token
            return
        resposta = self._post(self.host + "/admin/oauth/access_token", data={
            "grant_type": "client_credentials",
            "client_id": app.client_id.strip(),
            "client_secret": app.client_secret.strip(),
        })
        try:
            self.token = resposta.json()["access_token"]
            if not isinstance(self.token, str) or not self.token.strip():
                raise ValueError
        except (ValueError, KeyError, TypeError):
            raise CredencialLojaRecusada("A Shopify não devolveu um token válido para o app API online.") from None

    def _post(self, url: str, operacao="Autenticação", **opcoes) -> httpx.Response:
        try:
            resposta = self.cliente.post(url, **opcoes)
            resposta.raise_for_status()
            return resposta
        except httpx.HTTPStatusError as erro:
            status = erro.response.status_code
            motivo = {400: "Requisição inválida", 401: "Autenticação recusada", 403: "Acesso negado",
                      404: "Destino não encontrado", 413: "Arquivo grande demais", 429: "Limite de chamadas"}
            tipo = CredencialLojaRecusada if status == 401 or operacao == "Autenticação" and status in (400, 403) else ErroLoja
            raise tipo(f"{operacao}: {motivo.get(status, 'Falha na solicitação')} (HTTP {status}).") from None
        except httpx.HTTPError:
            raise ErroLoja(f"{operacao}: falha de conexão com a Shopify.") from None

    def consulta(self, query: str, campo: str, variaveis: dict | None = None):
        resposta = self._post(
            self.host + f"/admin/api/{VERSAO}/graphql.json",
            operacao=campo, headers={"X-Shopify-Access-Token": self.token},
            json={"query": query, "variables": variaveis or {}},
        )
        try:
            json_ = resposta.json()
            if json_.get("errors"):
                codigo = json_["errors"][0].get("extensions", {}).get("code")
                motivo = "Confira as permissões do app API online." if codigo == "ACCESS_DENIED" else "A operação GraphQL falhou."
                if campo in ('themeCreate', 'themePublish') and codigo == 'ACCESS_DENIED':
                    motivo = 'Verifique write_themes e a autorização especial da Shopify para alterar temas.'
                raise ErroLoja(f"Shopify · {campo}: {motivo} ({codigo or 'GraphQL'})")
            dados = json_["data"][campo]
            if isinstance(dados, dict) and dados.get("userErrors"):
                erros = "; ".join(str(x.get("message", "")) for x in dados["userErrors"])
                seguro = re.sub(r'https?://\S+|\b[\w-]{32,}\b', '[omitido]', erros.replace(self.token, '[omitido]'))
                raise ErroLoja(f"Shopify · {campo}: {seguro[:340]}")
            return dados
        except (ValueError, KeyError, TypeError, AttributeError):
            raise ErroLoja("A Shopify devolveu uma resposta inesperada.") from None

    def enviar(self, arquivo: Path, recurso: str, mime: str) -> str:
        staged = self.consulta(
            """mutation($input:[StagedUploadInput!]!){
              stagedUploadsCreate(input:$input){
                stagedTargets{url resourceUrl parameters{name value}} userErrors{message}
              }
            }""", "stagedUploadsCreate",
            {"input": [{"resource": recurso, "filename": arquivo.name, "mimeType": mime,
                        "httpMethod": "POST", "fileSize": str(arquivo.stat().st_size)}]},
        )
        if not staged.get("stagedTargets"):
            raise ErroLoja("A Shopify não retornou um destino para o arquivo.")
        destino = staged["stagedTargets"][0]
        if urlsplit(destino["url"]).scheme != "https" or urlsplit(destino["resourceUrl"]).scheme != "https":
            raise ErroLoja("A Shopify não retornou um destino HTTPS para o arquivo.")
        campos = [(p["name"], (None, p["value"])) for p in destino["parameters"]]
        with arquivo.open("rb") as fonte:
            self._post(destino["url"], operacao=f"Envio de {arquivo.name}", files=[*campos, ("file", (arquivo.name, fonte, mime))])
        return destino["resourceUrl"]

    def produto(self, item: dict, marca: str, capa: Path) -> None:
        handle = {"handle": item["handle"]}
        existente = self.consulta(PRODUTO, "productByIdentifier", {"id": handle})
        if existente and (existente["vendor"] != marca or existente["status"] != "DRAFT"):
            raise ErroLoja("Já existe um produto ativo ou de outra marca com o mesmo identificador.")
        variantes = existente["variants"]["nodes"] if existente else []
        midia = existente["media"]["nodes"] if existente else []
        if (len(variantes) == 1 and not variantes[0]["inventoryItem"]["requiresShipping"]
            and float(variantes[0]["price"]) == item["variantes"][0]["preco"]
            and midia and midia[0]["status"] in ("PROCESSING", "READY", "UPLOADED")):
            return
        v = item["variantes"][0]
        variante = {
            "price": f"{v['preco']:.2f}",
            "optionValues": [{"optionName": "Title", "name": "Default Title"}],
            "inventoryItem": {"sku": v["sku"], "requiresShipping": False, "tracked": False},
        }
        if "comparar_com" in v:
            variante["compareAtPrice"] = f"{v['comparar_com']:.2f}"
        dados = {
            "title": item["titulo"], **handle, "descriptionHtml": item["descricao_html"],
            "vendor": marca, "productType": item["tipo"], "status": "DRAFT", "tags": ["digital-pdf"],
            "productOptions": [{"name": "Title", "values": [{"name": "Default Title"}]}],
            "variants": [variante],
        }
        if not midia or midia[0]["status"] == "FAILED":
            dados["files"] = [{"originalSource": self.enviar(capa, "IMAGE", "image/png"),
                              "contentType": "IMAGE", "alt": item["titulo"]}]
        resultado = self.consulta(RASCUNHO, "productSet", {"id": handle, "item": dados})
        produto = resultado.get("product") or {}
        variantes = produto.get("variants", {}).get("nodes", [])
        if produto.get("status") != "DRAFT" or len(variantes) != 1 or variantes[0]["inventoryItem"]["requiresShipping"]:
            raise ErroLoja("A Shopify não confirmou o produto em rascunho com uma variante sem frete.")

    def permissoes(self, *, publicar=False):
        app = self.consulta("{currentAppInstallation{accessScopes{handle}}}", "currentAppInstallation")
        faltam = {"write_products", "write_themes", "write_files", "write_publications"} - {
            item["handle"] for item in app["accessScopes"]
        }
        if publicar and not any(item['handle'] == 'write_legal_policies' for item in app['accessScopes']):
            faltam.add('write_legal_policies')
        if faltam:
            raise ErroLoja("Permissões ausentes na Shopify: " + ", ".join(sorted(faltam)))

    def _confirmar_tema(self, tema: str) -> str:
        for tentativa in range(20):
            if tentativa:
                time.sleep(2)
            estado = self.consulta(
                """query($id:ID!){theme(id:$id){
                  id role processing processingFailed files(first:10){nodes{filename}}
                }}""", "theme", {"id": tema},
            )
            if estado and estado.get('processingFailed'):
                raise ErroLoja('A Shopify não conseguiu importar o ZIP. Confira o tema na biblioteca de temas.')
            if estado and not estado["processing"]:
                if not estado["files"]["nodes"]:
                    raise ErroLoja("A Shopify terminou a importação do tema sem arquivos. Consulte a página Temas.")
                return estado["id"]
        raise ErroLoja("A Shopify ainda está processando o tema. Tente novamente para confirmar a prévia.")

    def tema(self, nome: str, arquivo: Path, *, somente_existente=False) -> str:
        cursor = None
        while True:
            temas = self.consulta(
                """query($cursor:String){themes(first:50,after:$cursor){
                  nodes{id name} pageInfo{hasNextPage endCursor}
                }}""", "themes", {"cursor": cursor},
            )
            for tema in temas["nodes"]:
                if tema["name"] == nome:
                    return self._confirmar_tema(tema["id"])
            if not temas["pageInfo"]["hasNextPage"]:
                break
            cursor = temas["pageInfo"]["endCursor"]
        if somente_existente:
            raise ErroLoja('Tema original não encontrado na Shopify. Nenhum tema novo foi criado.')
        source = self.enviar(arquivo, "FILE", "application/zip")
        resposta = self.consulta(
            """mutation($source:URL!,$name:String!){themeCreate(source:$source,name:$name,role:UNPUBLISHED){
              theme{id name role} userErrors{message}
            }}""", "themeCreate", {"source": source, "name": nome},
        )
        if not resposta.get("theme") or resposta["theme"]["role"] != "UNPUBLISHED":
            raise ErroLoja("A Shopify não confirmou o tema em prévia.")
        return self._confirmar_tema(resposta["theme"]["id"])
