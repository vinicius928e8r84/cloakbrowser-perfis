const FONTES = [
  "Arial", "Arial Black", "Arial Narrow", "Avenir", "Avenir Next", "Baskerville", "Big Caslon", "Bradley Hand",
  "Brush Script MT", "Calibri", "Cambria", "Candara", "Century Gothic", "Chalkboard", "Comic Sans MS", "Consolas",
  "Copperplate", "Courier", "Courier New", "Didot", "Futura", "Geneva", "Georgia", "Gill Sans", "Helvetica",
  "Helvetica Neue", "Hoefler Text", "Impact", "Lucida Grande", "Marker Felt", "Menlo", "Monaco", "Noteworthy",
  "Optima", "Palatino", "Papyrus", "SF Pro Text", "SF Mono", "Segoe UI", "Skia", "Tahoma", "Times", "Times New Roman",
  "Trebuchet MS", "Verdana", "Zapfino", "Apple Color Emoji", "Apple SD Gothic Neo", "PingFang SC", "Hiragino Sans",
  "Roboto", "Ubuntu", "Open Sans", "Fira Code", "JetBrains Mono", "Source Code Pro", "Cascadia Code", "Inter"
];
const PERMISSOES = [
  "geolocation", "notifications", "camera", "microphone", "midi", "clipboard-read", "clipboard-write",
  "persistent-storage", "push", "background-sync", "accelerometer", "gyroscope", "magnetometer", "screen-wake-lock",
  "idle-detection", "local-fonts", "window-management", "storage-access"
];
const CODECS = [
  'video/mp4; codecs="avc1.42E01E"', 'video/mp4; codecs="hev1.1.6.L93.B0"', 'video/webm; codecs="vp8"',
  'video/webm; codecs="vp9"', 'video/mp4; codecs="av01.0.05M.08"', "audio/mpeg", 'audio/mp4; codecs="mp4a.40.2"',
  'audio/ogg; codecs="vorbis"', 'audio/ogg; codecs="opus"', "audio/wav", "audio/flac"
];
const ESPERA_WEBRTC_MS = 2500;
const ESPERA_IP_MS = 6000;
const SERVICO_DE_IP = new URLSearchParams(location.search).get("ip") || "https://api.ipify.org?format=json";

async function sha256(texto) {
  const dados = new TextEncoder().encode(texto);
  const resumo = await crypto.subtle.digest("SHA-256", dados);
  return [...new Uint8Array(resumo)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

function consulta(texto) {
  return window.matchMedia(texto).matches;
}

function primeira(opcoes, texto) {
  const achada = opcoes.find((o) => consulta(`(${texto}: ${o})`));
  return achada === undefined ? null : achada;
}

function tela() {
  const s = window.screen;
  return {
    width: s.width, height: s.height, availWidth: s.availWidth, availHeight: s.availHeight,
    colorDepth: s.colorDepth, pixelDepth: s.pixelDepth, orientacao: s.orientation ? s.orientation.type : null,
    devicePixelRatio: window.devicePixelRatio,
    resolucao_1x: consulta("(min-resolution: 1dppx)"), resolucao_2x: consulta("(min-resolution: 2dppx)"),
    resolucao_3x: consulta("(min-resolution: 3dppx)")
  };
}

function janela() {
  return {
    innerWidth: window.innerWidth, innerHeight: window.innerHeight, outerWidth: window.outerWidth,
    outerHeight: window.outerHeight, screenX: window.screenX, screenY: window.screenY
  };
}

function preferencias() {
  return {
    esquema_de_cores: primeira(["dark", "light"], "prefers-color-scheme"),
    movimento_reduzido: consulta("(prefers-reduced-motion: reduce)"),
    contraste: primeira(["more", "less", "custom", "no-preference"], "prefers-contrast"),
    transparencia_reduzida: consulta("(prefers-reduced-transparency: reduce)"),
    cores_forcadas: consulta("(forced-colors: active)"),
    cores_invertidas: consulta("(inverted-colors: inverted)"),
    gama_de_cores: primeira(["rec2020", "p3", "srgb"], "color-gamut"),
    alto_alcance_dinamico: consulta("(dynamic-range: high)"),
    ponteiro: primeira(["fine", "coarse", "none"], "pointer"),
    ponteiro_qualquer: primeira(["fine", "coarse", "none"], "any-pointer"),
    passar_o_mouse: consulta("(hover: hover)"),
    modo_de_exibicao: primeira(["fullscreen", "standalone", "minimal-ui", "browser"], "display-mode")
  };
}

async function parteDoCanvas(desenhar) {
  const c = document.createElement("canvas");
  c.width = 280;
  c.height = 80;
  const x = c.getContext("2d");
  x.textBaseline = "alphabetic";
  desenhar(x);
  return sha256(x.getImageData(0, 0, c.width, c.height).data.join(","));
}

async function canvas() {
  const c = document.createElement("canvas");
  c.width = 280;
  c.height = 80;
  const x = c.getContext("2d");
  x.textBaseline = "alphabetic";
  x.fillStyle = "#f60";
  x.fillRect(110, 5, 80, 40);
  x.fillStyle = "#069";
  x.font = "16px Arial";
  x.fillText("Cwm fjordbank glyphs vext quiz, \u{1F603}", 4, 30);
  x.fillStyle = "rgba(102, 204, 0, 0.7)";
  x.font = "18px Times New Roman";
  x.fillText("Cwm fjordbank glyphs vext quiz", 6, 60);
  x.globalCompositeOperation = "multiply";
  x.fillStyle = "rgb(255,0,255)";
  x.beginPath();
  x.arc(50, 50, 50, 0, Math.PI * 2, true);
  x.fill();
  const dados = x.getImageData(0, 0, c.width, c.height).data;
  const partes = {
    retangulo: await parteDoCanvas((g) => { g.fillStyle = "#f60"; g.fillRect(110, 5, 80, 40); }),
    circulo: await parteDoCanvas((g) => { g.fillStyle = "rgb(255,0,255)"; g.beginPath(); g.arc(50, 50, 50, 0, Math.PI * 2, true); g.fill(); }),
    texto_arial: await parteDoCanvas((g) => { g.fillStyle = "#069"; g.font = "16px Arial"; g.fillText("Cwm fjordbank glyphs vext quiz", 4, 30); }),
    texto_times: await parteDoCanvas((g) => { g.fillStyle = "#069"; g.font = "18px Times New Roman"; g.fillText("Cwm fjordbank glyphs vext quiz", 6, 60); }),
    emoji: await parteDoCanvas((g) => { g.font = "16px Arial"; g.fillText("\u{1F603}", 4, 30); }),
    transparencia: await parteDoCanvas((g) => { g.fillStyle = "rgba(102, 204, 0, 0.7)"; g.fillRect(10, 10, 60, 40); })
  };
  return { valor: { imagem: await sha256(c.toDataURL()), pixels: await sha256(dados.join(",")), partes } };
}

async function webgl() {
  const c = document.createElement("canvas");
  c.width = 64;
  c.height = 64;
  const gl = c.getContext("webgl2") || c.getContext("webgl") || c.getContext("experimental-webgl");
  if (!gl) return { valor: { suportado: false } };
  const info = gl.getExtension("WEBGL_debug_renderer_info");
  const parametros = {};
  ["MAX_TEXTURE_SIZE", "MAX_VERTEX_ATTRIBS", "MAX_VIEWPORT_DIMS", "MAX_RENDERBUFFER_SIZE", "ALIASED_LINE_WIDTH_RANGE",
    "ALIASED_POINT_SIZE_RANGE", "MAX_VERTEX_UNIFORM_VECTORS", "MAX_FRAGMENT_UNIFORM_VECTORS", "MAX_VARYING_VECTORS",
    "MAX_COMBINED_TEXTURE_IMAGE_UNITS", "MAX_CUBE_MAP_TEXTURE_SIZE", "MAX_TEXTURE_IMAGE_UNITS", "RED_BITS", "DEPTH_BITS"
  ].forEach((nome) => {
    const v = gl.getParameter(gl[nome]);
    parametros[nome] = v && v.length !== undefined ? Array.from(v) : v;
  });
  const vs = gl.createShader(gl.VERTEX_SHADER);
  gl.shaderSource(vs, "attribute vec2 p;void main(){gl_Position=vec4(p,0.0,1.0);}");
  gl.compileShader(vs);
  const fs = gl.createShader(gl.FRAGMENT_SHADER);
  gl.shaderSource(fs, "precision mediump float;void main(){gl_FragColor=vec4(0.2,0.6,0.9,1.0);}");
  gl.compileShader(fs);
  const prog = gl.createProgram();
  gl.attachShader(prog, vs);
  gl.attachShader(prog, fs);
  gl.linkProgram(prog);
  gl.useProgram(prog);
  const buf = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, buf);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, 0, 1]), gl.STATIC_DRAW);
  const loc = gl.getAttribLocation(prog, "p");
  gl.enableVertexAttribArray(loc);
  gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
  gl.clearColor(0, 0, 0, 1);
  gl.clear(gl.COLOR_BUFFER_BIT);
  gl.drawArrays(gl.TRIANGLES, 0, 3);
  const pixels = new Uint8Array(64 * 64 * 4);
  gl.readPixels(0, 0, 64, 64, gl.RGBA, gl.UNSIGNED_BYTE, pixels);
  return {
    valor: {
      fabricante: info ? gl.getParameter(info.UNMASKED_VENDOR_WEBGL) : gl.getParameter(gl.VENDOR),
      renderizador: info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER),
      versao: gl.getParameter(gl.VERSION),
      linguagem_de_sombreamento: gl.getParameter(gl.SHADING_LANGUAGE_VERSION),
      parametros,
      extensoes: await sha256((gl.getSupportedExtensions() || []).sort().join(",")),
      pixels: await sha256(pixels.join(","))
    }
  };
}

async function audio() {
  const valor = {};
  let latencia = null;
  const Offline = window.OfflineAudioContext || window.webkitOfflineAudioContext;
  if (Offline) {
    const ctx = new Offline(1, 44100, 44100);
    const osc = ctx.createOscillator();
    osc.type = "triangle";
    osc.frequency.value = 10000;
    const comp = ctx.createDynamicsCompressor();
    ["threshold", "knee", "ratio", "attack", "release"].forEach((k, i) => {
      comp[k].value = [-50, 40, 12, 0, 0.25][i];
    });
    osc.connect(comp);
    comp.connect(ctx.destination);
    osc.start(0);
    const gravado = await ctx.startRendering();
    valor.amostras = await sha256(Array.from(gravado.getChannelData(0)).join(","));
  }
  const Real = window.AudioContext || window.webkitAudioContext;
  if (Real) {
    const ctx = new Real();
    valor.taxa = ctx.sampleRate;
    valor.canais_maximos = ctx.destination.maxChannelCount;
    latencia = ctx.baseLatency === undefined ? null : ctx.baseLatency;
    await ctx.close();
  }
  return { valor, detalhe: { latencia_base: latencia } };
}

function fontes() {
  const bases = ["monospace", "sans-serif", "serif"];
  const texto = "mmmmmmmmmmlli WwQq 0123456789 çãõ";
  const el = document.createElement("span");
  el.style.cssText = "position:absolute;left:-9999px;font-size:72px;visibility:hidden";
  el.textContent = texto;
  document.body.appendChild(el);
  const medida = (familia) => {
    el.style.fontFamily = familia;
    return `${el.offsetWidth}x${el.offsetHeight}`;
  };
  const base = Object.fromEntries(bases.map((b) => [b, medida(b)]));
  const achadas = FONTES.filter((f) => bases.some((b) => medida(`"${f}",${b}`) !== base[b]));
  document.body.removeChild(el);
  return { valor: { instaladas: achadas, quantidade: achadas.length } };
}

function idioma() {
  const fmt = new Intl.DateTimeFormat();
  return {
    valor: {
      language: navigator.language, languages: Array.from(navigator.languages || []),
      intl_locale: fmt.resolvedOptions().locale, calendario: fmt.resolvedOptions().calendar,
      numero: new Intl.NumberFormat().format(1234567.891), data: new Date(Date.UTC(2024, 0, 31, 13, 5)).toLocaleString(),
      moeda: new Intl.NumberFormat(undefined, { style: "currency", currency: "BRL" }).format(1234.5),
      primeiro_dia_da_semana: Intl.Locale && new Intl.Locale(navigator.language).weekInfo
        ? new Intl.Locale(navigator.language).weekInfo.firstDay : null
    }
  };
}

function fuso() {
  const janeiro = new Date(2024, 0, 15, 12);
  const julho = new Date(2024, 6, 15, 12);
  return {
    valor: {
      zona: Intl.DateTimeFormat().resolvedOptions().timeZone, deslocamento_janeiro: janeiro.getTimezoneOffset(),
      deslocamento_julho: julho.getTimezoneOffset(), texto: janeiro.toString(), horario_de_verao: julho.getTimezoneOffset() !== janeiro.getTimezoneOffset()
    }
  };
}

async function hardware() {
  const nav = navigator;
  const valor = {
    userAgent: nav.userAgent, platform: nav.platform, vendor: nav.vendor, hardwareConcurrency: nav.hardwareConcurrency,
    deviceMemory: nav.deviceMemory === undefined ? null : nav.deviceMemory, maxTouchPoints: nav.maxTouchPoints,
    cookieEnabled: nav.cookieEnabled, doNotTrack: nav.doNotTrack, pdfViewerEnabled: nav.pdfViewerEnabled,
    webdriver: nav.webdriver, plugins: Array.from(nav.plugins || []).map((p) => p.name).sort(),
    appVersion: nav.appVersion, oscpu: nav.oscpu === undefined ? null : nav.oscpu
  };
  if (nav.userAgentData) {
    const alto = await nav.userAgentData.getHighEntropyValues([
      "architecture", "bitness", "model", "platformVersion", "uaFullVersion", "fullVersionList", "wow64"
    ]);
    valor.userAgentData = { marcas: nav.userAgentData.brands, movel: nav.userAgentData.mobile, plataforma: nav.userAgentData.platform, ...alto };
  }
  return { valor };
}

async function midia() {
  const valor = { codecs: {} };
  CODECS.forEach((c) => {
    valor.codecs[c] = document.createElement("video").canPlayType(c) || "";
  });
  if (window.MediaSource) {
    valor.mediasource = CODECS.map((c) => window.MediaSource.isTypeSupported(c));
  }
  if (navigator.mediaDevices) {
    const dispositivos = await navigator.mediaDevices.enumerateDevices();
    const contagem = {};
    dispositivos.forEach((d) => {
      contagem[d.kind] = (contagem[d.kind] || 0) + 1;
    });
    valor.dispositivos = contagem;
    valor.restricoes = Object.keys(navigator.mediaDevices.getSupportedConstraints()).sort();
  }
  return { valor };
}

async function permissoes() {
  const valor = {};
  for (const nome of PERMISSOES) {
    try {
      valor[nome] = (await navigator.permissions.query({ name: nome })).state;
    } catch (erro) {
      valor[nome] = "sem suporte";
    }
  }
  return { valor };
}

function classe(endereco) {
  if (/\.local$/.test(endereco)) return "mdns";
  if (/^(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.|169\.254\.)/.test(endereco)) return "ipv4 privado";
  if (/^[0-9a-f:]+$/i.test(endereco) && endereco.includes(":")) return /^(fe80|fc|fd)/i.test(endereco) ? "ipv6 privado" : "ipv6 publico";
  return /^\d+\.\d+\.\d+\.\d+$/.test(endereco) ? "ipv4 publico" : "outro";
}

async function webrtc() {
  if (!window.RTCPeerConnection) return { valor: { suportado: false } };
  const pc = new RTCPeerConnection({ iceServers: [] });
  const candidatos = [];
  pc.onicecandidate = (e) => {
    if (e.candidate && e.candidate.candidate) candidatos.push(e.candidate.candidate.split(" "));
  };
  pc.createDataChannel("x");
  await pc.setLocalDescription(await pc.createOffer());
  await new Promise((resolve) => setTimeout(resolve, ESPERA_WEBRTC_MS));
  pc.close();
  const classes = [...new Set(candidatos.map((c) => `${c[7]} ${c[2].toLowerCase()} ${classe(c[4])}`))].sort();
  return { valor: { suportado: true, candidatos: classes }, detalhe: { enderecos: candidatos.map((c) => c[4]) } };
}

async function rede() {
  const con = navigator.connection;
  const valor = { conexao: con ? { tipo_efetivo: con.effectiveType, economia_de_dados: con.saveData } : null };
  const detalhe = { rtt: con ? con.rtt : null, downlink: con ? con.downlink : null, online: navigator.onLine };
  try {
    const resposta = await fetch(SERVICO_DE_IP, { cache: "no-store", signal: AbortSignal.timeout(ESPERA_IP_MS) });
    const texto = (await resposta.text()).trim();
    let ip = texto;
    try {
      ip = JSON.parse(texto).ip || texto;
    } catch (erro) {
      ip = texto;
    }
    valor.ip_publico = ip;
  } catch (erro) {
    valor.ip_publico = "indisponivel";
    detalhe.erro_do_ip = String(erro);
  }
  return { valor, detalhe };
}

async function bateria() {
  if (!navigator.getBattery) return { valor: { suportado: false } };
  const b = await navigator.getBattery();
  return { valor: { suportado: true }, detalhe: { carregando: b.charging, nivel: b.level } };
}

const COLETAS = { tela, janela, preferencias, canvas, webgl, audio, fontes, idioma, fuso, hardware, midia, permissoes, webrtc, rede, bateria };

async function coletar() {
  const resultado = {};
  for (const [nome, funcao] of Object.entries(COLETAS)) {
    try {
      const bruto = await funcao();
      resultado[nome] = bruto && bruto.valor !== undefined ? bruto : { valor: bruto };
    } catch (erro) {
      resultado[nome] = { valor: { erro: String(erro && erro.message ? erro.message : erro) } };
    }
  }
  return JSON.parse(JSON.stringify(resultado));
}

async function principal() {
  const resultado = await coletar();
  const resposta = await fetch("/resultado", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(resultado)
  });
  const inventario = await resposta.json();
  const linhas = Object.entries(inventario.itens).map(([nome, item]) => `${nome.padEnd(14)} ${item.hash.slice(0, 16)}${item.informativo ? "  (informativo)" : ""}`);
  document.getElementById("saida").textContent = `${linhas.join("\n")}\n\ngeral          ${inventario.hash_geral}`;
  document.title = "pronto";
  document.body.dataset.pronto = "1";
}

principal().catch((erro) => {
  document.getElementById("saida").textContent = `falhou: ${erro}`;
  document.body.dataset.pronto = "erro";
});
