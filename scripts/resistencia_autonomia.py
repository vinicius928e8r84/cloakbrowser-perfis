import argparse
import asyncio
import json
import sys
import time
from pathlib import Path
from uuid import uuid4

from backend.fila_laboratorio import Fila


def conferir(fila, ciclo, pausas, inicio):
    tarefas = fila.listar('teste')
    ativos = [t['perfil'] for t in tarefas if t['estado'] == 'executando']
    if len(tarefas) != 100 or len(set(ativos)) != len(ativos) or len(ativos) > 2:
        raise RuntimeError('Quantidade de tarefas ou exclusividade divergente.')
    with fila.transacao() as db:
        if not all(fila.confere(db, t) for t in db.execute('SELECT * FROM tarefas')):
            raise RuntimeError('Histórico divergente.')
        provas = db.execute('SELECT COUNT(*) FROM provas').fetchone()[0]
    resumo = dict(ciclo=ciclo, segundos=round(time.monotonic() - inicio), passos=provas,
                  concluidas=sum(t['estado'] == 'concluida' for t in tarefas), pausas=len(pausas))
    if ciclo % 10 == 0:
        sys.stdout.write(json.dumps(resumo) + '\n')
        sys.stdout.flush()
    return resumo


async def executar(intervalo):
    pasta = Path(__file__).resolve().parents[1] / '.test-data' / str(uuid4())
    pasta.mkdir(parents=True)
    banco = pasta / 'fila.sqlite'
    fila = Fila(banco)
    inicio = time.monotonic()
    pausas = {}
    for i in range(100):
        for _ in range(2):
            fila.incluir('teste', str(i), 1 + i % 10)
    for ciclo in range(601):
        await asyncio.sleep(max(0, inicio + ciclo * intervalo - time.monotonic()))
        if ciclo in (60, 210, 390):
            fila = Fila(banco)
            fila.recuperar()
        for t in fila.listar('teste'):
            chave = t['id']
            if t['estado'] == 'revisar' or (t['estado'] == 'pausada' and ciclo - pausas[chave][0] >= 3):
                if t['estado'] == 'pausada' and t['passo'] != pausas[chave][1]:
                    raise RuntimeError('Tarefa avançou durante a pausa.')
                fila.comando('teste', chave, t['revisao'], 'continuar')
            elif t['estado'] == 'executando' and int(chave) % 5 == 0 and t['passo'] == 5 and chave not in pausas:
                fila.comando('teste', chave, t['revisao'], 'pausar')
                pausas[chave] = ciclo, t['passo']
        fila.ciclo()
        resumo = conferir(fila, ciclo, pausas, inicio)
    if resumo['concluidas'] != 100 or resumo['passos'] != 1000 or resumo['pausas'] != 20:
        raise RuntimeError('Ensaio incompleto.')


if __name__ == '__main__':
    argumentos = argparse.ArgumentParser()
    argumentos.add_argument('--duas-horas', action='store_true')
    asyncio.run(executar(12 if argumentos.parse_args().duas_horas else 0))
