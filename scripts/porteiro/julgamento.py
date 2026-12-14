import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from scripts.porteiro import corrida, mutantes, oficina

MORTO = "morto"
VIVO = "vivo"
TEMPO = "tempo esgotado"
DESCOBERTO = "sem teste que passe pela linha"
INVALIDO = "não importa"
ERRO = "erro do arnês"
CONTAM_COMO_MORTOS = (MORTO, TEMPO)
CONTAM_COMO_VIVOS = (VIVO, DESCOBERTO)
IMPORTAR = "import importlib, sys; importlib.import_module(sys.argv[1])"
SEGUNDOS_PARA_IMPORTAR = 120


@dataclass(frozen=True)
class Tarefa:
    mutante: mutantes.Mutante
    testes: tuple
    limite: float
    confere_importacao: bool = True


@dataclass(frozen=True)
class Julgado:
    mutante: mutantes.Mutante
    estado: str
    testes: int


def modulo(arquivo):
    partes = list(Path(arquivo).with_suffix("").parts)
    if partes[-1] == "__init__":
        partes.pop()
    return ".".join(partes)


def importa(pasta, arquivo):
    codigo, _ = oficina.rodar([sys.executable, "-c", IMPORTAR, modulo(arquivo)], pasta, limite=SEGUNDOS_PARA_IMPORTAR)
    return codigo == 0


def _estado_da_corrida(codigo):
    if codigo == oficina.TEMPO_ESGOTADO:
        return TEMPO
    if codigo in (corrida.PASSOU, corrida.SEM_TESTES):
        return VIVO
    if codigo in (corrida.FALHOU_TESTE, corrida.INTERROMPIDO):
        return MORTO
    return ERRO


def _com_o_mutante(bancada, tarefa):
    if not tarefa.testes:
        return DESCOBERTO
    if tarefa.confere_importacao and not importa(bancada, tarefa.mutante.arquivo):
        return INVALIDO
    resultado = corrida.pytest(bancada, sorted(tarefa.testes), limite=tarefa.limite, extras=("-x",))
    return _estado_da_corrida(resultado.codigo)


def julgar(bancada, tarefa):
    alvo = Path(bancada) / tarefa.mutante.arquivo
    original = alvo.read_bytes()
    mutado = mutantes.aplicar(original.decode("utf-8", errors="replace"), tarefa.mutante)
    if mutado is None:
        return Julgado(tarefa.mutante, ERRO, len(tarefa.testes))
    alvo.write_bytes(mutado.encode("utf-8"))
    try:
        estado = _com_o_mutante(bancada, tarefa)
    finally:
        alvo.write_bytes(original)
    return Julgado(tarefa.mutante, estado, len(tarefa.testes))


def placar(julgados):
    contagem = Counter(julgado.estado for julgado in julgados)
    mortos = sum(contagem[estado] for estado in CONTAM_COMO_MORTOS)
    vivos = sum(contagem[estado] for estado in CONTAM_COMO_VIVOS)
    return {
        "julgados": len(julgados),
        "mortos": mortos,
        "vivos": vivos,
        "fora_da_conta": len(julgados) - mortos - vivos,
        "por_estado": dict(sorted(contagem.items())),
        "sobreviventes": [
            {"mutante": j.mutante.nome, "estado": j.estado, "testes": j.testes}
            for j in julgados if j.estado in CONTAM_COMO_VIVOS
        ],
        "erros": [j.mutante.nome for j in julgados if j.estado == ERRO],
    }
