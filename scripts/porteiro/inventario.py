import ast
import posixpath
import re
from collections import Counter

from scripts.freios import lexico

EXTENSOES_DA_TELA = (".ts", ".tsx", ".js", ".jsx", ".mts", ".mjs")
CASOS_DA_TELA = re.compile(r"\.(?:test|spec)\.(?:ts|tsx|js|jsx|mts|mjs)$")
PULOS_DE_PYTHON = {
    "skip", "skipif", "skipIf", "skipUnless", "skipTest", "SkipTest", "xfail", "expectedFailure", "importorskip",
    "__test__",
}
CASO_DA_TELA = re.compile(r"(?<![\w$.])(?:it|test)(?:\s*\.\s*[\w$]+)*\s*(?:\([^()]*\)\s*)?\(\s*(?P<aspas>['\"`])(?P<titulo>(?:\\.|(?!(?P=aspas)).)*)(?P=aspas)", re.S)
PULO_DA_TELA = re.compile(
    r"(?<![\w$.])(?:it|test|describe|suite|bench)\s*\.\s*(?:[\w$]+\s*\.\s*)*(?P<marca>skip|skipIf|runIf|todo|only|fails)(?![\w$])"
    r"|(?<![\w$.])(?P<x>xit|xtest|xdescribe|fit|fdescribe)\s*\("
)


def e_arquivo_de_casos(caminho):
    nome = posixpath.basename(caminho)
    if nome.endswith(".py"):
        return nome.startswith("test_") or nome.endswith("_test.py")
    return CASOS_DA_TELA.search(nome) is not None


def e_de_teste(caminho):
    nome = posixpath.basename(caminho)
    if e_arquivo_de_casos(caminho) or nome == "conftest.py":
        return True
    return caminho.endswith(".py") and "/tests/" in "/" + caminho


def e_produto_do_backend(caminho):
    return caminho.startswith("backend/") and caminho.endswith(".py") and not e_de_teste(caminho)


def e_produto_da_tela(caminho):
    if not caminho.startswith("frontend/src/") or e_de_teste(caminho) or caminho.endswith(".d.ts"):
        return False
    return caminho.endswith(EXTENSOES_DA_TELA)


def _arvore(fonte):
    try:
        return ast.parse(fonte)
    except (SyntaxError, ValueError):
        return None


def _e_caso(no):
    return isinstance(no, ast.FunctionDef | ast.AsyncFunctionDef) and no.name.startswith("test")


def casos_de_python(fonte):
    arvore = _arvore(fonte)
    if arvore is None:
        return None
    casos = [no.name for no in arvore.body if _e_caso(no)]
    for classe in (no for no in arvore.body if isinstance(no, ast.ClassDef)):
        casos += [f"{classe.name}::{no.name}" for no in classe.body if _e_caso(no)]
    return Counter(casos)


def _retrato(no):
    return ast.dump(no, include_attributes=False)


def _casos_e_resto(fonte):
    arvore = _arvore(fonte)
    if arvore is None:
        return None
    casos, resto = {}, []
    for no in arvore.body:
        if _e_caso(no):
            casos[no.name] = no
        elif isinstance(no, ast.ClassDef):
            casos.update({f"{no.name}::{item.name}": item for item in no.body if _e_caso(item)})
            resto += [no.name, *map(_retrato, no.bases + no.decorator_list)]
            resto += [_retrato(item) for item in no.body if not _e_caso(item)]
        else:
            resto.append(_retrato(no))
    return casos, resto


def _e_conferencia(no):
    if isinstance(no, ast.Assert):
        return True
    if not isinstance(no, ast.Call):
        return False
    nome = no.func.attr if isinstance(no.func, ast.Attribute) else getattr(no.func, "id", "")
    return nome.startswith("assert") or nome in CONFERENCIAS_DE_PYTHON


def conferencias_de_python(fonte):
    achado = _casos_e_resto(fonte)
    if achado is None:
        return None
    return {nome: sum(1 for item in ast.walk(no) if _e_conferencia(item)) for nome, no in achado[0].items()}


def casos_alterados_de_python(antes, depois):
    de_antes, de_depois = _casos_e_resto(antes), _casos_e_resto(depois)
    if de_antes is None or de_depois is None or de_antes[1] != de_depois[1]:
        return None
    return {nome for nome, no in de_antes[0].items() if nome in de_depois[0] and _retrato(de_depois[0][nome]) != _retrato(no)}


def pulos_de_python(fonte):
    arvore = _arvore(fonte)
    if arvore is None:
        return None
    nomes = []
    for no in ast.walk(arvore):
        if isinstance(no, ast.Attribute):
            nomes.append(no.attr)
        elif isinstance(no, ast.Name):
            nomes.append(no.id)
    return Counter(nome for nome in nomes if nome in PULOS_DE_PYTHON)


def _sem_comentarios(fonte):
    pedacos = list(fonte)
    for inicio, fim in lexico.comentarios_jsx(fonte):
        for i in range(inicio, fim):
            if pedacos[i] != "\n":
                pedacos[i] = " "
    return "".join(pedacos)


def casos_da_tela(fonte):
    return Counter(achado.group("titulo") for achado in CASO_DA_TELA.finditer(_sem_comentarios(fonte)))


def pulos_da_tela(fonte):
    return Counter(achado.group("marca") or achado.group("x") for achado in PULO_DA_TELA.finditer(_sem_comentarios(fonte)))


FECHOS_DA_TELA = "});"
CONFERENCIA_DA_TELA = re.compile(r"(?<![\w$.])(?:expect|assert)(?=[.(])")
CONFERENCIAS_DE_PYTHON = ("raises", "warns", "fail", "deprecated_call")


def _pedacos_da_tela(fonte):
    limpo = _sem_comentarios(fonte)
    achados = list(CASO_DA_TELA.finditer(limpo))
    cortes = [achado.start() for achado in achados] + [len(limpo)]
    pedacos = [
        (achado.group("titulo"), limpo.count("\n", 0, achado.start()) + 1, "".join(limpo[cortes[i]:cortes[i + 1]].split()).rstrip(FECHOS_DA_TELA))
        for i, achado in enumerate(achados)
    ]
    return "".join(limpo[:cortes[0]].split()), pedacos


def casos_alterados_da_tela(antes, depois):
    comeco_de_antes, de_antes = _pedacos_da_tela(antes)
    comeco_de_depois, de_depois = _pedacos_da_tela(depois)
    titulos = [titulo for titulo, _, _ in de_antes]
    if comeco_de_antes != comeco_de_depois or len(set(titulos)) != len(titulos):
        return None
    novos = {}
    for titulo, _, texto in de_depois:
        novos.setdefault(titulo, []).append(texto)
    return {linha for titulo, linha, texto in de_antes if titulo in novos and novos[titulo] != [texto]}


def conferencias_da_tela(fonte):
    quantas = Counter()
    for titulo, _, texto in _pedacos_da_tela(fonte)[1]:
        quantas[titulo] += len(CONFERENCIA_DA_TELA.findall(texto))
    return dict(quantas)


def conferencias(caminho, fonte):
    return conferencias_de_python(fonte) if caminho.endswith(".py") else conferencias_da_tela(fonte)


def casos(caminho, fonte):
    return casos_de_python(fonte) if caminho.endswith(".py") else casos_da_tela(fonte)


def pulos(caminho, fonte):
    return pulos_de_python(fonte) if caminho.endswith(".py") else pulos_da_tela(fonte)
