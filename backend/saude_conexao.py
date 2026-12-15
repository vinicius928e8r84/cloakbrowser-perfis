from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from ipaddress import ip_address
import re
from time import monotonic, time

def consultar(proxy):
    from cloakbrowser.geoip import resolve_proxy_exit_ip

    inicio = monotonic()
    ip = resolve_proxy_exit_ip(proxy)
    return {"ip": ip, "ok": bool(ip), "latency_ms": round((monotonic() - inicio) * 1000)}


def _ip(valor):
    try:
        return str(ip_address(valor)) if isinstance(valor, str) and "%" not in valor else None
    except ValueError:
        return None


def _ips(texto):
    return sorted({ip for item in texto.split() if (ip := _ip(item.strip("[](),")))})


def ler_resultado(texto):
    inicio = texto.partition("Your IP addresses")[2]
    rede, _, restante = inicio.partition("WebRTC detection")
    partes = re.split(r"DNS (?:Address|detection)", restante, maxsplit=1, flags=re.I)
    rtc, dns = partes[0], partes[1] if len(partes) > 1 else ""
    ips = _ips(rede)
    if not ips or not restante:
        return None
    dns = dns.partition("If you are now")[0].partition("Torrent Address")[0]
    servidores = re.search(r"\b(\d{1,4})\s+servers? detected", dns, re.I)
    resolvers = _ips(dns)
    return {
        "quando": int(time() * 1000),
        "ips": ips,
        "webrtc": _ips(rtc.partition("If you are now")[0]),
        "dns": int(servidores[1]) if servidores else None,
        "resolvedores": resolvers[:30],
        "ipv6": "indisponivel" if "IPv6 test not reachable" in rede else
                "presente" if any(":" in ip for ip in ips) else "pendente",
    }


async def ler_aba(contexto):
    abas = [p for p in contexto.pages if p.url == "https://ipleak.net/"]
    if len(abas) != 1:
        return None
    aba = abas[0]
    try:
        texto = await aba.locator("body").inner_text(timeout=2500)
        if aba.url == "https://ipleak.net/":
            return ler_resultado(texto[:32000])
    except Exception:
        return None


@dataclass
class Monitor:
    proxy: str | None = field(default=None, repr=False)
    tarefa: asyncio.Task | None = field(default=None, repr=False)
    inicio: float = 0
    horario: float = 0
    fim: float | None = None
    minutos: int = 0
    inicial: str | None = None
    anterior: str | None = None
    trocas: int = 0
    falhas: int = 0
    lacunas: int = 0
    historico: list = field(default_factory=list)
    leitura: dict | None = None

    @property
    def ativo(self):
        return self.tarefa is not None and not self.tarefa.done()

    def registrar(self, resultado):
        ip = _ip(resultado.get("ip")) if resultado.get("ok") else None
        evento = "ok"
        if not ip:
            self.falhas += 1
            evento = "falha"
        else:
            if not self.inicial:
                self.inicial = ip
                evento = "inicio"
            elif self.anterior != ip:
                self.trocas += 1
                evento = "troca"
            elif self.historico and self.historico[-1]["evento"] == "falha":
                evento = "retorno"
            self.anterior = ip
        self.historico.append({
            "quando": int(time() * 1000), "ip": ip, "evento": evento,
            "ms": resultado.get("latency_ms") if ip else None,
        })

    def _agora(self):
        return max(monotonic(), self.inicio + max(0, time() - self.horario))

    async def _medir(self):
        limite = self.inicio + self.minutos * 60
        proxima = self.inicio
        try:
            while True:
                agora = self._agora()
                if agora - proxima >= 60:
                    self.lacunas += int((min(agora, limite) - proxima) // 60)
                try:
                    resultado = await asyncio.wait_for(asyncio.to_thread(consultar, self.proxy), 30)
                except Exception:
                    resultado = {}
                self.registrar(resultado)
                if agora >= limite:
                    break
                proxima = min(limite, proxima + (1 + int(max(0, agora - proxima) // 60)) * 60)
                await asyncio.sleep(max(0, proxima - self._agora()))
        finally:
            self.fim = self._agora()

    def iniciar(self, minutos):
        if self.ativo or not self.proxy or minutos not in (15, 60, 360, 1440):
            return False
        self.inicio, self.horario = monotonic(), time()
        self.fim, self.minutos = None, minutos
        self.trocas = self.falhas = self.lacunas = 0
        self.inicial = self.anterior = None
        self.historico = []
        self.leitura = None
        self.tarefa = asyncio.create_task(self._medir())
        return True

    async def parar(self):
        if self.ativo:
            self.tarefa.cancel()
            await asyncio.gather(self.tarefa, return_exceptions=True)
            if self.fim is None:
                self.fim = self._agora()

    def resumo(self):
        agora = self.fim if self.fim is not None else self._agora()
        return {
            "ativo": self.ativo, "minutos": self.minutos, "inicial": self.inicial,
            "trocas": self.trocas, "falhas": self.falhas, "lacunas": self.lacunas,
            "segundos": int(agora - self.inicio) if self.minutos else 0,
            "amostras": len(self.historico), "historico": self.historico[-30:][::-1],
            "leitura": self.leitura,
        }
