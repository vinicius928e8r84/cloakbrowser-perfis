from __future__ import annotations

import json
import logging
import os
import sys
import threading
import unicodedata

logger = logging.getLogger("cloakbrowser.manager.barra")


def nome_visivel(nome):
    texto = " ".join(nome.split())
    return "".join(c for c in texto if unicodedata.category(c) not in {"Cc", "Cf"})[:180]


def posicao(limites, largura_nome, cursor, altura_tela):
    x, y = limites["X"], limites["Y"]
    largura, altura = limites["Width"], limites["Height"]
    if largura < 650 or altura < 210:
        return None
    if x <= cursor[0] <= x + largura and y <= cursor[1] <= y + 90:
        return None
    direita = x + largura - min(238, int(largura * 0.24))
    disponivel = min(264, int(largura * 0.21), direita - x - 370)
    tamanho = min(disponivel, largura_nome + 42)
    return direita - tamanho, altura_tela - y - 75, tamanho, 24


class Etiqueta:
    def __init__(self, kit, quartz):
        self.kit = kit
        self.quartz = quartz
        self.perfis = {}
        self.ultimo = None
        self.fonte = kit.NSFont.systemFontOfSize_weight_(13, kit.NSFontWeightSemibold)
        painel = kit.NSPanel.alloc().initWithContentRect_styleMask_backing_defer_(
            kit.NSMakeRect(0, 0, 200, 24), kit.NSWindowStyleMaskNonactivatingPanel,
            kit.NSBackingStoreBuffered, False,
        )
        painel.setOpaque_(False)
        painel.setBackgroundColor_(kit.NSColor.clearColor())
        painel.setHasShadow_(False)
        painel.setIgnoresMouseEvents_(True)
        painel.setHidesOnDeactivate_(False)
        painel.setLevel_(kit.NSFloatingWindowLevel)
        painel.setCollectionBehavior_(kit.NSWindowCollectionBehaviorCanJoinAllSpaces |
                                      kit.NSWindowCollectionBehaviorIgnoresCycle |
                                      kit.NSWindowCollectionBehaviorFullScreenAuxiliary)
        painel.setAnimationBehavior_(kit.NSWindowAnimationBehaviorNone)
        fundo = painel.contentView()
        fundo.setWantsLayer_(True)
        fundo.layer().setCornerRadius_(12)
        fundo.layer().setBackgroundColor_(kit.NSColor.colorWithSRGBRed_green_blue_alpha_(
            6 / 255, 114 / 255, 234 / 255, 1,
        ).CGColor())
        self.icone = kit.NSImageView.alloc().initWithFrame_(kit.NSMakeRect(8, 4, 16, 16))
        self.icone.setImage_(kit.NSImage.imageWithSystemSymbolName_accessibilityDescription_("person", "Perfil"))
        self.icone.setContentTintColor_(kit.NSColor.whiteColor())
        fundo.addSubview_(self.icone)
        texto = kit.NSTextField.labelWithString_("")
        texto.setFont_(self.fonte)
        texto.setTextColor_(kit.NSColor.whiteColor())
        texto.setLineBreakMode_(kit.NSLineBreakByTruncatingTail)
        texto.setUsesSingleLineMode_(True)
        fundo.addSubview_(texto)
        self.painel = painel
        self.texto = texto

    def destino(self):
        kit, q = self.kit, self.quartz
        ativo = kit.NSWorkspace.sharedWorkspace().frontmostApplication()
        if not ativo or not ativo.executableURL():
            return None
        nome = self.perfis.get(os.path.realpath(ativo.executableURL().path()))
        if not nome:
            return None
        if q.CGEventSourceSecondsSinceLastEventType(q.kCGEventSourceStateCombinedSessionState, q.kCGEventKeyDown) < 1.5:
            return None
        opcoes = q.kCGWindowListOptionOnScreenOnly | q.kCGWindowListExcludeDesktopElements
        janelas = q.CGWindowListCopyWindowInfo(opcoes, q.kCGNullWindowID) or []
        janela = next((j for j in janelas if j["kCGWindowLayer"] == 0 and j["kCGWindowAlpha"] > 0), None)
        if not janela or janela["kCGWindowOwnerPID"] != ativo.processIdentifier():
            return None
        limites = janela["kCGWindowBounds"]
        telas = kit.NSScreen.screens()
        if not telas:
            return None
        altura = telas[0].frame().size.height
        for tela in telas:
            quadro = tela.frame()
            if (abs(limites["Y"] - (altura - quadro.origin.y - quadro.size.height)) < 2
                    and limites["Height"] >= quadro.size.height - 2):
                return None
        cursor = kit.NSEvent.mouseLocation()
        mouse = (cursor.x, altura - cursor.y)
        texto = kit.NSString.stringWithString_(nome)
        largura = int(texto.sizeWithAttributes_({kit.NSFontAttributeName: self.fonte}).width + 1)
        quadro = posicao(limites, largura, mouse, altura)
        return (nome, quadro) if quadro else None

    def atualizar(self, _):
        try:
            destino = self.destino()
            if destino == self.ultimo:
                return
            if destino:
                nome, quadro = destino
                self.texto.setStringValue_(nome)
                self.texto.setFrame_(self.kit.NSMakeRect(27, 4, quadro[2] - 34, 17))
                self.painel.setFrame_display_(self.kit.NSMakeRect(*quadro), True)
                self.painel.orderFrontRegardless()
            else:
                self.painel.orderOut_(None)
            self.ultimo = destino
        except Exception:
            self.painel.orderOut_(None)
            self.ultimo = None
            logger.exception("Não foi possível posicionar a etiqueta")
            self.kit.NSApplication.sharedApplication().terminate_(None)


def executar():
    import AppKit
    import Quartz

    app = AppKit.NSApplication.sharedApplication()
    app.setActivationPolicy_(AppKit.NSApplicationActivationPolicyProhibited)
    etiqueta = Etiqueta(AppKit, Quartz)

    def receber():
        try:
            for linha in sys.stdin.buffer:
                etiqueta.perfis = {k: nome_visivel(v) for k, v in json.loads(linha).items()}
        finally:
            AppKit.NSOperationQueue.mainQueue().addOperationWithBlock_(lambda: app.terminate_(None))

    threading.Thread(target=receber, daemon=True).start()
    AppKit.NSTimer.scheduledTimerWithTimeInterval_repeats_block_(0.1, True, etiqueta.atualizar)
    app.run()


if __name__ == "__main__":
    executar()
