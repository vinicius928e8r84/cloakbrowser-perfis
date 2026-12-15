def conferir_grupos(j, perfil, headers):
    api = j.pagina.request
    grupos = j.corrida.url + "cloud-api/v1/grupos"
    nome = "Grupo " + j.corrida.pasta.name
    criado = api.post(grupos, headers=headers, data={"nome": nome, "primeira": "Principal"})
    if not j.conferir("grupo criado pela API", criado.status == 201):
        return
    gid = criado.json()["id"]
    grupo = grupos + "/" + gid
    j.conferir("divisão criada", api.post(grupo + "/divisoes", headers=headers, data={"nome": "Equipe"}).status == 201)
    acesso = perfil + "/compartilhamentos/grupos"
    j.conferir("perfil compartilhado com o grupo", api.put(acesso, headers=headers, data={"grupo": nome, "nivel": "ver"}).ok)
    j.conferir("acesso revogado", api.delete(acesso + "/" + gid, headers=headers).ok)
    j.conferir("movido para a divisão", api.put(perfil + "/grupo", headers=headers, data={"grupo_id": gid, "divisao": "Equipe"}).ok)
    perfis = api.get(grupo + "/perfis?divisao=Equipe", headers=headers).json()
    j.conferir("perfil visível dentro do grupo", any(p["id"] == perfil.rsplit("/", 1)[1] for p in perfis))
    j.conferir("andamento do aquecimento disponível", "andamento" in api.get(perfil + "/aquecimento", headers=headers).json())


def conferir_acoes(j, perfil, headers):
    api = j.pagina.request
    pid = perfil.rsplit("/", 1)[1]
    j.conferir("etiqueta atribuída", api.patch(perfil, headers=headers, data={"tags": [{"tag": "Revisão"}]}).ok)
    j.conferir("perfil fixado via Cloud", api.put(perfil + "/fixado", headers=headers, data={"fixado": True}).ok)
    painel = api.get(j.corrida.url + "api/profiles").json()
    j.conferir("perfil fixado e etiqueta no painel",
               any(p["id"] == pid and p["fixado"] and p["tags"][0]["tag"] == "Revisão" for p in painel))
    j.conferir("tarefa vinculada", api.post(perfil + "/tarefas", headers=headers, data={"titulo": "Conferir cadastro"}).status == 201)
    resposta = api.post(perfil + "/arquivos", headers={**headers, "X-File-Name": "teste.txt"}, data=b"Teste Cloud")
    if j.conferir("arquivo anexado", resposta.status == 201):
        arquivo = perfil + "/arquivos/" + resposta.json()["id"] + "/conteudo"
        j.conferir("download confere com o envio", api.get(arquivo, headers=headers).body() == b"Teste Cloud")
