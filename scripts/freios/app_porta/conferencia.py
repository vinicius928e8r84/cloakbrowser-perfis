from scripts.freios.app_porta.api import ErroDaApi
from scripts.freios.app_porta.assinatura import ErroDeAssinatura
from scripts.freios.app_porta.configuracao import PERMISSOES_DO_APP, PERMISSOES_DO_REGISTRO


class Passo:
    def __init__(self, escrever):
        self.escrever = escrever
        self.falhas = 0

    def ok(self, texto):
        self.escrever(f"✓ {texto}\n")

    def falha(self, texto):
        self.falhas += 1
        self.escrever(f"✗ {texto}\n")


def conferir_o_app(config, cliente, passo):
    app = cliente.como_app("GET", "/app")
    if str(app.get("id")) != config.app_id:
        passo.falha(f"o GitHub diz que a chave é do App {app.get('id')}, e a configuração diz {config.app_id}")
        return
    passo.ok(f"a chave assina como o App {app['id']} ({app.get('slug')})")
    if app.get("permissions") != PERMISSOES_DO_APP:
        passo.falha(f"as permissões do App são {app.get('permissions')}, e o combinado é {PERMISSOES_DO_APP}: ajuste em Permissions & events")
    else:
        passo.ok("as permissões do App são só as combinadas (checks write, actions read, pull_requests read, contents read)")
    if app.get("events"):
        passo.falha(f"o App assina eventos {app['events']}: ele não precisa de nenhum (o serviço consulta, não recebe webhook)")
    else:
        passo.ok("o App não assina nenhum evento")


def conferir_a_instalacao(config, cliente, passo):
    instalacao = cliente.como_app("GET", f"/repos/{config.repositorio}/installation")
    passo.ok(f"o App está instalado em {config.repositorio} (instalação {instalacao['id']})")
    if instalacao.get("repository_selection") != "selected":
        passo.falha("o App está instalado em todos os repositórios: instale só neste (Only select repositories)")
    else:
        passo.ok("a instalação é só dos repositórios escolhidos")
    cliente.token()
    passo.ok("o token da instalação sai com checks write, pull_requests read e contents read")


def conferir_a_leitura(config, cliente, passo):
    prs = cliente.pedir("GET", "pulls?state=all&per_page=1", permissoes=PERMISSOES_DO_REGISTRO)
    passo.ok("o token de leitura (pull_requests, checks, contents e actions read) lê as PRs")
    if prs:
        cliente.pedir("GET", f"issues/{prs[0]['number']}/comments?per_page=1", permissoes=PERMISSOES_DO_REGISTRO)
        passo.ok("o mesmo token lê os comentários e as revisões (o Registro da PR precisa deles)")
    cliente.pedir("GET", "commits/main/check-runs?per_page=1")
    passo.ok("o token da instalação lê os checks da main")


def conferir_instalacao(config, cliente, escrever):
    passo = Passo(escrever)
    passo.ok(f"configuração lida: repositório {config.repositorio}, chave {config.chave}")
    try:
        conferir_o_app(config, cliente, passo)
        conferir_a_instalacao(config, cliente, passo)
        conferir_a_leitura(config, cliente, passo)
    except (ErroDaApi, ErroDeAssinatura) as erro:
        passo.falha(str(erro))
    escrever("tudo certo\n" if not passo.falhas else f"{passo.falhas} problema(s): conserte e rode de novo\n")
    return 0 if not passo.falhas else 1
