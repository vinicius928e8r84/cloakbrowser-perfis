import os
from concurrent.futures import ThreadPoolExecutor
import secrets
import sqlite3

from fastapi.testclient import TestClient
from cryptography.exceptions import InvalidTag
import pytest

from .. import pessoas, sessoes
from . import operacao, perfis, privado, app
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

    def cliente(nome=None):
        cli = TestClient(publico, base_url=ORIGEM, headers={"Origin": ORIGEM, "X-Clocap": "web"})
        if nome:
            resposta = cli.post("/v1/sessao", json={"email": cadastros[nome]["email"],
                                "senha": senha, "aparelho": "Teste", "manter": True})
            assert resposta.status_code == 200
            cli.inicial = resposta.json()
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
    db,cli,ps = base
    a = cli("d")
    assert a.inicial["papel"] == "essencial"
    assert a.get("/v1/administracao").status_code == 404
    assert a.get("/v1/painel").status_code == 200
    assert a.post("/v1/grupos",json={"nome":"Usos"}).status_code == 403
    monkeypatch.setattr(perfis,"COTA",10)
    assert a.post("/v1/perfis",json={"nome":"Limite"}).status_code == 409
    assert not a.get("/v1/painel").json()["perfis"]
    ajuste = privado.Plano(ativo=True, plano="plus", ate="2000-01-01")
    privado.definir(db, ps["d"]["id"], ajuste)
    resposta = cli().post("/v1/sessao", json={"email": ps["d"]["email"], "senha": cli.senha, "aparelho": "Teste"})
    assert resposta.status_code == 401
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


def test_fundador_com_mesmo_acesso_de_cliente(base):
    db, cli, ps = base
    dono, comum = cli("c"), cli("a")
    for conta in (dono, comum):
        assert conta.inicial == conta.get("/v1/sessao").json()
        assert conta.inicial["papel"] == conta.inicial["plano"]["nome"] == "pro"
        assert "privado" not in conta.inicial
        assert conta.get("/v1/administracao").status_code == 404
        assert conta.put("/v1/administracao/contas/" + ps["d"]["id"],
                         json={"ativo":False,"plano":"plus","ate":None}).status_code == 404
    assert comum.post("/v1/perfis", json={"nome":"Restrito"}).status_code == 201
    assert dono.get("/v1/painel").json()["perfis"] == []
    assert dono.post("/v1/perfis", json={"nome":"Meu perfil"}).status_code == 201
    assert [p["nome"] for p in comum.get("/v1/painel").json()["perfis"]] == ["Restrito"]
    with db.abrir() as c:
        assert pessoas.obter(c, ps["c"]["id"])["papel"] == "fundador"
        assert pessoas.obter(c, ps["d"]["id"])["ativo"]


def test_sessoes_privadas_antigas_ficam_fora_do_site(base):
    db, cli, ps = base
    web = cli("c")
    with db.abrir() as c:
        token = sessoes.criar(c, ps["c"]["id"], "Sessão antiga")
        sid = sessoes.procurar(c, token)["sessao_id"]
        c.execute("INSERT INTO dispositivos VALUES (?,1)", (sid,))
    assert [d["atual"] for d in web.get("/v1/dispositivos").json()] == [True]
    assert web.delete("/v1/dispositivos/"+sid).status_code == 404
    outro = cli()
    for cookie in ("__Host-clocap_fundador", "__Host-clocap_nuvem"):
        outro.cookies.set(cookie, token)
        assert outro.get("/v1/sessao").status_code == 401
        assert outro.get("/v1/painel").status_code == 401
        assert outro.get("/v1/administracao").status_code == 404


def test_modo_privado_e_papel_enviado_nao_funcionam(base, monkeypatch):
    _, cli, ps = base
    monkeypatch.setenv("NUVEM_MODO", "privado")
    with pytest.raises(ValueError, match="cliente"):
        app.servidor()
    for extras in ({"papel":"fundador"}, {"privado":True}, {"admin":True}):
        acesso = cli()
        r = acesso.post("/v1/sessao", json={"email":ps["c"]["email"], "senha": cli.senha,
                                             "aparelho":"Teste", **extras})
        assert r.status_code == 422
        assert acesso.get("/v1/sessao").status_code == 401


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


REDE = "https://portal.equipe.ts.net:9443"


def par_de_conexoes(base, nome="c"):
    db, cli, contas = base
    publico = TestClient(criar(db, ORIGEM, outra=REDE), base_url=ORIGEM,
                         headers={"Origin": ORIGEM, "X-Clocap":"web"})
    rede = TestClient(criar(db, REDE, via="tailscale", outra=ORIGEM), base_url=REDE,
                      headers={"Origin": REDE, "X-Clocap":"web"})
    r = publico.post("/v1/sessao", json={"email":contas[nome]["email"],"senha":cli.senha,
                                          "aparelho":"Teste","manter":True})
    assert r.status_code == 200 and r.json()["papel"] == "pro"
    return publico, rede


def enviar(destino, origem, dados):
    return destino.post("/v1/conexao/receber", data=dados, headers={"Origin":origem}, follow_redirects=False)


def test_troca_mantem_dados_e_permissoes_sem_admin(base):
    web, rede = par_de_conexoes(base)
    assert web.post("/v1/perfis", json={"nome":"Projeto"}).status_code == 201
    assert rede.get("/v1/conexao/verificar", headers={"Origin":ORIGEM}).json()["via"] == "tailscale"
    assert web.get("/v1/conexao").json()["ativa"] == "servidor"
    assert rede.get("/v1/conexao/verificar", headers={"Origin":"https://outro.test"}).status_code == 403
    for de, para, origem, via in ((web, rede, ORIGEM, "tailscale"), (rede, web, REDE, "servidor")):
        codigo = de.post("/v1/conexao/trocar", json={}).json()
        assert enviar(para, "https://outro.test", codigo).status_code == 403
        r = enviar(para, origem, codigo)
        assert r.status_code == 303 and r.headers["location"] == "/#meu-perfil"
        assert "Max-Age=" in r.headers["set-cookie"]
        assert enviar(para, origem, codigo).status_code == 401
        assert de.get("/v1/sessao").status_code == 401
        assert para.get("/v1/sessao").json()["papel"] == "pro"
        conexao = para.get("/v1/conexao").json()
        assert conexao["ativa"] == conexao["preferida"] == via
        assert para.get("/v1/administracao").status_code == 404
        assert [p["nome"] for p in para.get("/v1/painel").json()["perfis"]] == ["Projeto"]
        assert len(para.get("/v1/dispositivos").json()) == 1


def test_usuario_pro_fica_no_servidor_https(base):
    _, cli, contas = base
    web, rede = par_de_conexoes(base, "a")
    assert web.get("/v1/conexao").json() == {
        "ativa": "servidor", "preferida": "servidor", "alternativa": None,
        "tailscale": False, "simulacao": False,
    }
    assert web.post("/v1/conexao/trocar", json={}).status_code == 403
    login = {"email": contas["a"]["email"], "senha": cli.senha, "aparelho": "Teste"}
    assert rede.post("/v1/sessao", json=login).status_code == 403
    assert web.get("/v1/painel").status_code == 200


def test_troca_para_tailscale_reconfere_papel(base):
    db, _, contas = base
    web, rede = par_de_conexoes(base)
    codigo = web.post("/v1/conexao/trocar", json={}).json()
    with db.abrir() as c:
        c.execute("UPDATE people SET papel='admin' WHERE id=?", (contas["c"]["id"],))
    assert enviar(rede, ORIGEM, codigo).status_code == 403
    assert web.get("/v1/sessao").status_code == 200


def test_recusa_envio_expirado_revogado_e_sem_destino(base):
    db, cli, _ = base
    assert cli("a").post("/v1/conexao/trocar", json={}).status_code == 409
    web, rede = par_de_conexoes(base)
    codigo = web.post("/v1/conexao/trocar", json={}).json()
    with db.abrir() as c:
        c.execute("UPDATE troca_conexao SET vence=0")
    assert enviar(rede, ORIGEM, codigo).status_code == 401
    assert web.get("/v1/sessao").status_code == 200
    codigo = web.post("/v1/conexao/trocar", json={}).json()
    assert web.delete("/v1/sessao").status_code == 200
    assert enviar(rede, ORIGEM, codigo).status_code == 401
    with pytest.raises(ValueError):
        criar(db, ORIGEM, outra="https://outra.test")
    with pytest.raises(ValueError):
        criar(db, REDE, via="tailscale", outra="http://web.test")
