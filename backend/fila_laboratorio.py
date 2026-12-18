import asyncio
import os
import sqlite3
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from . import crm_identidade, database

@asynccontextmanager
async def laboratorio(app):
    raiz = Path(__file__).resolve().parents[1] / '.test-data'
    if os.getenv('CLOCAP_LAB_FILA') != '1' or not database.DATA_DIR.resolve().is_relative_to(raiz):
        yield
        return
    fila = Fila(database.DATA_DIR / 'fila-laboratorio.sqlite')
    fila.recuperar()
    app.state.fila_laboratorio = fila

    async def executar():
        while True:
            await asyncio.sleep(3)
            await asyncio.to_thread(fila.ciclo)

    tarefa = asyncio.create_task(executar())
    try:
        yield
    finally:
        tarefa.cancel()
        await asyncio.gather(tarefa, return_exceptions=True)
        del app.state.fila_laboratorio


router = APIRouter(lifespan=laboratorio)
PASSOS = 10
LIMITE = 2


class Fila:
    def __init__(self, arquivo):
        self.arquivo = arquivo
        with self.transacao() as db:
            db.execute('''CREATE TABLE IF NOT EXISTS tarefas (
                ordem INTEGER PRIMARY KEY, id TEXT UNIQUE, dono TEXT, perfil INTEGER,
                estado TEXT, passo INTEGER DEFAULT 0, revisao INTEGER DEFAULT 1)''')
            db.execute('''CREATE TABLE IF NOT EXISTS rascunhos (
                dono TEXT PRIMARY KEY, objetivo TEXT, resultado TEXT, limites TEXT, revisao INTEGER)''')
            db.execute('''CREATE TABLE IF NOT EXISTS provas (
                tarefa TEXT, passo INTEGER, perfil INTEGER, PRIMARY KEY(tarefa, passo))''')

    @contextmanager
    def transacao(self):
        db = sqlite3.connect(self.arquivo, timeout=5)
        db.row_factory = sqlite3.Row
        try:
            with db:
                db.execute('BEGIN IMMEDIATE')
                yield db
        finally:
            db.close()

    def listar(self, dono):
        with self.transacao() as db:
            return [dict(t) for t in db.execute('''SELECT id, perfil, estado, passo, revisao FROM tarefas
                WHERE dono=? ORDER BY ordem''', (dono,))]

    def incluir(self, dono, chave, perfil):
        with self.transacao() as db:
            anterior = db.execute('SELECT * FROM tarefas WHERE id=?', (chave,)).fetchone()
            if anterior:
                if (anterior['dono'], anterior['perfil']) != (dono, perfil):
                    raise ValueError('Identificador em uso.')
                return
            db.execute("INSERT INTO tarefas(id,dono,perfil,estado) VALUES (?,?,?,'fila')", (chave, dono, perfil))

    def recuperar(self):
        with self.transacao() as db:
            db.execute("UPDATE tarefas SET estado='revisar', revisao=revisao+1 WHERE estado='executando'")

    def comando(self, dono, chave, revisao, acao):
        permitidos = {'pausar': ('executando', 'fila'), 'continuar': ('pausada', 'revisar'),
                      'cancelar': ('fila', 'executando', 'pausada', 'revisar')}
        with self.transacao() as db:
            t = db.execute('SELECT * FROM tarefas WHERE dono=? AND id=? AND revisao=?',
                           (dono, chave, revisao)).fetchone()
            if not t or t['estado'] not in permitidos.get(acao, ()):
                raise ValueError('A execução mudou. Confira o estado atual.')
            if acao == 'continuar' and not self.confere(db, t):
                raise ValueError('Histórico divergente. Não é seguro continuar.')
            destino = {'pausar': 'pausada', 'continuar': 'fila', 'cancelar': 'cancelada'}[acao]
            db.execute('UPDATE tarefas SET estado=?, revisao=revisao+1 WHERE id=?', (destino, chave))

    @staticmethod
    def confere(db, t):
        registros = db.execute('SELECT perfil, passo FROM provas WHERE tarefa=? ORDER BY passo', (t['id'],))
        return [tuple(r) for r in registros] == [(t['perfil'], i) for i in range(1, t['passo'] + 1)]

    def ciclo(self):
        with self.transacao() as db:
            ativos = list(db.execute("SELECT * FROM tarefas WHERE estado='executando'"))
            for t in ativos:
                passo = t['passo'] + 1
                if not self.confere(db, t):
                    db.execute("UPDATE tarefas SET estado='revisar', revisao=revisao+1 WHERE id=?", (t['id'],))
                    continue
                db.execute('INSERT INTO provas VALUES (?,?,?)', (t['id'], passo, t['perfil']))
                estado = 'concluida' if passo == PASSOS else 'executando'
                db.execute('UPDATE tarefas SET passo=?, estado=?, revisao=revisao+1 WHERE id=?',
                           (passo, estado, t['id']))
            vagas = LIMITE - db.execute("SELECT COUNT(*) FROM tarefas WHERE estado='executando'").fetchone()[0]
            if vagas > 0:
                db.execute('''UPDATE tarefas SET estado='executando', revisao=revisao+1 WHERE id IN (
                    SELECT t.id FROM tarefas t WHERE t.estado='fila' AND NOT EXISTS (
                        SELECT 1 FROM tarefas a WHERE a.dono=t.dono AND a.perfil=t.perfil AND
                        (a.estado='executando' OR (a.estado IN ('fila','pausada','revisar') AND a.ordem<t.ordem)))
                    ORDER BY t.ordem LIMIT ?)''', (vagas,))


class Pedido(BaseModel):
    model_config = ConfigDict(extra='forbid')
    id: UUID
    acao: str
    perfil: int = Field(default=1, ge=1, le=10)
    revisao: int = Field(default=0, ge=0)


def acesso(request):
    fila = getattr(request.app.state, 'fila_laboratorio', None)
    if fila is None:
        raise HTTPException(404, 'Laboratório desligado.')
    pessoa = crm_identidade.pessoa_atual(request)
    if pessoa.get('virtual') or pessoa.get('nome') != 'Teste-MacBook' or pessoa.get('papel') != 'admin':
        raise HTTPException(403, 'Use a conta de teste do laboratório.')
    return fila, pessoa['id']


class Rascunho(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    objetivo: str = Field(min_length=1, max_length=500)
    resultado: str = Field(min_length=1, max_length=500)
    limites: str = Field(min_length=1, max_length=500)
    revisao: int = Field(ge=0)


@router.get('/api/laboratorio/objetivo')
def objetivo(request: Request):
    fila, dono = acesso(request)
    with fila.transacao() as db:
        salvo = db.execute('SELECT objetivo, resultado, limites, revisao FROM rascunhos WHERE dono=?', (dono,)).fetchone()
        return dict(salvo) if salvo else None


@router.put('/api/laboratorio/objetivo')
def salvar(request: Request, pedido: Rascunho):
    fila, dono = acesso(request)
    with fila.transacao() as db:
        anterior = db.execute('SELECT revisao FROM rascunhos WHERE dono=?', (dono,)).fetchone()
        if pedido.revisao != (anterior[0] if anterior else 0):
            raise HTTPException(409, 'Rascunho alterado. Releia antes de salvar.')
        db.execute('INSERT OR REPLACE INTO rascunhos VALUES (?,?,?,?,?)',
                   (dono, pedido.objetivo, pedido.resultado, pedido.limites, pedido.revisao + 1))
    return {**pedido.model_dump(), 'revisao': pedido.revisao + 1}


@router.get('/api/laboratorio/fila')
def consultar(request: Request):
    fila, dono = acesso(request)
    return fila.listar(dono)


@router.post('/api/laboratorio/fila')
def alterar(request: Request, pedido: Pedido):
    fila, dono = acesso(request)
    try:
        if pedido.acao == 'incluir':
            fila.incluir(dono, str(pedido.id), pedido.perfil)
        else:
            fila.comando(dono, str(pedido.id), pedido.revisao, pedido.acao)
    except ValueError as erro:
        raise HTTPException(409, str(erro)) from erro
    return fila.listar(dono)
