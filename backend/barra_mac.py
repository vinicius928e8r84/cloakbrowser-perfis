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


def posicao(limites, marca, cursor, altura_tela):
    x, y = limites["X"], limites["Y"]
    largura, altura = limites["Width"], limites["Height"]
    if largura < 650 or altura < 210:
        return None
    if x <= cursor[0] <= x + largura and y <= cursor[1] <= y + 90:
        return None
    if marca in (82, 98, 146):
        return x + 124, altura_tela - y - 75, marca, 24
    return x + 3, altura_tela - y - 75, 114, 24


def fontes(kit):
    base = kit.NSFont.systemFontOfSize_weight_(11.5, kit.NSFontWeightSemibold)
    tracos = {kit.NSFontWeightTrait: kit.NSFontWeightSemibold, kit.NSFontWidthTrait: -0.2}
    descritor = base.fontDescriptor().fontDescriptorByAddingAttributes_({kit.NSFontTraitsAttribute: tracos})
    return base, kit.NSFont.fontWithDescriptor_size_(descritor, 11) or base


class Etiqueta:
    def __init__(self, kit, quartz):
        self.kit = kit
        self.quartz = quartz
        self.perfis = {}
        self.ultimo = None
        self.fontes = fontes(kit)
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
        texto.setAlignment_(kit.NSTextAlignmentCenter)
        texto.setTextColor_(kit.NSColor.whiteColor())
        texto.setLineBreakMode_(kit.NSLineBreakByTruncatingMiddle)
        texto.setUsesSingleLineMode_(True)
        fundo.addSubview_(texto)
        self.painel = painel
        self.texto = texto

    def destino(self):
        kit, q = self.kit, self.quartz
        ativo = kit.NSWorkspace.sharedWorkspace().frontmostApplication()
        if not ativo or not ativo.executableURL():
            return None
        nome, marca = self.perfis.get(os.path.realpath(ativo.executableURL().path()), ("", 0))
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
        quadro = posicao(limites, marca, mouse, altura)
        return (nome, quadro) if quadro else None

    def apresentar(self, nome, largura):
        kit = self.kit
        texto = kit.NSString.stringWithString_(nome)
        normal, condensada = self.fontes
        medida = texto.sizeWithAttributes_({kit.NSFontAttributeName: normal}).width
        icone = medida <= largura - 39
        self.icone.setHidden_(not icone)
        self.texto.setFont_(normal if medida <= largura - 16 else condensada)
        self.texto.setStringValue_(nome)
        inicio = 24 if icone else 4
        self.texto.setFrame_(kit.NSMakeRect(inicio, 5, largura - inicio - 4, 15))

    def atualizar(self, _):
        try:
            destino = self.destino()
            if destino == self.ultimo:
                return
            if destino:
                nome, quadro = destino
                self.apresentar(nome, quadro[2])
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
                etiqueta.perfis = {k: (nome_visivel(v), largura) for k, (v, largura) in json.loads(linha).items()}
        finally:
            AppKit.NSOperationQueue.mainQueue().addOperationWithBlock_(lambda: app.terminate_(None))

    threading.Thread(target=receber, daemon=True).start()
    AppKit.NSTimer.scheduledTimerWithTimeInterval_repeats_block_(0.1, True, etiqueta.atualizar)
    app.run()


if __name__ == "__main__":
    executar()
