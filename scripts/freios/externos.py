import shutil
import subprocess
from pathlib import Path

from scripts.freios.contexto import RAIZ_PADRAO, Achado

ID = "externos"
TITULO = "As ferramentas de lint do repo (ruff, ESLint) passam quando estão configuradas"
CONSERTO = "Conserte o que a ferramenta aponta; a configuração dela fica no repositório."
LINHAS_DA_SAIDA = 25
PASTA_DOS_FREIOS = "scripts/freios"


def _e_dos_freios(caminho):
    return caminho == PASTA_DOS_FREIOS or caminho.startswith(PASTA_DOS_FREIOS + "/")


def _onde(ctx, caminho):
    if _e_dos_freios(caminho):
        return RAIZ_PADRAO / caminho
    return Path(ctx.raiz) / caminho


def _argumento(argumento):
    return str(RAIZ_PADRAO / argumento) if _e_dos_freios(argumento) else argumento


def _configurada(ctx, ferramenta):
    return any((Path(ctx.raiz) / caminho).exists() for caminho in ferramenta["quando_existe"])


def _instalada(ctx, ferramenta):
    pasta = ferramenta.get("instalado_em")
    return pasta is None or _onde(ctx, pasta).exists()


def _alvos(ctx, ferramenta):
    if ctx.execucao != "commit":
        return list(ferramenta["alvo_tudo"])
    extensoes = set(ferramenta["extensoes"])
    return [e.caminho for e in ctx.alvos if Path(e.caminho).suffix.lower() in extensoes]


def _exclusoes(ctx, ferramenta):
    opcao = ferramenta.get("opcao_de_exclusao")
    raiz = Path(ctx.raiz).resolve()
    rastreadas = ctx.pastas | set(ctx.links)
    locais = [pasta for pasta in ferramenta.get("pastas_locais", []) if opcao and pasta not in rastreadas]
    return [parte for pasta in locais for parte in (opcao, str(raiz / pasta))]


def _rodar(ctx, ferramenta, executavel, alvos):
    comando = [executavel, *map(_argumento, ferramenta["comando"][1:]), *_exclusoes(ctx, ferramenta), *alvos]
    resposta = subprocess.run(comando, cwd=ctx.raiz, capture_output=True, check=False)
    if resposta.returncode == 0:
        return []
    saida = (resposta.stdout + b"\n" + resposta.stderr).decode("utf-8", errors="replace")
    linhas = [linha for linha in saida.splitlines() if linha.strip()]
    detalhe = "\n".join(linhas[:LINHAS_DA_SAIDA])
    if len(linhas) > LINHAS_DA_SAIDA:
        detalhe += f"\n... e mais {len(linhas) - LINHAS_DA_SAIDA} linhas (rode {ferramenta['nome']} para ver tudo)"
    return [Achado(ID, "", f"{ferramenta['nome']} falhou:\n{detalhe}")]


def _verificar_ferramenta(ctx, ferramenta):
    if not _configurada(ctx, ferramenta):
        ctx.avisos.append(f"{ferramenta['nome']}: ainda sem configuração no repositório, pulado")
        return []
    if not _instalada(ctx, ferramenta):
        ctx.avisos.append(f"{ferramenta['nome']}: dependências não instaladas, pulado (rode {ferramenta['instalar']})")
        return []
    alvos = _alvos(ctx, ferramenta)
    if not alvos:
        return []
    executavel = shutil.which(ferramenta["comando"][0])
    if executavel is None:
        detalhe = f"{ferramenta['nome']} está configurado mas o comando {ferramenta['comando'][0]} não foi encontrado"
        return [Achado(ID, "", detalhe)]
    return _rodar(ctx, ferramenta, executavel, alvos)


def verificar(ctx):
    achados = []
    for ferramenta in ctx.limites["ferramentas"]:
        achados += _verificar_ferramenta(ctx, ferramenta)
    return achados
