from __future__ import annotations

from collections.abc import Callable

VOLTA_APOS_EM_SEGUNDOS = 60.0
USO_NORMAL_APOS_EM_SEGUNDOS = 300.0

LIVRE = "livre"
PAUSADA = "pausada"
ASSUMIDA = "assumida"

USADO_A_MAO = "Você usou a janela, então o perfil virou uso normal e o aquecimento não contou."
JANELA_FECHADA = "A janela foi fechada no meio, então o aquecimento parou e não contou. Use Aquecer de novo."


class Interrupcao(BaseException):
    pass


class UsoNormal(Interrupcao):
    pass


class JanelaFechada(Interrupcao):
    pass


class Mao:

    def __init__(self, relogio: Callable[[], float]):
        self._relogio = relogio
        self.situacao = LIVRE
        self.fechada = False
        self.voltou = False
        self._desde = 0.0
        self._ultimo_toque = 0.0
        self._pausado = 0.0

    def mexeu(self) -> None:
        if self.situacao == ASSUMIDA or self.fechada:
            return
        agora = self._relogio()
        if self.situacao == LIVRE:
            self.situacao = PAUSADA
            self._desde = agora
        self._ultimo_toque = agora

    def assumir(self) -> None:
        if self.situacao == PAUSADA:
            self._pausado += self._relogio() - self._desde
        self.situacao = ASSUMIDA

    def fechou(self) -> None:
        self.fechada = True

    def avaliar(self) -> str:
        if self.situacao != PAUSADA:
            return self.situacao
        agora = self._relogio()
        if agora - self._ultimo_toque >= VOLTA_APOS_EM_SEGUNDOS:
            self._pausado += agora - self._desde
            self.situacao = LIVRE
            self.voltou = True
        elif agora - self._desde >= USO_NORMAL_APOS_EM_SEGUNDOS:
            self.assumir()
        return self.situacao

    def tempo_pausado(self) -> float:
        corrente = self._relogio() - self._desde if self.situacao == PAUSADA else 0.0
        return self._pausado + corrente

    def pausada(self) -> bool:
        return self.situacao == PAUSADA

    def retomada(self) -> bool:
        voltou, self.voltou = self.voltou, False
        return voltou
