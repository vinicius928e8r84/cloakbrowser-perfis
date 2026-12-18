import asyncio
from dataclasses import dataclass, field
from time import monotonic
from uuid import uuid4

from fastapi import HTTPException


@dataclass
class Controle:
    modo: str = 'agente'
    operador: str | None = None
    trava: asyncio.Lock = field(default_factory=asyncio.Lock)
    interromper: asyncio.Event = field(default_factory=asyncio.Event)
    desconectado: asyncio.Event = field(default_factory=asyncio.Event)
    revisao: str = field(default_factory=lambda: uuid4().hex)
    abas: dict = field(default_factory=dict)
    selecionada: str | None = None
    documento: tuple | None = None

    ultima_presenca: float = 0
    expiracao: asyncio.TimerHandle | None = None

    def verificar_abandono(self):
        self.expiracao = None
        if self.modo != 'manual':
            return
        if not self.trava.locked():
            self.verificar_presenca()
        if self.modo == 'manual':
            restante = max(1, self.ultima_presenca + 60 - monotonic())
            self.expiracao = asyncio.get_running_loop().call_later(restante, self.verificar_abandono)

    def verificar_presenca(self, pessoa=None):
        if self.modo != 'manual':
            return
        agora = monotonic()
        if agora - self.ultima_presenca >= 60:
            self.mudar('aguardando', self.operador)
        elif pessoa == self.operador:
            self.ultima_presenca = agora

    def observar(self, aba):
        atual = (aba, self.abas[aba].url) if aba else None
        if atual != self.documento:
            self.revisao = uuid4().hex
            self.documento = atual

    def conferir(self, pessoa):
        if self.modo == 'transferindo' or self.operador not in (None, pessoa):
            raise HTTPException(409, 'Outro operador está no controle.')

    def mudar(self, modo, pessoa):
        self.conferir(pessoa)
        if modo == 'agente' and self.modo == 'agente':
            return
        if modo != self.modo:
            self.revisao = uuid4().hex
        self.modo = modo
        if modo == 'manual':
            self.ultima_presenca = monotonic()
            if self.expiracao is None:
                try:
                    loop = asyncio.get_running_loop()
                except RuntimeError:
                    loop = None
                if loop:
                    self.expiracao = loop.call_later(60, self.verificar_abandono)
        elif self.expiracao:
            self.expiracao.cancel()
            self.expiracao = None
        self.operador = pessoa if modo in ('manual', 'transferindo') else None
        if modo == 'agente':
            self.selecionada = None
            self.interromper = asyncio.Event()
        else:
            self.interromper.set()

    def listar(self, paginas):
        self.abas = {k: p for k, p in self.abas.items() if p in paginas}
        for pagina in paginas:
            if pagina not in self.abas.values():
                self.abas[uuid4().hex] = pagina
        if self.selecionada not in self.abas:
            self.selecionada = None
        return self.abas
