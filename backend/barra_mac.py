from __future__ import annotations

import json
import logging
import os
import sys
import threading
import unicodedata

logger = logging.getLogger("cloakbrowser.manager.barra")
INICIO = 124
ETIQUETA = 146
ALTURA = 24
TOPO = 51


def nome_visivel(nome):
    texto = " ".join(nome.split())
    return "".join(c for c in texto if unicodedata.category(c) not in {"Cc", "Cf"})[:180]


def posicao(limites, altura_tela):
    x, y = limites["X"], limites["Y"]
    largura, altura = limites["Width"], limites["Height"]
    if largura < 650 or altura < 210:
        return None
    return x + INICIO, altura_tela - y - TOPO - ALTURA, ETIQUETA, ALTURA


def faixa_endereco(limites, marca):
    deslocamento = marca if marca in (82, 98) else 2
    inicio = INICIO + deslocamento
    fim = limites["Width"] - 190
    return (limites["X"] + inicio, limites["Y"] + TOPO, fim - inicio, ALTURA)


def ler_faixa(q, numero, faixa):
    if not q.CGPreflightScreenCaptureAccess():
        return None
    return q.CGWindowListCreateImage(
        q.CGRectMake(*faixa), q.kCGWindowListOptionIncludingWindow, numero,
        q.kCGWindowImageBoundsIgnoreFraming | q.kCGWindowImageBestResolution,
    )


def logo_chrome(bitmap, escala):
    def brilho(x, y):
        pixel = bitmap.colorAtX_y_(int((x + 0.5) * escala), int((y + 0.5) * escala))
        return pixel.greenComponent()

    fundo = brilho(26, 2)
    centro_e_arcos = ((10, 11), (13, 12), (12, 6), (8, 8), (6, 12), (9, 16), (16, 15), (17, 11))
    intervalos = ((12, 8), (8, 11), (15, 12), (12, 15), (16, 8))
    return (all(abs(brilho(x, y) - fundo) > 0.26 for x, y in centro_e_arcos)
            and all(abs(brilho(x, y) - fundo) < 0.18 for x, y in intervalos))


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
        self.endereco = kit.NSImageView.alloc().initWithFrame_(kit.NSZeroRect)
        self.endereco.setImageScaling_(kit.NSImageScaleAxesIndependently)
        painel.contentView().addSubview_(self.endereco)
        self.base = kit.NSView.alloc().initWithFrame_(kit.NSMakeRect(4, 0, ETIQUETA - 4, ALTURA))
        self.base.setWantsLayer_(True)
        painel.contentView().addSubview_(self.base)
        fundo = kit.NSView.alloc().initWithFrame_(kit.NSMakeRect(0, 0, ETIQUETA, ALTURA))
        painel.contentView().addSubview_(fundo)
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
        quadro = posicao(limites, altura)
        if not quadro:
            return None
        faixa = None if marca == ETIQUETA else faixa_endereco(limites, marca)
        return nome, quadro, janela["kCGWindowNumber"], faixa, marca is None

    def exibir_endereco(self, numero, faixa, mista):
        kit, q = self.kit, self.quartz
        imagem = ler_faixa(q, numero, faixa)
        if imagem is None:
            return None
        largura = faixa[2]
        escala = q.CGImageGetHeight(imagem) / ALTURA
        if not escala or abs(q.CGImageGetWidth(imagem) - largura * escala) > 1:
            return None
        bitmap = kit.NSBitmapImageRep.alloc().initWithCGImage_(imagem)
        if mista and logo_chrome(bitmap, escala):
            return 0
        cor = bitmap.colorAtX_y_(int(26 * escala), int(2 * escala))
        self.base.layer().setBackgroundColor_(cor.CGColor())
        tamanho = kit.NSMakeSize(largura, ALTURA)
        original = kit.NSImage.alloc().initWithCGImage_size_(imagem, tamanho)
        self.endereco.setImage_(original)
        return largura

    def ocultar(self):
        self.painel.orderOut_(None)
        self.endereco.setImage_(None)
        self.ultimo = None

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
            if not destino:
                if self.ultimo:
                    self.ocultar()
                return
            nome, quadro, numero, faixa, mista = destino
            trecho = self.exibir_endereco(numero, faixa, mista) if faixa else 0
            if trecho is None:
                self.ocultar()
                return
            estado = (destino, trecho)
            if estado == self.ultimo:
                return
            x, y, largura, altura = quadro
            total = faixa[0] + trecho - x if trecho else largura
            self.apresentar(nome, largura)
            self.endereco.setHidden_(not trecho)
            self.base.setHidden_(not trecho)
            if not trecho:
                self.endereco.setImage_(None)
            self.endereco.setFrame_(self.kit.NSMakeRect(largura, 0, total - largura, altura))
            self.painel.setFrame_display_(self.kit.NSMakeRect(x, y, total, altura), True)
            self.painel.orderFrontRegardless()
            self.ultimo = estado
        except Exception:
            self.ocultar()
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
