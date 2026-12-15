import hashlib

from backend import artifacts, database, informacoes_usuario_routes as dados
from backend.tests.apoio_crm import criar_pessoa, criar_primeiro_admin, entrar
from backend.tests.test_cloud_perfis import BASE, token


def test_perfil_e_lixeira(app_client):
    c = app_client
    conta = criar_primeiro_admin(c)
    h = token(c)
    pid = c.post(BASE, headers=h, json={"name": "Original"}).json()["id"]
    rota = f"{BASE}/{pid}"
    r = c.patch(rota, headers=h, json={"name": "Editado", "tags": [{"tag": "Azul"}], "color_scheme": "dark"})
    assert r.is_success and r.json()["tags"] == ["Azul"]
    assert c.get(rota + "/preferencias", headers=h).json()["color_scheme"] == "dark"
    assert c.patch(rota, headers=h, json={"proxy": "teste"}).status_code == 422
    copia = c.post(rota + "/duplicar", headers=h, json={"name": "Cópia"})
    assert copia.status_code == 201 and copia.json()["id"] != pid and copia.json()["tags"] == ["Azul"]
    tarefa = c.post(rota + "/tarefas", headers=h, json={"titulo": "Conferir"})
    assert tarefa.status_code == 201 and any(link["ref_id"] == pid for link in tarefa.json()["links"])
    assert c.put(rota + "/fixado", headers=h, json={"fixado": True}).is_success
    assert entrar(c, conta["email"]).is_success
    assert next(p for p in c.get("/api/profiles").json() if p["id"] == pid)["fixado"] is True
    assert c.put("/api/fixados/" + pid, json={"fixado": False}).is_success
    assert c.get(rota + "/fixado", headers=h).json() == {"fixado": False}
    assert c.delete(f"{BASE}/lixeira/{pid}", headers=h).status_code == 404
    resposta = c.post(BASE + "/lote/arquivar", headers=h, json={"ids": [pid, "ausente"]})
    assert [i["status"] for i in resposta.json()["itens"]] == [200, 404]
    assert c.get(BASE + "/lixeira", headers=h).json()[0]["id"] == pid
    assert c.post(f"{BASE}/lixeira/{pid}/restaurar", headers=h).json()["name"] == "Editado"
    assert c.delete(rota, headers=h).status_code == 204
    assert c.delete(f"{BASE}/lixeira/{pid}", headers=h).status_code == 204
    assert database.get_profile(pid) is None


def test_cadastro_anexo_e_permissoes(app_client, monkeypatch):
    c = app_client
    dono = criar_primeiro_admin(c)
    outro = criar_pessoa(c, "Outra conta", "outra@example.test", "admin")
    h = token(c)
    pid = database.create_profile("Meu perfil", titular_pessoal=dono["id"])["id"]
    rota = BASE + "/" + pid
    info = {"dados": dados.InformacoesUsuario(logins={"gmail": {"password": "original"}})}
    monkeypatch.setattr(dados, "conta_local", lambda *_: "teste")
    monkeypatch.setattr(dados, "carregar", lambda *_: info["dados"])
    monkeypatch.setattr(dados, "salvar", lambda _, valor: info.update(dados=valor) or {"ok": True})
    assert c.patch(rota + "/usuario", json={"city": "Teste"}, headers=h).is_success
    assert c.get(rota + "/usuario", headers=h).json()["city"] == "Teste"
    assert c.patch(rota + "/logins/gmail", json={"email": "teste@example.test"}, headers=h).is_success
    assert info["dados"].logins.gmail.password == "original"
    assert c.patch(rota + "/loja", json={"formato_conexao": "checkout"}, headers=h).is_success
    loja = {"enabled": True, "platform": "web", "category": "info", "format": "vitrine", "store_info": {"brand": "Teste"}}
    assert c.patch(rota + "/loja", json={"configuracao": loja}, headers=h).is_success
    assert c.patch(rota + "/loja", json={"configuracao": {"store_info": {"currency": "BRL"}}}, headers=h).is_success
    assert info["dados"].store_generation.store_info.brand == "Teste"
    assert c.patch(rota + "/logins/gmail", json={"password": "novo"}, headers=h).status_code == 422
    a = c.post(rota + "/arquivos", headers={**h, "X-File-Name": "teste.txt"}, content=b"dados")
    assert a.status_code == 201 and "container_path" not in a.json()
    aid = a.json()["id"]
    arquivo = f"{rota}/arquivos/{aid}"
    assert c.patch(arquivo, headers=h, json={"name": "alterado.txt"}).json()["name"] == "alterado.txt"
    assert c.get(arquivo + "/conteudo", headers=h).content == b"dados"
    assert c.get(arquivo + "/conteudo?previa=true", headers=h).headers["content-type"].startswith("text/plain")
    assert entrar(c, outro["email"]).is_success
    h2 = token(c)
    assert c.patch(rota, headers=h2, json={"name": "X"}).status_code == 404
    with database.get_db() as conn, conn:
        conn.execute("INSERT INTO profile_access(profile_id,pessoa_id,nivel,criado_em) VALUES(?,?,'ver','2026-01-01')", (pid, outro["id"]))
    assert c.patch(rota, headers=h2, json={"name": "X"}).status_code == 403
    assert c.get(arquivo + "/conteudo", headers=h2).status_code == 404
    artifacts.artifact_path(pid, aid, "alterado.txt").write_bytes(b"mudou")
    assert c.get(arquivo + "/conteudo", headers=h).status_code == 409
    with database.get_db() as conn, conn:
        conn.execute("UPDATE cloud_api_tokens SET token_hash=? WHERE pessoa_id=?", (hashlib.sha256(b"v3.anterior").hexdigest(), dono["id"]))
    antigo = {"Authorization": "Bearer v3.anterior"}
    assert c.get(rota, headers=antigo).is_success
    assert c.patch(rota, headers=antigo, json={"name": "Mudar"}).status_code == 403


def test_pasta_compactada(app_client):
    from io import BytesIO
    from zipfile import ZipFile

    c = app_client
    conta = criar_primeiro_admin(c)
    h = token(c)
    pid = database.create_profile("Teste", titular_pessoal=conta["id"])["id"]
    rota = f"{BASE}/{pid}/arquivos"
    dados_zip = BytesIO()
    with ZipFile(dados_zip, "w") as zipado:
        zipado.writestr("Raiz/sub/arquivo.txt", "Teste")
        zipado.writestr("Raiz/vazia/", "")
    headers = {**h, "X-File-Name": "Raiz.zip", "X-Attachment-Kind": "folder"}
    resposta = c.post(rota, headers=headers, content=dados_zip.getvalue())
    assert resposta.status_code == 201 and resposta.json()["kind"] == "folder"
    pasta = rota + "/" + resposta.json()["id"]
    assert c.get(pasta + "/conteudo?previa=true", headers=h).status_code == 422
    with ZipFile(BytesIO(c.get(pasta + "/conteudo", headers=h).content)) as resultado:
        assert resultado.read("Raiz/sub/arquivo.txt") == b"Teste"
    assert c.patch(pasta + "/itens?path=sub/arquivo.txt", headers=h, json={"name": "outro.txt"}).is_success
    assert c.get(pasta + "/conteudo", headers=h).status_code == 409
    assert c.post(rota, headers=headers, content=b"texto").status_code == 422


def test_conexao_fechamento_e_lote(app_client, monkeypatch):
    from backend import cloud_acoes

    c = app_client
    dono = criar_primeiro_admin(c)
    outro = criar_pessoa(c, "Outro", "outro@example.test", "admin")
    h = token(c)
    meu = database.create_profile("Meu perfil", titular_pessoal=dono["id"], proxy="http://proxy.test:3128")["id"]
    privado = database.create_profile("Privado", titular_pessoal=outro["id"])["id"]

    async def testar(proxy):
        assert proxy == "http://proxy.test:3128"
        return {"ok": True, "latency_ms": 15, "ip": "omitido"}

    monkeypatch.setattr(cloud_acoes, "test_proxy", testar)
    assert c.post(f"{BASE}/{meu}/testar-conexao", headers=h).json() == {"ok": True, "latency_ms": 15}
    assert c.post(f"{BASE}/{meu}/fechar", headers=h).status_code == 404
    grupo = c.post("/cloud-api/v1/grupos", headers=h, json={"nome": "Equipe", "primeira": "Principal"}).json()
    destino = {"grupo_id": grupo["id"], "divisao": "Principal"}
    r = c.post(BASE + "/lote/mover", headers=h, json={"ids": [meu, privado], "destino": destino})
    assert [x["status"] for x in r.json()["itens"]] == [200, 404]
    assert c.post(BASE + "/lote/mover", headers=h, json={"ids": [meu]}).status_code == 422
