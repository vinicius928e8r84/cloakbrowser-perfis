import fnmatch

from scripts.freios.contexto import RAIZ_PADRAO
from scripts.freios.registro_texto import igual, linhas_que_valem, valores_de

ARQUIVO_DOS_DONOS = ".github/CODEOWNERS"
LIMPO = "CLEAN"


def padroes_do_dono():
    texto = (RAIZ_PADRAO / ARQUIVO_DOS_DONOS).read_text(encoding="utf-8")
    linhas = [linha.split() for linha in texto.splitlines() if linha.strip() and not linha.lstrip().startswith("#")]
    return [linha[0] for linha in linhas]


def casa(padrao, caminho):
    if padrao.startswith("/") and padrao.endswith("/"):
        return caminho.startswith(padrao[1:])
    if padrao.startswith("/"):
        return fnmatch.fnmatchcase(caminho, padrao[1:]) and caminho.count("/") == padrao.count("/") - 1
    return fnmatch.fnmatchcase(caminho.rsplit("/", 1)[-1], padrao)


def caminhos_do_dono(arquivos):
    padroes = padroes_do_dono()
    return [caminho for caminho in arquivos if any(casa(padrao, caminho) for padrao in padroes)]


def textos_de(corpo):
    return [linha.texto for linha in linhas_que_valem(corpo)]


def pode_conceder(corpo):
    vereditos = valores_de(textos_de(corpo), "Veredito")
    return bool(vereditos) and all(igual(veredito, LIMPO) for veredito in vereditos)


def falta_do_postador(login, pr, da_casa, editado=False):
    sensiveis = caminhos_do_dono(pr.arquivos)
    if not sensiveis:
        return None
    caminhos = "; ".join(sensiveis[:3])
    if editado:
        return f"a PR mexe em caminho do dono ({caminhos}) e o comentário foi editado depois de postado; o dono posta um comentário novo"
    if login in da_casa:
        return None
    return f"a PR mexe em caminho do dono ({caminhos}) e só o dono registra a revisão dela"


def separar(postados, pr, da_casa):
    validos, descartados = [], []
    for postado in postados:
        falta = falta_do_postador(postado.login, pr, da_casa, postado.editado)
        if falta is None or not pode_conceder(postado.corpo):
            validos.append(postado.corpo)
        else:
            descartados.append(f"um registro de revisão de {postado.login or 'quem não sei'} foi ignorado: {falta}")
    return validos, descartados
