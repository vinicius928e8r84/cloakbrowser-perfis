import base64
import json
import subprocess
import time

DURACAO = 540
ATRASO = 60


class ErroDeAssinatura(Exception):
    pass


def em_base64(dados):
    return base64.urlsafe_b64encode(dados).rstrip(b"=").decode("ascii")


def em_json(dados):
    return em_base64(json.dumps(dados, separators=(",", ":")).encode("utf-8"))


def jwt_do_app(app_id, chave, agora=None):
    agora = int(time.time() if agora is None else agora)
    cabecalho = em_json({"alg": "RS256", "typ": "JWT"})
    corpo = em_json({"iat": agora - ATRASO, "exp": agora + DURACAO, "iss": str(app_id)})
    texto = f"{cabecalho}.{corpo}"
    resposta = subprocess.run(
        ["openssl", "dgst", "-sha256", "-sign", str(chave)], input=texto.encode("ascii"), capture_output=True, check=False
    )
    if resposta.returncode != 0 or not resposta.stdout:
        raise ErroDeAssinatura("o openssl não conseguiu assinar com a chave do App (chave inválida ou openssl ausente)")
    return f"{texto}.{em_base64(resposta.stdout)}"
