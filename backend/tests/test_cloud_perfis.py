import hashlib
import sys
from pathlib import Path

from backend import database, informacoes_usuario_routes as dados
from backend.tests.apoio_crm import criar_pessoa, criar_primeiro_admin, entrar

BASE = "/cloud-api/v1/perfis"


def token(c):
    valor = c.post("/api/publica/token").json()["token"]
    c.cookies.clear()
    return {"Authorization": f"Bearer {valor}"}


def test_criacao_e_secoes_do_perfil(app_client, monkeypatch):
    c = app_client
    conta = criar_primeiro_admin(c)
    h = token(c)
    criado = c.post(BASE, headers=h, json={"name": "Loja de teste", "descricao": "Original"})
    assert criado.status_code == 201
    perfil = criado.json()
    pid = perfil["id"]
    rota = f"{BASE}/{pid}"
    assert database.get_profile(pid)["owner_person_id"] == conta["id"]
    assert c.get(rota, headers=h).json() == perfil
    assert c.post(BASE, headers=h, json={"name": "Loja de teste"}).status_code == 409
    assert c.post(BASE, headers=h, json={"name": "  "}).status_code == 422
    assert c.get(rota + "/descricao", headers=h).json() == {"descricao": "Original"}
    assert c.put(rota + "/descricao", headers=h, json={"descricao": "Nova"}).json() == {"descricao": "Nova"}
    assert c.delete(rota + "/descricao", headers=h).status_code == 204
    assert c.get(rota, headers=h).json()["descricao"] is None
    assert c.get(rota + "/contestacao", headers=h).json() == {"registros": []}
    arquivos = c.get(rota + "/arquivos", headers=h).json()
    assert arquivos and set(arquivos[0]) == {"id", "name", "kind", "size", "state"}
    assert c.get(rota + "/arquivos/" + arquivos[0]["id"] + "/itens", headers=h).is_success
    assert c.get(rota + "/arquivos/inexistente/itens", headers=h).status_code == 404
    assert c.get(rota + "/usuario", headers=h).status_code == 403
    info = dados.InformacoesUsuario(first_name="Ana", ssn="privado", logins={"gmail": {"email": "ana@example.test", "password": "privado"}},
                                    store_generation={"enabled": True, "platform": "web", "category": "info", "format": "vitrine",
                                                      "manual_info": {"ssn": "privado"}})
    monkeypatch.setattr(dados, "carregar", lambda *args: info)
    assert c.get(rota + "/logins", headers=h).json() == [{"servico": "gmail", "email": "ana@example.test"}]
    usuario = c.get(rota + "/usuario", headers=h).json()
    assert usuario["first_name"] == "Ana" and "ssn" not in usuario
    loja = c.get(rota + "/loja", headers=h).json()["configuracao"]
    assert loja["platform"] == "web" and "manual_info" not in loja


def test_escopo_por_conta_e_token_anterior(app_client):
    c = app_client
    fundador = criar_primeiro_admin(c)
    pro = criar_pessoa(c, "Pro", "pro@example.test", "admin")
    pid = database.create_profile("Reservado", titular_pessoal=fundador["id"])["id"]
    rota = BASE + "/" + pid
    assert entrar(c, pro["email"]).is_success
    h = token(c)
    for secao in ("", "/logins", "/usuario", "/loja", "/contestacao", "/arquivos", "/descricao"):
        assert c.get(rota + secao, headers=h).status_code == 404
        assert c.get(rota + secao).status_code == 401
    assert c.delete(rota + "/descricao", headers=h).status_code == 404
    with database.get_db() as conn, conn:
        conn.execute("INSERT INTO profile_access (profile_id,pessoa_id,nivel,criado_em) VALUES (?,?,?,?)",
                     (pid, pro["id"], "ver", "2026-01-01"))
    assert c.get(rota, headers=h).is_success
    assert c.delete(rota + "/descricao", headers=h).status_code == 403
    with database.get_db() as conn, conn:
        conn.execute("UPDATE cloud_api_tokens SET token_hash=?", (hashlib.sha256(b"anterior").hexdigest(),))
    antigo = {"Authorization": "Bearer anterior"}
    assert c.get(BASE, headers=antigo).is_success
    assert c.get(rota, headers=antigo).status_code == 403
    assert c.post(BASE, headers=antigo, json={"name": "Teste"}).status_code == 403


def test_exclusoes_isoladas_e_lixeira(app_client, monkeypatch):
    c = app_client
    fundador = criar_primeiro_admin(c)
    pro = criar_pessoa(c, "Pro", "pro@example.test", "admin")
    alheio = database.create_profile("Outro", titular_pessoal=pro["id"])
    perfil = database.create_profile("Meu", titular_pessoal=fundador["id"], tags=[{"tag": "teste"}, {"tag": "outra"}])
    pid = perfil["id"]
    rota = BASE + "/" + pid
    h = token(c)
    assert c.delete(BASE + "/" + alheio["id"], headers=h).status_code == 404
    assert set(c.get(rota, headers=h).json()["tags"]) == {"teste", "outra"}
    assert c.delete(rota + "/tags/teste", headers=h).status_code == 204
    assert c.get(rota, headers=h).json()["tags"] == ["outra"]
    assert c.delete(rota + "/tags/teste", headers=h).status_code == 404
    info = dados.InformacoesUsuario(first_name="Ana", city="Fortaleza", logins={"gmail": {"email": "a@example.test", "password": "local"}},
                                    store_generation={"enabled": True, "platform": "web", "category": "info", "format": "vitrine",
                                                      "store_info": {"brand": "Marca", "product_catalog": [{"id": "xyz", "kind": "info"}]}})
    memoria = {"info": info}
    monkeypatch.setattr(dados, "conta_local", lambda *_: "teste")
    monkeypatch.setattr(dados, "carregar", lambda *_: memoria["info"])
    monkeypatch.setattr(dados, "salvar", lambda _, valor: memoria.update(info=valor))
    assert c.delete(rota + "/usuario/city", headers=h).status_code == 204
    assert memoria["info"].first_name == "Ana" and memoria["info"].city == ""
    assert c.delete(rota + "/logins/gmail/email", headers=h).status_code == 204
    assert memoria["info"].logins.gmail.password == "local"
    assert c.delete(rota + "/logins/gmail", headers=h).status_code == 204
    assert memoria["info"].logins.gmail is None
    assert c.delete(rota + "/loja/configuracao/store_info/product_catalog/xyz", headers=h).status_code == 204
    assert memoria["info"].store_generation.store_info.product_catalog == []
    assert c.delete(rota + "/loja/configuracao/platform", headers=h).status_code == 422
    assert memoria["info"].store_generation.platform == "web"
    assert c.delete(rota + "/usuario/logins", headers=h).status_code == 404
    assert c.delete(rota + "/loja/configuracao", headers=h).status_code == 204
    assert memoria["info"].store_generation is None
    pasta = c.get(rota + "/arquivos", headers=h).json()[0]["id"]
    assert c.delete(rota + "/arquivos/" + pasta, headers=h).status_code == 409
    assert c.delete(rota, headers=h).status_code == 204
    assert database.get_profile(pid)["archived_at"] is not None
    assert c.get(rota, headers=h).status_code == 404
    assert c.get(BASE, headers=h).json() == []


def test_anexos_na_lixeira_de_teste(app_client):
    from backend import artifacts

    c = app_client
    pessoa = criar_primeiro_admin(c)
    pid = database.create_profile("Anexos", titular_pessoal=pessoa["id"])["id"]
    h = token(c)
    base = f"{BASE}/{pid}/arquivos"
    pasta = c.get(base, headers=h).json()[0]
    raiz = artifacts.artifact_path(pid, pasta["id"], pasta["name"])
    (raiz / "exemplo.txt").write_text("Exemplo")
    rota = base + "/" + pasta["id"] + "/itens"
    assert c.delete(rota, params={"path": "exemplo.txt"}, headers=h).is_success
    assert not (raiz / "exemplo.txt").exists()
    arquivo = database.new_artifact_id()
    nome = "teste.txt"
    origem = artifacts.artifact_path(pid, arquivo, nome)
    origem.parent.mkdir(parents=True, exist_ok=True)
    origem.write_text("Texto")
    database.create_artifact(arquivo, pid, nome, 5, picker_name=nome)
    assert c.delete(base + "/" + arquivo, headers=h).is_success
    assert database.get_artifact(pid, arquivo) is None
    lixeira = Path.home() / ".Trash" if sys.platform == "darwin" else database.DATA_DIR / "trash"
    assert (lixeira / f"Clocap-{arquivo}" / nome).read_text() == "Texto"
    assert any(p.read_text() == "Exemplo" for p in lixeira.glob("Clocap-*/exemplo.txt"))
