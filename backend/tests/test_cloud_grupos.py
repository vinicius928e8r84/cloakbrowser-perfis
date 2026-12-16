import hashlib

from backend import database
from backend.tests.apoio_crm import amizade_aceita, criar_pessoa, criar_primeiro_admin, entrar
from backend.tests.test_cloud_perfis import BASE, token

GRUPOS = "/cloud-api/v1/grupos"


def test_grupos_divisoes_e_movimento(app_client):
    c = app_client
    criar_primeiro_admin(c)
    h = token(c)
    pid = c.post(BASE, headers=h, json={"name": "Perfil pessoal"}).json()["id"]
    def criar(nome):
        resposta = c.post(GRUPOS, json={"nome": nome, "primeira": "Principal"}, headers=h)
        assert resposta.status_code == 201
        return resposta.json()["id"]

    a, b = criar("Equipe A"), criar("Equipe B")
    grupo = f"{GRUPOS}/{a}"
    assert c.get(GRUPOS).status_code == 401
    assert c.patch(grupo, headers=h, json={"nome": "Equipe B"}).status_code == 422
    assert c.patch(grupo, headers=h, json={"nome": "Nacional"}).status_code == 204
    assert c.post(grupo + "/divisoes", headers=h, json={"nome": "Sul"}).status_code == 201
    rota = f"{BASE}/{pid}/grupo"
    assert c.put(rota, headers=h, json={"grupo_id": a, "divisao": "Norte"}).status_code == 422
    assert c.put(rota, headers=h, json={"grupo_id": a, "divisao": "Sul"}).is_success
    assert c.patch(grupo + "/divisoes", headers=h, json={"nome": "Sul", "novo_nome": "Norte"}).status_code == 204
    assert c.get(grupo + "/perfis?divisao=Norte", headers=h).json() == [{"id": pid, "name": "Perfil pessoal", "divisao": "Norte"}]
    assert c.get(grupo + "/perfis?divisao=Principal", headers=h).json() == []
    assert c.delete(grupo, headers=h).status_code == 422
    assert c.delete(grupo + "/divisoes?nome=Norte", headers=h).status_code == 422
    assert c.put(rota, headers=h, json={"grupo_id": b, "divisao": "Principal"}).is_success
    assert c.delete(grupo + "/divisoes?nome=Norte", headers=h).status_code == 204
    assert c.delete(grupo, headers=h).status_code == 204
    assert c.get(grupo + "/perfis", headers=h).status_code == 404
    assert c.get(f"{GRUPOS}/{b}/perfis", headers=h).json()[0]["id"] == pid


def test_compartilhar_sem_mover_e_revogar(app_client):
    c = app_client
    titular = criar_primeiro_admin(c)
    convidado = criar_pessoa(c, "Visitante", "visita@example.test", "admin")
    amizade_aceita(titular, convidado)
    h = token(c)
    pid = c.post(BASE, headers=h, json={"name": "Pessoal"}).json()["id"]
    gid = c.post(GRUPOS, headers=h, json={"nome": "Parceiros", "primeira": "Principal"}).json()["id"]
    perfil = BASE + "/" + pid
    url = perfil + "/compartilhamentos"
    pessoal = url + "/pessoas/" + convidado["id"]
    assert c.put(pessoal, headers=h, json={"nivel": "administrar"}).status_code == 422
    assert c.put(pessoal, headers=h, json={"nivel": "ver"}).is_success
    assert c.get(url, headers=h).json()["itens"][0]["pessoa_id"] == convidado["id"]
    assert entrar(c, convidado["email"]).is_success
    visita = token(c)
    assert c.get(perfil, headers=visita).is_success
    assert c.get(url, headers=visita).status_code == 403
    assert c.put(perfil + "/grupo", headers=visita, json={"grupo_id": gid, "divisao": "Principal"}).status_code == 403
    assert c.delete(pessoal, headers=h).is_success
    assert c.get(perfil, headers=visita).status_code == 404
    assert c.put(url + "/grupos", headers=h, json={"grupo": "Parceiros", "nivel": "usar"}).is_success
    assert c.get(url, headers=h).json()["grupos"] == [{"id": gid, "nome": "Parceiros", "nivel": "usar"}]
    assert c.delete(url + "/grupos/" + gid, headers=h).is_success
    assert c.get(url, headers=h).json()["grupos"] == []
    with database.get_db() as conn:
        assert conn.execute("SELECT pessoa_id FROM personal_profiles WHERE profile_id=?", (pid,)).fetchone()[0] == titular["id"]


def test_estado_do_aquecimento_e_compatibilidade(app_client):
    c = app_client
    pessoa = criar_primeiro_admin(c)
    h = token(c)
    pid = c.post(BASE, headers=h, json={"name": "Novo"}).json()["id"]
    perfil = BASE + "/" + pid
    assert c.get(perfil + "/aquecimento", headers=h).json()["andamento"] is None
    assert c.post(perfil + "/aquecimento/parar", headers=h).json() == {"parado": False}
    with database.get_db() as conn, conn:
        conn.execute("UPDATE cloud_api_tokens SET token_hash=? WHERE pessoa_id=?",
                     (hashlib.sha256(b"v2.anterior").hexdigest(), pessoa["id"]))
    anterior = {"Authorization": "Bearer v2.anterior"}
    assert c.get(perfil, headers=anterior).is_success
    assert c.get(perfil + "/compartilhamentos", headers=anterior).status_code == 403
    assert c.get(GRUPOS, headers=anterior).status_code == 403
