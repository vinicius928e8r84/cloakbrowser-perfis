import json, os, shutil, sys, urllib.request, urllib.error

BASE = sys.argv[1]
ROOT = sys.argv[2]
DATA = sys.argv[3]


def call(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return resp.status, json.loads(resp.read() or b"null")
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read() or b"null")


def check(label, ok, extra=""):
    sys.stdout.write(f"{'OK    ' if ok else 'FALHOU'} {label} {extra}\n")
    sys.stdout.flush()
    if not ok:
        check.failed = True


check.failed = False


def make(name, folder, version, key=None):
    os.makedirs(folder)
    manifest = {"manifest_version": 3, "name": name, "version": version}
    if key:
        manifest["key"] = key
    with open(os.path.join(folder, "manifest.json"), "w") as f:
        json.dump(manifest, f)
    with open(os.path.join(folder, "a.js"), "w") as f:
        f.write("1")


blocker = os.path.join(ROOT, "ext", "bloqueador")
blocker_new = os.path.join(ROOT, "ext", "bloqueador-novo")
translator = os.path.join(ROOT, "ext", "tradutor")
make("Bloqueador de anúncios", blocker, "1.4.0")
make("Bloqueador de anúncios", blocker_new, "1.5.0")
make("Tradutor", translator, "2.0.0")
before = open(os.path.join(blocker, "manifest.json")).read()

st, p1 = call("POST", "/api/profiles", {"name": "Prova 1"})
st2, p2 = call("POST", "/api/profiles", {"name": "Prova 2"})
check("perfis criados", st == 201 and st2 == 201)

st, added = call("POST", f"/api/profiles/{p1['id']}/extensions", {"folder": blocker})
check("adicionar sem key cria key na cópia", st == 201 and added["key_created"] and len(added["ext_id"]) == 32, str(added))
check("original intacta", open(os.path.join(blocker, "manifest.json")).read() == before)
entry = added["entry"]
st, prof = call("GET", f"/api/profiles/{p1['id']}")
check("linha guarda lugar relativo", prof["extension_paths"] == [entry] and not os.path.isabs(entry), entry)

home = os.path.join(DATA, "profile-home")
moved = os.path.join(ROOT, "profile-home-movido")
shutil.copytree(home, moved)
shutil.rmtree(home)
shutil.copytree(moved, home)
st, listed = call("GET", f"/api/profiles/{p1['id']}/extensions")
check("ID igual depois de mover a pasta do perfil", listed[0]["ext_id"] == added["ext_id"])

st, err = call("POST", f"/api/profiles/{p1['id']}/extensions/update", {"entry": entry, "folder": translator})
check("atualizar com outro ID recusado", st == 400 and err["detail"] == "Esta pasta é do Tradutor, não do Bloqueador de anúncios.", str(err))
st, upd = call("POST", f"/api/profiles/{p1['id']}/extensions/update", {"entry": entry, "folder": blocker_new})
check("atualizar com pasta nova mantém o ID", st == 200 and upd["ext_id"] == added["ext_id"] and upd["version"] == "1.5.0", str(upd))

st, res = call("POST", f"/api/profiles/{p1['id']}/extensions/copy", {"entry": entry, "profile_ids": [p2["id"]]})
check("usar também em outro perfil", st == 200 and res[0]["result"] == "copiada")
st, listed = call("GET", f"/api/profiles/{p1['id']}/extensions")
check("também em", listed[0]["also_in"] == ["Prova 2"])

st, _ = call("POST", f"/api/profiles/{p1['id']}/extensions/remove", {"entry": entry})
check("tirar", st == 200 and not os.path.exists(os.path.join(home, p1["id"], entry)))
check("originais nunca tocadas", os.path.exists(os.path.join(blocker, "a.js")) and os.path.exists(os.path.join(blocker_new, "a.js")) and open(os.path.join(blocker, "manifest.json")).read() == before)
check("perfil 2 ainda tem a dele", os.path.exists(os.path.join(home, p2["id"], entry, "manifest.json")))
sys.stdout.write("FIM falhou\n" if check.failed else "FIM tudo certo\n")
sys.exit(1 if check.failed else 0)
