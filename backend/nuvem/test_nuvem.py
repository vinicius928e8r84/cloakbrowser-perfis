import os
from concurrent.futures import ThreadPoolExecutor
import secrets
import sqlite3

from fastapi.testclient import TestClient
from cryptography.exceptions import InvalidTag
import pytest

from .. import pessoas, sessoes
from . import operacao, perfis
from .app import criar
from .banco import Banco

ORIGEM = "https://web.test"


@pytest.fixture
def base(tmp_path):
    chave = tmp_path / "chave"
    chave.touch(mode=0o600)
    chave.write_bytes(os.urandom(32))
    db = Banco(tmp_path / "dados", chave)
    senha = secrets.token_urlsafe()
    with db.abrir() as c:
        cadastros = {n: pessoas.criar(c, n, n + "@" + "example.test", p, senha)
                     for n, p in [("a", "admin"), ("b", "admin"), ("c", "fundador"), ("d", "essencial")]}
    publico = criar(db, ORIGEM)
    adm = criar(db, ORIGEM, True)

    def cliente(nome=None, privado=False):
        cli = TestClient(adm if privado else publico, base_url=ORIGEM, headers={"Origin": ORIGEM, "X-Clocap": "web"})
        if nome:
            resposta = cli.post("/v1/sessao", json={"email": cadastros[nome]["email"],
                                "senha": senha, "aparelho": "Teste", "manter": True})
            assert resposta.status_code == 200
        return cli
    cliente.senha = senha
    return db, cliente, cadastros


def reservar(cli, url):
    r = cli.post(url + "/abrir", json={})
    assert r.status_code == 200
    return {k: r.json()[k] for k in ("reserva","base")}


def test_sessao(base):
    db, cli, pessoas = base
    a, b = cli("a"), cli("a")
    assert cli().get("/v1/painel").status_code == 401
    assert a.get("/v1/administracao").status_code == 404
    assert a.post("/v1/perfis", json={"nome": "x"}, headers={"Origin":"https://outro.test"}).status_code == 403
    sid = next(d["id"] for d in a.get("/v1/dispositivos").json() if not d["atual"])
    assert cli("b").delete("/v1/dispositivos/"+sid).status_code == 404
    assert a.delete("/v1/dispositivos/"+sid).status_code == 200
    assert b.get("/v1/painel").status_code == 401
    with db.abrir() as c:
        assert sessoes.listar(c, pessoas["a"]["id"])
    assert a.delete("/v1/sessao").status_code == 200
    assert a.get("/v1/sessao").status_code == 401


def test_isolamento_grupo_e_revogacao(base):
    _, cli, ps = base
    a,b = cli("a"), cli("b")
    gid = a.post("/v1/grupos", json={"nome":"Suporte"}).json()["id"]
    url = "/v1/perfis/" + a.post("/v1/perfis", json={"nome":"Um", "grupo":gid}).json()["id"]
    assert not b.get("/v1/painel").json()["perfis"]
    assert b.get(url+"/versoes").status_code == 404
    assert b.post("/v1/perfis", json={"nome":"Falso","grupo":gid}).status_code == 404
    membros = "/v1/grupos/"+gid+"/membros"
    for nivel in ("ver","editar"):
        assert a.put(membros, json={"email":ps["b"]["email"],"nivel":nivel}).status_code == 200
        if nivel == "ver":
            assert b.get("/v1/painel").json()["perfis"][0]["nome"] == "Um"
            assert b.post(url+"/abrir",json={}).status_code == 403
    r = reservar(b, url)
    assert a.delete(membros+"/"+ps["b"]["id"]).status_code == 200
    assert b.put(url, json={**r,"dados":{"nome":"Dois"}}).status_code == 404
    assert reservar(a,url)["base"] == 1


def test_duas_sessoes_e_concorrencia(base):
    db, cli, _ = base
    par = [cli("a"),cli("a")]
    url = "/v1/perfis/" + par[0].post("/v1/perfis",json={"nome":"Equipe"}).json()["id"]
    with ThreadPoolExecutor(max_workers=2) as fila:
        resultados = list(fila.map(lambda c:c.post(url+"/abrir",json={}),par))
    assert sorted(r.status_code for r in resultados) == [200,409]
    pos = next(i for i,r in enumerate(resultados) if r.status_code == 200)
    a,b = par[pos],par[1-pos]
    obj = resultados[pos].json()
    r = {"base":1,"reserva":obj["reserva"]}
    assert b.post(url+"/liberar",json=r).status_code == 409
    assert a.post(url+"/renovar",json=r).status_code == 200
    with db.abrir() as c:
        c.execute("UPDATE fichas SET vence=0")
    nova = reservar(b,url)
    assert a.put(url,json={**r, "dados":{"nome":"Antigo"}}).status_code == 409
    assert b.put(url,json={**nova, "dados":{"nome":"Atual"}}).json()["atual"] == 2
    assert a.get("/v1/painel").json()["perfis"][0]["nome"] == "Atual"


def test_arquivo_e_versoes(base):
    db, cli, _ = base
    a = cli("a")
    url = "/v1/perfis/" + a.post("/v1/perfis",json={"nome":"Anterior"}).json()["id"]
    r = reservar(a,url)
    conteudo = os.urandom(4096)
    envio = a.put(url+"/pacote?base=1",headers={"reserva":r["reserva"], "Content-Type":"application/octet-stream"},
                  content=conteudo)
    assert envio.status_code == 200
    assert a.get(url+"/pacote").content == conteudo
    assert cli("b").get(url+"/pacote").status_code == 404
    assert a.post(url+"/versoes/1/restaurar",json=reservar(a,url)).json()["atual"] == 3
    assert a.get(url+"/pacote").status_code == 404
    assert a.get(url+"/pacote?n=2").content == conteudo
    with db.abrir() as c:
        assert conteudo not in c.execute("SELECT dados FROM pacotes").fetchone()[0]
    assert len(a.get(url+"/versoes").json()) == 3


def test_plano_e_escopo(base,monkeypatch):
    _,cli,ps = base
    a, admin = cli("d"),cli("c",True)
    assert admin.get("/v1/administracao").status_code == 200
    assert admin.get("/v1/painel").status_code == 404
    assert a.post("/v1/grupos",json={"nome":"Usos"}).status_code == 403
    monkeypatch.setattr(perfis,"COTA",10)
    assert a.post("/v1/perfis",json={"nome":"Limite"}).status_code == 409
    assert not a.get("/v1/painel").json()["perfis"]
    assert admin.put("/v1/administracao/contas/"+ps["d"]["id"],
                     json={"ativo":True,"plano":"plus","ate":"2000-01-01"}).status_code == 200
    assert a.get("/v1/painel").status_code == 401


def test_backup(base,tmp_path):
    db,cli,_ = base
    cli("a").post("/v1/perfis",json={"nome":"Projeto"})
    arquivo = operacao.copiar(db)
    destino = tmp_path/"outra"
    operacao.restaurar(db, arquivo, destino)
    with sqlite3.connect(destino/db.arquivo.name) as c:
        assert c.execute("SELECT count(*) FROM fichas").fetchone()[0] == 1
        assert not c.execute("SELECT id FROM sessions WHERE revogada_em IS NULL").fetchall()
    with pytest.raises(FileExistsError):
        operacao.restaurar(db, arquivo, destino)
    corrompido = tmp_path/"corrompido"
    corrompido.write_bytes(arquivo.read_bytes()[:-1])
    with pytest.raises((InvalidTag,ValueError)):
        operacao.restaurar(db,corrompido,tmp_path/"recusada")


def test_fundador_isolado_do_pro(base):
    _,cli,ps = base
    privado = cli(privado=True)
    r = privado.post("/v1/sessao",json={"email":ps["a"]["email"],"senha":cli.senha,"aparelho":"Teste"})
    assert r.status_code == 401
    publico = cli("c")
    privado.cookies.set("__Host-clocap_fundador",publico.cookies.get("__Host-clocap_nuvem"))
    assert privado.get("/v1/administracao").status_code == 401
    assert cli("c",True).get("/v1/administracao").status_code == 200


def test_limite_de_login_e_origem(base):
    db,cli,ps = base
    with pytest.raises(ValueError):
        criar(db,"http://portal.test")
    c = cli()
    for i in range(11):
        r = c.post("/v1/sessao",json={"email":ps["a"]["email"],"senha":secrets.token_urlsafe(),"aparelho":"Teste"})
        assert r.status_code == (401 if i < 10 else 429)
    assert c.get("/v1/saude",headers={"Host":"diferente.test"}).status_code == 400


def test_recusar_historico_pessoal_anterior_ao_grupo(base):
    _,cli,ps = base
    a,b = cli("a"),cli("b")
    g = a.post("/v1/grupos", json={"nome":"Grupo"}).json()["id"]
    assert a.put("/v1/grupos/"+g+"/membros",json={"email":ps["b"]["email"],"nivel":"editar"}).status_code == 200
    url = "/v1/perfis/"+a.post("/v1/perfis",json={"nome":"Cadastro"}).json()["id"]
    r = reservar(a,url)
    assert a.put(url+"/pacote?base=1",headers={"reserva":r["reserva"],"Content-Type":"application/octet-stream"},
                 content=b"versao anterior").status_code == 200
    assert a.post(url+"/versoes/1/restaurar",json=reservar(a,url)).status_code == 200
    assert a.put(url,json={**reservar(a,url),"dados":{"nome":"Atual","grupo":g}}).status_code == 200
    assert b.get(url+"/pacote?n=2").status_code == 403
    assert [r["numero"] for r in b.get(url+"/versoes").json()] == [4]
    assert b.post(url+"/versoes/2/restaurar",json=reservar(b,url)).status_code == 403
