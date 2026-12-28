/* Escenas ilustradas del encabezado: una por región (y una para «Todo el país»).
   Se dibujan con SVG animado (SMIL), sin imágenes externas. Usa REG.slug de region.js.
   Si la persona tiene activado «reducir movimiento» en su equipo, las animaciones se detienen. */
(function () {
  'use strict';
  var W = 760, H = 260;
  var K = {
    nar: '#E74100', luz: 'rgba(235,244,253,.92)', nieve: '#BCD2E6',
    lejos: '#2F6A9E', medio: '#1B5688', cerca: '#002C4F', cerca2: '#00223D',
    calL: '#3A5A86', calM: '#6B5668', mar: 'rgba(110,170,230,.30)', mar2: 'rgba(0,110,220,.45)'
  };

  /* ---------- utilidades ---------- */
  function rng(s) { return function () { s |= 0; s = s + 0x6D2B79F5 | 0; var t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
  function noise(seed) { var r = rng(seed), v = []; for (var i = 0; i < 64; i++) v.push(r()); return function (x, f, sm) { var p = x * f, i = Math.floor(p), t = p - i, a = v[i & 63], b = v[(i + 1) & 63]; if (sm) t = (1 - Math.cos(t * Math.PI)) / 2; return a + (b - a) * t; }; }
  function n1(v) { return Math.round(v * 10) / 10; }
  function ease(vals) { var n = vals.split(';').length, kt = [], ks = []; for (var i = 0; i < n; i++) kt.push(n1(i / (n - 1))); for (var j = 0; j < n - 1; j++) ks.push('.45 0 .55 1'); return ' calcMode="spline" keyTimes="' + kt.join(';') + '" keySplines="' + ks.join(';') + '"'; }
  function an(attr, vals, dur, beg, suave) { return '<animate attributeName="' + attr + '" values="' + vals + '" dur="' + dur + 's" begin="' + (beg || 0) + 's" repeatCount="indefinite"' + (suave ? ease(vals) : '') + '/>'; }
  function at(type, vals, dur, beg, suave) { return '<animateTransform attributeName="transform" type="' + type + '" values="' + vals + '" dur="' + dur + 's" begin="' + (beg || 0) + 's" repeatCount="indefinite"' + (suave ? ease(vals) : '') + '/>'; }
  function g(tr, inner) { return '<g transform="' + tr + '">' + inner + '</g>'; }
  function poly(pts, fill, extra) { return '<path d="M' + pts.map(function (p) { return p[0] + ' ' + p[1]; }).join('L') + 'Z" fill="' + fill + '"' + (extra || '') + '/>'; }

  /* cordillera / cerros: crestas con nieve opcional */
  function cresta(seed, y, amp, fill, o) {
    o = o || {};
    var n = noise(seed), pts = [], rough = o.rough == null ? 1 : o.rough, x, h;
    for (x = -10; x <= W + 10; x += 8) {
      h = n(x, o.f || .012, o.suave) * .55 + n(x + 300, .03, o.suave) * .3 + n(x + 700, .08, o.suave) * .15 * rough;
      pts.push([x, y - amp * h, h]);
    }
    function trazo(dy) { return 'M-10 ' + (H + 6) + pts.map(function (p) { var t = o.nieve ? o.nieve * Math.max(0, Math.min(1, (p[2] - .32) / .4)) : 0; return 'L' + p[0] + ' ' + n1(p[1] + (dy ? t : 0)); }).join('') + 'L' + (W + 10) + ' ' + (H + 6) + 'Z'; }
    var s = '';
    if (o.nieve) s += '<path d="' + trazo(0) + '" fill="' + K.nieve + '"/>';
    s += '<path d="' + trazo(1) + '" fill="' + fill + '"/>';
    return s;
  }
  function cono(x, base, alto, ancho, fill, nieve, crater) {
    var l = x - ancho / 2, r = x + ancho / 2, t = base - alto, c = crater || ancho * .07;
    var s = poly([[l, base], [x - c, t], [x + c, t], [r, base]], fill);
    if (nieve) s += poly([[x - c - (ancho * .12) * nieve, t + alto * .3 * nieve], [x - c, t], [x + c, t], [x + c + (ancho * .12) * nieve, t + alto * .3 * nieve], [x + c * .4, t + alto * .22 * nieve], [x - c * .6, t + alto * .27 * nieve]], K.nieve);
    return s;
  }

  /* ---------- cielo ---------- */
  function sol(x, y, r) { return '<circle cx="' + x + '" cy="' + y + '" r="' + r * 1.7 + '" fill="' + K.nar + '" opacity=".16">' + an('r', n1(r * 1.55) + ';' + n1(r * 1.95) + ';' + n1(r * 1.55), 7, 0, 1) + '</circle><circle cx="' + x + '" cy="' + y + '" r="' + r + '" fill="' + K.nar + '" opacity=".95"/>'; }
  function luna(x, y, r) { return '<path d="M' + x + ' ' + (y - r) + 'A' + r + ' ' + r + ' 0 1 0 ' + x + ' ' + (y + r) + 'A' + n1(r * .72) + ' ' + n1(r * .72) + ' 0 1 1 ' + x + ' ' + (y - r) + 'Z" fill="#E3EEFA" opacity=".95"/>'; }
  function estrellas(seed, n, x0, x1, y0, y1) {
    var r = rng(seed), s = '', i;
    for (i = 0; i < n; i++) s += '<circle cx="' + n1(x0 + r() * (x1 - x0)) + '" cy="' + n1(y0 + r() * (y1 - y0)) + '" r="' + n1(.7 + r() * 1.1) + '" fill="#fff" opacity=".3">' + an('opacity', '.15;.95;.15', n1(2 + r() * 3), -n1(r() * 5)) + '</circle>';
    return s;
  }
  function nube(x, y, s, dur, beg, a) {
    return g('translate(' + x + ' ' + y + ') scale(' + s + ')', '<g fill="#fff" opacity="' + (a || .2) + '">' + at('translate', '-26 0;30 0;-26 0', dur, beg, 1) +
      '<ellipse cx="0" cy="0" rx="26" ry="8"/><ellipse cx="-12" cy="-6" rx="14" ry="9"/><ellipse cx="8" cy="-9" rx="15" ry="11"/><ellipse cx="22" cy="-2" rx="12" ry="7"/></g>');
  }
  function ave(y, s, dur, beg, y2) {
    return g('translate(0 ' + y + ') scale(' + s + ')', '<g>' + at('translate', '140 0;-900 ' + (y2 || -26), dur, beg) +
      '<g fill="none" stroke="' + K.luz + '" stroke-width="1.5" stroke-linecap="round"><path d="M-7 -1Q-3 -6 0 0Q3 -6 7 -1">' + at('scale', '1 1;1 .3;1 1', .7, beg * .37) + '</path></g></g>');
  }
  function condor(y, s, dur, beg) {
    return g('translate(0 ' + y + ') scale(' + s + ')', '<g>' + at('translate', '120 0;-860 -24', dur, beg) +
      '<g fill="' + K.luz + '"><path d="M-22 0Q-11 -9 0 -2Q11 -9 22 0Q11 -3 3 3L0 6L-3 3Q-11 -3 -22 0Z">' + at('scale', '1 1;1 .82;1 1', 3.4, beg * .3, 1) + '</path></g></g>');
  }
  function lluvia(seed, n, x0, x1) {
    var r = rng(seed), s = '', i, x, d;
    for (i = 0; i < n; i++) { x = n1(x0 + r() * (x1 - x0)); d = n1(.8 + r() * .7); s += '<line x1="' + x + '" y1="-10" x2="' + (x - 4) + '" y2="2" stroke="#BFD9F3" stroke-width="1" opacity=".45">' + at('translate', '0 0;-22 270', d, -n1(r() * 2)) + '</line>'; }
    return s;
  }
  function nieveCae(seed, n, x0, x1) {
    var r = rng(seed), s = '', i, x, d;
    for (i = 0; i < n; i++) { x = n1(x0 + r() * (x1 - x0)); d = n1(6 + r() * 6); s += '<circle cx="' + x + '" cy="-4" r="' + n1(.9 + r() * 1.3) + '" fill="#fff" opacity=".75">' + at('translate', '0 0;' + n1(-14 + r() * 28) + ' 150;' + n1(-30 + r() * 60) + ' 285', d, -n1(r() * d)) + '</circle>'; }
    return s;
  }

  /* ---------- construcción e infraestructura ---------- */
  function grua(x, y, s) {
    x = Math.min(x, 748 - 104 * (s || 1));
    var z = '', i, t = 150;
    for (i = 0; i < 10; i++) z += (i ? 'L' : 'M') + (i % 2 ? 5 : -5) + ' ' + (-15 * i);
    return g('translate(' + x + ' ' + y + ') scale(' + (s || 1) + ')',
      '<rect x="-14" y="-4" width="28" height="6" fill="' + K.nar + '" opacity=".9"/>' +
      '<g stroke="' + K.nar + '" stroke-width="2" fill="none" stroke-linejoin="round"><line x1="-5" y1="0" x2="-5" y2="-' + t + '"/><line x1="5" y1="0" x2="5" y2="-' + t + '"/><path d="' + z + '" stroke-width="1.2"/>' +
      '<line x1="-44" y1="-' + t + '" x2="104" y2="-' + t + '" stroke-width="3"/><path d="M-5 -' + t + 'L0 -' + (t + 22) + 'L5 -' + t + 'M0 -' + (t + 22) + 'L104 -' + t + 'M0 -' + (t + 22) + 'L-44 -' + t + '" stroke-width="1.2"/></g>' +
      '<rect x="-46" y="-' + t + '" width="14" height="14" fill="' + K.nar + '"/><rect x="7" y="-' + (t - 2) + '" width="11" height="8" fill="' + K.nar + '"/>' +
      '<circle cx="0" cy="-' + (t + 22) + '" r="2" fill="#fff">' + an('opacity', '1;.1;1', 1.6) + '</circle>' +
      '<g>' + at('translate', '0 0;-62 0;0 0', 15, 0, 1) + '<rect x="84" y="-' + (t + 3) + '" width="9" height="6" fill="' + K.nar + '"/>' +
      '<line x1="88.5" y1="-' + (t - 3) + '" x2="88.5" y2="-100" stroke="' + K.luz + '" stroke-width="1">' + an('y2', '-108;-72;-108', 8, 0, 1) + '</line>' +
      '<rect x="82" y="-108" width="13" height="9" fill="' + K.nar + '" stroke="#fff" stroke-width=".8">' + an('y', '-108;-72;-108', 8, 0, 1) + '</rect></g>');
  }
  function gruaPortico(x, y, s) {
    return g('translate(' + x + ' ' + y + ') scale(' + (s || 1) + ')',
      '<g stroke="' + K.nar + '" stroke-width="2.4" fill="none"><line x1="-26" y1="0" x2="-26" y2="-60"/><line x1="26" y1="0" x2="26" y2="-60"/><line x1="-30" y1="-60" x2="64" y2="-60" stroke-width="3.2"/><line x1="-26" y1="-30" x2="26" y2="-30" stroke-width="1.4"/><line x1="-26" y1="-60" x2="26" y2="0" stroke-width="1"/><line x1="26" y1="-60" x2="-26" y2="0" stroke-width="1"/></g>' +
      '<g>' + at('translate', '0 0;-70 0;0 0', 12, 0, 1) + '<line x1="62" y1="-58" x2="62" y2="-30" stroke="' + K.luz + '" stroke-width="1">' + an('y2', '-40;-20;-40', 5, 0, 1) + '</line><rect x="55" y="-30" width="14" height="7" fill="' + K.nar + '">' + an('y', '-40;-20;-40', 5, 0, 1) + '</rect></g>');
  }
  function turbina(x, y, h, s, dur, beg) {
    var L = 26 * s, hx = x, hy = y - h * s, bl = '';
    for (var i = 0; i < 3; i++) bl += '<line x1="' + hx + '" y1="' + hy + '" x2="' + n1(hx + L * Math.sin(i * 2.0944)) + '" y2="' + n1(hy - L * Math.cos(i * 2.0944)) + '"/>';
    return '<path d="M' + (x - 1.6 * s) + ' ' + y + 'L' + (hx - .8 * s) + ' ' + hy + 'L' + (hx + .8 * s) + ' ' + hy + 'L' + (x + 1.6 * s) + ' ' + y + 'Z" fill="' + K.luz + '" opacity=".85"/>' +
      '<g stroke="' + K.luz + '" stroke-width="' + n1(1.6 * s) + '" stroke-linecap="round" opacity=".95">' + bl + at('rotate', '0 ' + hx + ' ' + hy + ';360 ' + hx + ' ' + hy, dur || 7, beg || 0) + '</g><circle cx="' + hx + '" cy="' + hy + '" r="' + n1(2 * s) + '" fill="' + K.luz + '"/>';
  }
  function edificios(x0, x1, seed, base, alto, fill, ventanas) {
    var r = rng(seed), x = x0, s = '', w, h, i, j, wx;
    while (x < x1) {
      w = 14 + r() * 22; h = alto * (.3 + r() * .7);
      s += '<rect x="' + n1(x) + '" y="' + n1(base - h) + '" width="' + n1(w) + '" height="' + n1(h + 2) + '" fill="' + fill + '"/>';
      if (ventanas) for (i = 0; i < 6; i++) { if (r() > .45) { wx = x + 3 + r() * (w - 8); j = base - 6 - r() * (h - 10); s += '<rect x="' + n1(wx) + '" y="' + n1(j) + '" width="2" height="2.4" fill="#FFD9A8" opacity=".15">' + an('opacity', '.15;.85;.15', n1(3 + r() * 5), -n1(r() * 6)) + '</rect>'; } }
      x += w + 1 + r() * 3;
    }
    return s;
  }
  function torre(x, base, alto, ancho, fill) {
    return poly([[x - ancho / 2, base], [x - ancho / 2, base - alto + 14], [x - ancho / 2 + 3, base - alto], [x + ancho / 2, base - alto + 6], [x + ancho / 2, base]], fill) +
      '<line x1="' + x + '" y1="' + (base - alto) + '" x2="' + x + '" y2="' + (base - alto - 18) + '" stroke="' + K.luz + '" stroke-width="1.2"/><circle cx="' + x + '" cy="' + (base - alto - 19) + '" r="2" fill="' + K.nar + '">' + an('opacity', '1;.15;1', 1.4) + '</circle>';
  }
  function puente(x0, x1, y, alto) {
    var m = (x0 + x1) / 2, a = x0 + (x1 - x0) * .22, b = x0 + (x1 - x0) * .78, ty = y - alto, s = '', i, cx;
    s += '<rect x="' + (x0 - 14) + '" y="' + y + '" width="' + (x1 - x0 + 28) + '" height="4" fill="' + K.cerca2 + '"/>';
    s += '<rect x="' + (a - 2.5) + '" y="' + ty + '" width="5" height="' + (alto + 6) + '" fill="' + K.cerca2 + '"/><rect x="' + (b - 2.5) + '" y="' + ty + '" width="5" height="' + (alto + 6) + '" fill="' + K.cerca2 + '"/>';
    s += '<path d="M' + (x0 - 14) + ' ' + y + 'Q' + n1((x0 + a) / 2) + ' ' + (y - alto * .2) + ' ' + a + ' ' + ty + 'Q' + m + ' ' + (y - alto * .2) + ' ' + b + ' ' + ty + 'Q' + n1((b + x1) / 2) + ' ' + (y - alto * .2) + ' ' + (x1 + 14) + ' ' + y + '" fill="none" stroke="' + K.luz + '" stroke-width="1.4" opacity=".8"/>';
    for (i = 1; i < 14; i++) { cx = a + (b - a) * i / 14; s += '<line x1="' + n1(cx) + '" y1="' + n1(y - (alto * .88) * (1 - Math.pow((cx - m) / ((b - a) / 2), 2)) - alto * .12 + 1) + '" x2="' + n1(cx) + '" y2="' + y + '" stroke="' + K.luz + '" stroke-width=".6" opacity=".5"/>'; }
    s += '<rect x="0" y="' + (y - 4) + '" width="9" height="4" fill="' + K.nar + '">' + at('translate', (x0 - 10) + ' 0;' + (x1 + 10) + ' 0', 9, 0) + '</rect><rect x="0" y="' + (y - 4) + '" width="9" height="4" fill="#fff" opacity=".85">' + at('translate', (x1 + 10) + ' 0;' + (x0 - 10) + ' 0', 11, -3) + '</rect>';
    return s;
  }
  function chimenea(x, y, h, w) {
    var s = '<rect x="' + (x - w / 2) + '" y="' + (y - h) + '" width="' + w + '" height="' + h + '" fill="' + K.cerca2 + '"/><rect x="' + (x - w / 2) + '" y="' + (y - h) + '" width="' + w + '" height="3" fill="' + K.nar + '"/>', i;
    for (i = 0; i < 4; i++) s += '<circle cx="' + x + '" cy="' + (y - h - 4) + '" r="3" fill="#fff" opacity=".4">' + an('cy', (y - h - 4) + ';' + (y - h - 48), 5, -i * 1.25) + an('r', '3;11', 5, -i * 1.25) + an('opacity', '.45;0', 5, -i * 1.25) + '</circle>';
    return s;
  }
  function humo(x, y, n, dur, color) {
    var s = '', i;
    for (i = 0; i < n; i++) s += '<circle cx="' + x + '" cy="' + y + '" r="3" fill="' + (color || '#fff') + '" opacity=".4">' + an('cy', y + ';' + (y - 60), dur, -i * dur / n) + an('cx', x + ';' + (x + 18), dur, -i * dur / n) + an('r', '3;13', dur, -i * dur / n) + an('opacity', '.45;0', dur, -i * dur / n) + '</circle>';
    return s;
  }

  /* ---------- naturaleza ---------- */
  function olas(y, fill, dur, dir, amp, largo) {
    var L = largo || 64, d = 'M-' + L + ' ' + y, x;
    for (x = -L; x < W + L; x += L) d += 'q' + L / 4 + ' -' + amp + ' ' + L / 2 + ' 0t' + L / 2 + ' 0';
    d += 'V' + (H + 6) + 'H-' + L + 'Z';
    return '<path d="' + d + '" fill="' + fill + '">' + at('translate', dir > 0 ? '0 0;' + L + ' 0' : '0 0;-' + L + ' 0', dur, 0) + '</path>';
  }
  function barco(x, y, s, dur) {
    return g('translate(' + x + ' ' + y + ') scale(' + s + ')', '<g>' + at('translate', '0 0;-46 0;0 0', dur || 30, 0, 1) + '<g>' + at('translate', '0 0;0 1.6;0 0', 3.2, 0, 1) +
      '<path d="M-26 0L26 0L20 8L-20 8Z" fill="' + K.cerca2 + '"/><rect x="-10" y="-9" width="16" height="9" fill="' + K.luz + '" opacity=".85"/><rect x="-4" y="-16" width="6" height="7" fill="' + K.nar + '"/><rect x="12" y="-5" width="9" height="5" fill="' + K.nar + '"/></g></g>');
  }
  function brillos(seed, n, x0, x1, y0, y1) {
    var r = rng(seed), s = '', i, x, y;
    for (i = 0; i < n; i++) { x = n1(x0 + r() * (x1 - x0)); y = n1(y0 + r() * (y1 - y0)); s += '<line x1="' + x + '" y1="' + y + '" x2="' + n1(x + 5 + r() * 7) + '" y2="' + y + '" stroke="#fff" stroke-width="1" opacity=".1">' + an('opacity', '.05;.7;.05', n1(2 + r() * 3), -n1(r() * 4)) + '</line>'; }
    return s;
  }
  function pino(x, y, h, color, beg) {
    var w = h * .42;
    return '<g>' + at('rotate', '-2 ' + x + ' ' + y + ';2.4 ' + x + ' ' + y + ';-2 ' + x + ' ' + y, n1(4 + (beg || 0) % 3), -(beg || 0), 1) + poly([[x - w / 2, y - h * .28], [x, y - h * .62], [x + w / 2, y - h * .28]], color) + poly([[x - w * .6, y - h * .05], [x, y - h * .48], [x + w * .6, y - h * .05]], color) + poly([[x - w * .7, y], [x, y - h * .3], [x + w * .7, y]], color) + poly([[x - w * .38, y - h * .5], [x, y - h], [x + w * .38, y - h * .5]], color) + '</g>';
  }
  function bosque(x0, x1, y, hmin, hmax, color, seed) {
    var r = rng(seed), s = '', x = x0, i = 0;
    while (x < x1) { s += pino(n1(x), y + r() * 6, n1(hmin + r() * (hmax - hmin)), color, i++); x += 7 + r() * 9; }
    return s;
  }
  function araucaria(x, y, h, color, beg) {
    return '<g>' + at('rotate', '-1.5 ' + x + ' ' + y + ';1.8 ' + x + ' ' + y + ';-1.5 ' + x + ' ' + y, 6, -beg, 1) + '<path d="M' + x + ' ' + y + 'L' + x + ' ' + (y - h * .7) + '" stroke="' + color + '" stroke-width="2"/><path d="M' + (x - h * .5) + ' ' + (y - h * .68) + 'Q' + x + ' ' + (y - h * 1.12) + ' ' + (x + h * .5) + ' ' + (y - h * .68) + 'Q' + x + ' ' + (y - h * .82) + ' ' + (x - h * .5) + ' ' + (y - h * .68) + 'Z" fill="' + color + '"/></g>';
  }
  function palmera(x, y, h, color, beg) {
    var s = '<path d="M' + x + ' ' + y + 'Q' + (x + 4) + ' ' + (y - h * .5) + ' ' + (x + 1) + ' ' + (y - h) + '" stroke="' + color + '" stroke-width="2.4" fill="none"/>', i, a;
    s += '<g>' + at('rotate', '-3 ' + (x + 1) + ' ' + (y - h) + ';3 ' + (x + 1) + ' ' + (y - h) + ';-3 ' + (x + 1) + ' ' + (y - h), 5, -beg, 1);
    for (i = 0; i < 7; i++) { a = -160 + i * 50; s += '<path d="M' + (x + 1) + ' ' + (y - h) + 'q' + n1(Math.cos(a * .01745) * 12) + ' ' + n1(Math.sin(a * .01745) * 9 - 6) + ' ' + n1(Math.cos(a * .01745) * 18) + ' ' + n1(Math.sin(a * .01745) * 8 + 5) + '" stroke="' + color + '" stroke-width="2.2" fill="none" stroke-linecap="round"/>'; }
    return s + '</g>';
  }
  function cactus(x, y, h, color) {
    return '<g fill="none" stroke="' + color + '" stroke-width="3" stroke-linecap="round"><path d="M' + x + ' ' + y + 'V' + (y - h) + '"/><path d="M' + x + ' ' + (y - h * .45) + 'H' + (x + 6) + 'V' + (y - h * .75) + '"/><path d="M' + x + ' ' + (y - h * .6) + 'H' + (x - 6) + 'V' + (y - h * .85) + '"/></g>';
  }
  function flores(seed, n, x0, x1, y, hmax) {
    var r = rng(seed), s = '', i, x, h, c = ['#FF8FB5', '#FFB27A', '#fff', '#FFD166', '#E74100'];
    for (i = 0; i < n; i++) { x = n1(x0 + r() * (x1 - x0)); h = n1(7 + r() * hmax); s += '<g>' + at('rotate', '-7 ' + x + ' ' + y + ';7 ' + x + ' ' + y + ';-7 ' + x + ' ' + y, n1(2 + r() * 2.5), -n1(r() * 3), 1) + '<line x1="' + x + '" y1="' + y + '" x2="' + x + '" y2="' + (y - h) + '" stroke="#5E8FBF" stroke-width="1"/><circle cx="' + x + '" cy="' + (y - h) + '" r="' + n1(2 + r() * 1.5) + '" fill="' + c[i % 5] + '" opacity=".95"/></g>'; }
    return s;
  }
  function paneles(x0, y, n) {
    var s = '', i;
    for (i = 0; i < n; i++) s += '<path d="M' + (x0 + i * 22) + ' ' + y + 'l17 -3 l5 -10 l-17 3Z" fill="#1E5A93" stroke="' + K.luz + '" stroke-width=".6"/><line x1="' + (x0 + i * 22 + 8) + '" y1="' + (y - 2) + '" x2="' + (x0 + i * 22 + 8) + '" y2="' + (y + 5) + '" stroke="' + K.luz + '" stroke-width=".8"/><path d="M' + (x0 + i * 22 + 4) + ' ' + (y - 4) + 'l5 -2" stroke="#fff" stroke-width="1.4" opacity=".1">' + an('opacity', '.05;.95;.05', 3.4, -i * .55) + '</path>';
    return s;
  }
  function antena(x, y, s, beg) {
    return g('translate(' + x + ' ' + y + ') scale(' + s + ')', '<line x1="0" y1="0" x2="0" y2="-9" stroke="' + K.luz + '" stroke-width="1.6"/><g>' + at('rotate', '-28 0 -9;22 0 -9;-28 0 -9', 16, -beg, 1) + '<path d="M-12 -18Q0 -2 12 -18Z" fill="' + K.luz + '"/><line x1="0" y1="-9" x2="0" y2="-20" stroke="' + K.luz + '" stroke-width="1"/></g>');
  }
  function domo(x, y, r) {
    return '<path d="M' + (x - r) + ' ' + y + 'A' + r + ' ' + r + ' 0 0 1 ' + (x + r) + ' ' + y + 'Z" fill="' + K.luz + '" opacity=".92"/><rect x="' + (x - r - 3) + '" y="' + y + '" width="' + (r * 2 + 6) + '" height="7" fill="' + K.cerca2 + '"/><path d="M' + (x - 1.5) + ' ' + (y - r) + 'L' + (x - 7) + ' ' + (y - r - 62) + 'L' + (x + 9) + ' ' + (y - r - 62) + 'L' + (x + 2) + ' ' + (y - r) + 'Z" fill="#fff" opacity=".12">' + an('opacity', '.04;.22;.04', 4, 0, 1) + '</path><rect x="' + (x - 1.5) + '" y="' + (y - r) + '" width="3.4" height="' + r + '" fill="' + K.cerca2 + '"/>';
  }
  function faro(x, y, h) {
    return '<path d="M' + (x - 5) + ' ' + y + 'L' + (x - 3) + ' ' + (y - h) + 'L' + (x + 3) + ' ' + (y - h) + 'L' + (x + 5) + ' ' + y + 'Z" fill="' + K.luz + '"/><rect x="' + (x - 4) + '" y="' + (y - h - 6) + '" width="8" height="6" fill="' + K.nar + '"/><path d="M' + x + ' ' + (y - h - 3) + 'L' + (x - 70) + ' ' + (y - h - 14) + 'L' + (x - 70) + ' ' + (y - h + 8) + 'Z" fill="#FFE3A0" opacity=".0">' + an('opacity', '0;.32;0;0', 5, 0) + '</path>';
  }
  function casas(x0, x1, yfun, seed, tam) {
    var r = rng(seed), s = '', x = x0, w, h, c = ['#E74100', '#006EDC', '#D9D9D9', '#FF9B5E', '#7FB8F0', '#FFD166'], y, i = 0;
    while (x < x1) { w = tam * (.8 + r() * .7); h = tam * (.7 + r() * .7); y = yfun(x + w / 2); s += '<rect x="' + n1(x) + '" y="' + n1(y - h) + '" width="' + n1(w) + '" height="' + n1(h + 3) + '" fill="' + c[Math.floor(r() * 6)] + '" opacity=".9"/><path d="M' + n1(x - 1) + ' ' + n1(y - h) + 'L' + n1(x + w / 2) + ' ' + n1(y - h - tam * .45) + 'L' + n1(x + w + 1) + ' ' + n1(y - h) + 'Z" fill="' + K.cerca2 + '" opacity=".75"/>'; if (i++ % 3 === 0) s += '<rect x="' + n1(x + w / 2 - 1) + '" y="' + n1(y - h * .6) + '" width="2.2" height="2.6" fill="#FFE3A0" opacity=".2">' + an('opacity', '.2;1;.2', n1(3 + r() * 3), -n1(r() * 5)) + '</rect>'; x += w + 1.5 + r() * 2; }
    return s;
  }
  function palafitos(x0, y, n) {
    var s = '', i, c = ['#E74100', '#006EDC', '#FFD166', '#7FB8F0'], x;
    for (i = 0; i < n; i++) { x = x0 + i * 30; s += '<rect x="' + x + '" y="' + (y - 15) + '" width="22" height="12" fill="' + c[i % 4] + '" opacity=".92"/><path d="M' + (x - 2) + ' ' + (y - 15) + 'L' + (x + 11) + ' ' + (y - 24) + 'L' + (x + 24) + ' ' + (y - 15) + 'Z" fill="' + K.cerca2 + '"/><g stroke="' + K.cerca2 + '" stroke-width="1.6"><line x1="' + (x + 3) + '" y1="' + (y - 3) + '" x2="' + (x + 3) + '" y2="' + (y + 9) + '"/><line x1="' + (x + 19) + '" y1="' + (y - 3) + '" x2="' + (x + 19) + '" y2="' + (y + 9) + '"/></g>'; }
    return s;
  }
  function vinas(vx, hor, x0, x1, y1, n, seed) {
    var s = '', i, xb;
    for (i = 0; i <= n; i++) { xb = x0 + (x1 - x0) * i / n; s += '<line x1="' + vx + '" y1="' + hor + '" x2="' + n1(xb) + '" y2="' + y1 + '" stroke="#7FB8F0" stroke-width="' + (i % 2 ? 1 : 2) + '" opacity=".45" stroke-dasharray="3 3"/>'; }
    return s;
  }
  function tractor(y, x0, x1, dur) {
    return '<g>' + at('translate', x0 + ' 0;' + x1 + ' 0;' + x0 + ' 0', dur, 0, 1) + '<rect x="0" y="' + (y - 7) + '" width="11" height="5" fill="' + K.nar + '"/><rect x="2" y="' + (y - 12) + '" width="5" height="5" fill="' + K.nar + '"/><circle cx="3" cy="' + (y - 2) + '" r="3.2" fill="' + K.cerca2 + '"/><circle cx="10" cy="' + (y - 1.5) + '" r="2.2" fill="' + K.cerca2 + '"/></g>';
  }
  function camion(y, x0, x1, dur) {
    return '<g>' + at('translate', x0 + ' 0;' + x1 + ' 0;' + x0 + ' 0', dur, 0, 1) + '<path d="M0 ' + y + 'L0 ' + (y - 8) + 'L10 ' + (y - 8) + 'L12 ' + (y - 14) + 'L22 ' + (y - 14) + 'L22 ' + y + 'Z" fill="' + K.nar + '"/><path d="M22 ' + (y - 5) + 'L26 ' + (y - 16) + 'L48 ' + (y - 16) + 'L48 ' + (y - 5) + 'Z" fill="' + K.luz + '" opacity=".8"/><circle cx="8" cy="' + (y + 1) + '" r="4" fill="' + K.cerca2 + '" stroke="' + K.luz + '" stroke-width=".6"/><circle cx="38" cy="' + (y + 1) + '" r="4" fill="' + K.cerca2 + '" stroke="' + K.luz + '" stroke-width=".6"/></g>';
  }
  function pinguino(x, y, s, beg) {
    return g('translate(' + x + ' ' + y + ') scale(' + s + ')', '<g>' + at('rotate', '-7 0 0;7 0 0;-7 0 0', .9, -beg, 1) + '<ellipse cx="0" cy="-9" rx="5" ry="9" fill="#0B1E33" stroke="' + K.luz + '" stroke-width=".5"/><ellipse cx="0.6" cy="-7.5" rx="3" ry="6.4" fill="#F4F8FC"/><circle cx="-1.5" cy="-15" r=".8" fill="#fff"/><path d="M-5 -10Q-8 -5 -5 -2" stroke="#0B1E33" stroke-width="1.6" fill="none"/><path d="M-3 0h-3M3 0h3" stroke="' + K.nar + '" stroke-width="1.6"/></g>');
  }
  function torresPaine(x, base) {
    return poly([[x - 52, base], [x - 48, base - 66], [x - 41, base - 120], [x - 36, base - 126], [x - 31, base - 96], [x - 28, base]], '#0A3A63') +
      poly([[x - 28, base], [x - 24, base - 84], [x - 19, base - 150], [x - 13, base - 156], [x - 8, base - 100], [x - 4, base]], '#0C4472') +
      poly([[x - 4, base], [x, base - 90], [x + 6, base - 138], [x + 12, base - 142], [x + 17, base - 90], [x + 22, base]], '#0A3A63') +
      poly([[x + 14, base], [x + 40, base - 52], [x + 70, base - 24], [x + 96, base]], '#0C4472') +
      poly([[x - 19, base - 150], [x - 13, base - 156], [x - 11, base - 140], [x - 15, base - 126]], K.nieve) + poly([[x + 6, base - 138], [x + 12, base - 142], [x + 15, base - 118], [x + 10, base - 110]], K.nieve) + poly([[x - 41, base - 120], [x - 36, base - 126], [x - 33, base - 106], [x - 38, base - 98]], K.nieve);
  }
  function glaciar(x, y, w, h) {
    return poly([[x, y - h], [x + w * .3, y - h * .8], [x + w * .6, y - h * .35], [x + w, y], [x + w * .2, y]], 'rgba(190,225,255,.5)') +
      '<g stroke="rgba(255,255,255,.55)" stroke-width="1" fill="none"><path d="M' + (x + w * .3) + ' ' + (y - h * .7) + 'L' + (x + w * .36) + ' ' + (y - 4) + '"/><path d="M' + (x + w * .5) + ' ' + (y - h * .45) + 'L' + (x + w * .62) + ' ' + (y - 3) + '"/><path d="M' + (x + w * .15) + ' ' + (y - h * .55) + 'L' + (x + w * .2) + ' ' + (y - 4) + '"/></g>';
  }
  function colina(seed, y, amp, fill) { return cresta(seed, y, amp, fill, { suave: 1, f: .008, rough: .3 }); }

  /* ---------- composición por región ---------- */
  var ESC = {
    arica: function () {
      return sol(560, 62, 17) + nube(430, 52, 1, 46, 3) + cresta(11, 170, 70, K.calL, { nieve: 0 }) + cono(470, 200, 100, 120, K.calM, 1, 7) + cono(525, 200, 84, 100, K.calM, 1, 6) + humo(470, 100, 3, 9) +
        poly([[330, 238], [346, 196], [372, 170], [418, 160], [452, 164], [470, 190], [492, 238]], K.cerca) + '<rect x="395" y="150" width="40" height="3" fill="' + K.luz + '" opacity=".0"/>' +
        olas(226, K.mar, 5, 1, 3) + olas(236, K.mar2, 7, -1, 3.5) + palmera(590, 242, 46, K.cerca2, 0) + palmera(618, 244, 38, K.cerca2, 2) + grua(688, 246, .92) + ave(40, 1, 30, -4) + ave(58, .8, 36, -14);
    },
    tarapaca: function () {
      return sol(520, 66, 20) + nube(640, 46, .9, 50, 9, .14) + cresta(21, 175, 60, K.calL, { rough: 1.2 }) + cono(440, 205, 92, 130, K.calM, 1, 7) + '<path d="M200 238Q330 150 520 190T760 215V262H200Z" fill="' + K.calM + '"/>' +
        '<path d="M-10 250Q180 172 470 214T640 206T760 232V262H-10Z" fill="' + K.cerca + '"/>' + cactus(560, 232, 26, K.cerca2) + cactus(600, 236, 20, K.cerca2) + grua(690, 246, .92) + ave(36, 1, 33, -9) + condor(70, .9, 60, -22);
    },
    antofagasta: function () {
      return estrellas(7, 46, 330, 760, 6, 150) + luna(560, 52, 15) + cresta(31, 178, 90, K.calL, { rough: 1.5 }) + '<path d="M-10 214Q130 196 400 204T760 200V262H-10Z" fill="' + K.cerca + '"/>' +
        antena(440, 208, 1.5, 0) + antena(490, 204, 1.25, 4) + antena(536, 207, 1.4, 9) + antena(580, 202, 1, 12) + camion(238, 360, 560, 30) + grua(690, 246, .92) + ave(40, .9, 38, -12);
    },
    atacama: function () {
      return sol(600, 60, 17) + nube(430, 50, 1, 42, 1, .16) + cresta(41, 170, 80, K.calL, { rough: 1.3 }) + cresta(42, 195, 46, K.calM, { suave: 1 }) +
        '<path d="M-10 222Q300 206 540 214T760 210V262H-10Z" fill="' + K.cerca + '"/>' + paneles(430, 214, 6) + flores(5, 34, 360, 700, 244, 12) + grua(700, 246, .92) + ave(34, 1, 32, -6) + condor(78, .8, 64, -30);
    },
    coquimbo: function () {
      return estrellas(9, 34, 330, 760, 6, 120) + luna(610, 48, 14) + cresta(51, 190, 60, K.lejos, { suave: 1, f: .01 }) + turbina(470, 200, 56, 1.1, 7, 0) + turbina(530, 196, 50, 1, 8.5, -2) + turbina(590, 204, 58, 1.15, 6.5, -4) +
        cresta(52, 214, 44, K.cerca, { suave: 1, f: .009 }) + domo(402, 190, 15) + olas(236, K.mar2, 6, 1, 3) + faro(350, 238, 42) + grua(690, 248, .92) + ave(44, .9, 36, -8);
    },
    valparaiso: function () {
      var cerro = function (x) { return 240 - 82 * Math.exp(-Math.pow((x - 410) / 62, 2)) - 62 * Math.exp(-Math.pow((x - 522) / 54, 2)); };
      var d = 'M300 262', x;
      for (x = 300; x <= 610; x += 8) d += 'L' + x + ' ' + n1(cerro(x));
      d += 'L610 262Z';
      return sol(470, 64, 16) + nube(600, 50, 1, 44, 5, .18) + '<path d="' + d + '" fill="' + K.cerca + '"/>' + casas(325, 590, cerro, 3, 11) +
        '<line x1="455" y1="214" x2="486" y2="176" stroke="' + K.luz + '" stroke-width="1" opacity=".5"/><rect x="-3" y="-3" width="8" height="5" fill="' + K.nar + '">' + at('translate', '453 212;483 177;453 212', 14, 0, 1) + '</rect>' +
        olas(234, K.mar, 5, 1, 2.5) + barco(630, 226, .9, 26) + '<rect x="610" y="224" width="12" height="8" fill="#E74100" opacity=".9"/><rect x="623" y="224" width="12" height="8" fill="#006EDC"/><rect x="616" y="216" width="12" height="8" fill="#D9D9D9" opacity=".9"/>' +
        grua(712, 246, .84) + ave(40, 1, 28, -5) + ave(60, .75, 34, -16);
    },
    metropolitana: function () {
      return sol(650, 56, 15) + cresta(61, 168, 120, K.medio, { nieve: 26, rough: 1.4 }) + '<rect x="0" y="150" width="760" height="110" fill="rgba(255,190,140,.06)"/>' +
        edificios(404, 640, 4, 238, 74, K.cerca, true) + torre(528, 238, 128, 17, K.cerca2) + edificios(404, 640, 14, 238, 44, K.cerca2, false) + grua(690, 248, .96) + nube(450, 40, .9, 48, 1, .14) + ave(36, 1, 30, -2) + ave(54, .8, 33, -18);
    },
    ohiggins: function () {
      return sol(610, 58, 16) + nube(440, 46, 1, 44, 4, .18) + cresta(71, 160, 96, K.lejos, { nieve: 24, rough: 1.4 }) + cresta(72, 190, 40, K.medio, { suave: 1, f: .009 }) +
        '<path d="M-10 262L-10 208Q500 196 760 210V262Z" fill="' + K.cerca + '"/>' + vinas(640, 206, 330, 730, 262, 22, 3) + tractor(236, 380, 560, 40) + grua(700, 248, .92) + condor(46, 1, 55, -9) + ave(78, .7, 30, -20);
    },
    maule: function () {
      return sol(470, 66, 15) + nube(640, 42, 1, 46, 7, .16) + cresta(81, 176, 70, K.lejos, { nieve: 18 }) + cono(560, 206, 100, 150, K.medio, 1, 9) +
        '<path d="M-10 262L-10 222Q520 205 760 218V262Z" fill="' + K.cerca + '"/>' + brillos(3, 14, 380, 520, 226, 240) + bosque(520, 680, 232, 22, 38, K.cerca2, 5) + vinas(420, 224, 330, 520, 262, 10, 3) + grua(716, 248, .86) + ave(40, 1, 32, -6) + condor(72, .8, 58, -26);
    },
    nuble: function () {
      return sol(450, 62, 14) + nube(600, 54, 1, 40, 2, .2) + cresta(91, 170, 70, K.lejos, { nieve: 16 }) + cono(530, 204, 110, 160, K.medio, 1, 8) + cono(612, 204, 80, 120, K.medio, 1, 6) + humo(530, 98, 5, 8) +
        cresta(92, 214, 42, K.cerca, { suave: 1 }) + bosque(350, 700, 236, 20, 40, K.cerca2, 9) + humo(430, 238, 3, 6, '#fff') + grua(716, 250, .86) + ave(40, 1, 30, -3);
    },
    biobio: function () {
      return sol(430, 60, 14) + nube(600, 44, 1, 42, 3, .2) + cresta(101, 168, 64, K.lejos, { nieve: 12 }) + cono(640, 200, 90, 140, K.medio, 1, 8) + turbina(400, 202, 54, 1, 7, 0) + turbina(450, 198, 48, .95, 8, -3) +
        chimenea(520, 214, 40, 8) + chimenea(540, 214, 30, 7) + '<path d="M-10 262L-10 214H760V262Z" fill="' + K.cerca + '"/>' + olas(236, K.mar2, 7, 1, 2.5) + puente(350, 600, 226, 56) + barco(670, 238, .8, 24) + grua(724, 250, .8) + ave(38, 1, 29, -1) + ave(58, .8, 34, -17);
    },
    araucania: function () {
      return sol(450, 62, 14) + nube(620, 48, 1.1, 40, 6, .2) + cresta(111, 176, 56, K.lejos, { suave: 1 }) + cono(540, 206, 124, 190, K.medio, 1, 9) + humo(540, 80, 6, 9) + '<circle cx="540" cy="82" r="2.4" fill="' + K.nar + '">' + an('opacity', '.4;1;.4', 2.2) + '</circle>' +
        '<path d="M-10 262L-10 224Q440 214 560 222T760 220V262Z" fill="' + K.cerca + '"/>' + brillos(8, 12, 380, 560, 228, 244) + araucaria(430, 240, 36, K.cerca2, 0) + araucaria(470, 244, 30, K.cerca2, 2) + araucaria(630, 242, 38, K.cerca2, 1) + araucaria(662, 246, 28, K.cerca2, 3) + grua(716, 250, .8) + condor(50, 1, 52, -14) + ave(76, .7, 30, -8);
    },
    losrios: function () {
      return nube(460, 42, 1.3, 36, 1, .3) + nube(620, 56, 1.2, 44, 9, .28) + nube(540, 34, 1.5, 52, 5, .24) + cresta(121, 178, 46, K.lejos, { suave: 1 }) + cresta(122, 204, 44, K.medio, { suave: 1 }) +
        bosque(330, 760, 226, 24, 44, K.cerca, 2) + '<path d="M-10 262L-10 238Q470 228 600 238T760 236V262Z" fill="' + K.cerca2 + '"/>' + olas(246, K.mar2, 8, 1, 2) + barco(520, 240, .7, 28) + grua(712, 252, .78) + lluvia(4, 46, 330, 760) + ave(70, .7, 40, -10);
    },
    loslagos: function () {
      return sol(620, 64, 13) + nube(450, 50, 1, 44, 3, .2) + cresta(131, 176, 54, K.lejos, { suave: 1 }) + cono(500, 206, 132, 180, K.medio, 1, 10) +
        '<path d="M-10 262L-10 226Q500 218 760 228V262Z" fill="' + K.mar2 + '"/>' + brillos(6, 16, 360, 700, 230, 252) + '<path d="M-10 262L-10 246Q420 240 520 248T760 244V262Z" fill="' + K.cerca + '"/>' + palafitos(560, 242, 3) + barco(420, 238, .7, 26) + grua(720, 252, .74) + ave(40, 1, 31, -5) + ave(60, .8, 36, -18);
    },
    aysen: function () {
      return nieveCae(5, 46, 330, 760) + cresta(141, 162, 118, K.lejos, { nieve: 30, rough: 1.6 }) + glaciar(470, 214, 140, 64) + cresta(142, 200, 70, K.medio, { nieve: 18, rough: 1.5 }) +
        '<path d="M-10 262L-10 230Q500 222 760 232V262Z" fill="' + K.mar2 + '"/>' + olas(244, K.mar, 9, 1, 2) + bosque(350, 520, 240, 20, 34, K.cerca2, 7) + bosque(640, 760, 240, 20, 34, K.cerca2, 8) + barco(580, 238, .6, 30) + grua(704, 252, .72) + condor(50, 1, 56, -12);
    },
    magallanes: function () {
      return nube(470, 44, 1.2, 24, 2, .25) + nube(650, 58, 1.1, 28, 8, .22) + cresta(151, 190, 50, K.lejos, { nieve: 14 }) + torresPaine(560, 222) + glaciar(380, 214, 110, 44) +
        '<path d="M-10 262L-10 228Q520 220 760 226V262Z" fill="' + K.mar2 + '"/>' + olas(242, K.mar, 6, -1, 2) + barco(420, 238, .65, 30) + '<path d="M-10 262L-10 246Q500 238 760 248V262Z" fill="' + K.cerca + '"/>' + pinguino(500, 254, 1, 0) + pinguino(520, 256, .9, .4) + pinguino(544, 254, 1.05, .7) + grua(712, 252, .72) + ave(40, 1, 22, -3) + condor(70, .85, 46, -20);
    },
    pais: function () {
      return sol(420, 60, 14) + estrellas(2, 14, 560, 760, 6, 70) + nube(560, 54, 1, 44, 2, .18) + cresta(161, 160, 112, K.lejos, { nieve: 26, rough: 1.5 }) + cono(600, 208, 78, 120, K.medio, 1, 7) + humo(600, 136, 4, 8) +
        '<path d="M-10 262L-10 220Q450 206 560 216T760 214V262Z" fill="' + K.cerca + '"/>' + turbina(380, 214, 36, .8, 7, 0) + turbina(412, 212, 32, .75, 8, -2) + edificios(450, 520, 9, 238, 46, K.cerca2, true) + palmera(548, 242, 30, K.cerca2, 0) + cactus(574, 240, 20, K.cerca2) + bosque(650, 700, 240, 16, 28, K.cerca2, 3) +
        olas(244, K.mar2, 6, 1, 2.5) + barco(480, 240, .55, 28) + pinguino(740, 252, .7, 0) + grua(704, 250, .74) + condor(46, 1, 52, -9) + ave(70, .8, 32, -14);
    }
  };

  /* ---------- fotos por región (img/regiones/<slug>.jpg) ----------
     valor = posición vertical del recorte (%). Encima de la foto solo quedan los objetos en movimiento. */
  var FOTOS = { arica: 22, tarapaca: 42, antofagasta: 50, atacama: 38, coquimbo: 38, valparaiso: 50, metropolitana: 45, ohiggins: 30,
    maule: 55, nuble: 50, biobio: 55, araucania: 40, losrios: 50, loslagos: 55, aysen: 35, magallanes: 22, pais: 50 };
  function movimiento() {
    return nube(470, 46, 1, 44, 3, .22) + grua(690, 250, .9) + ave(40, 1, 30, -4) + ave(60, .8, 36, -16);
  }

  var css = document.createElement('style');
  css.textContent =
    '.cab .escena{position:absolute;right:0;bottom:0;height:100%;aspect-ratio:' + W + '/' + H + ';max-width:100%;pointer-events:none;z-index:0;' +
    '-webkit-mask-image:linear-gradient(90deg,transparent 0,#000 26%);mask-image:linear-gradient(90deg,transparent 0,#000 26%);animation:escEntra .9s ease-out both}' +
    '.cab .escena.sobre-foto{-webkit-mask-image:none;mask-image:none;z-index:1}' +
    '.cab .escena svg{display:block;width:100%;height:100%}' +
    '.cab .foto{position:absolute;right:0;top:0;bottom:0;width:70%;overflow:hidden;pointer-events:none;z-index:0;' +
    '-webkit-mask-image:linear-gradient(90deg,transparent 0,#000 42%);mask-image:linear-gradient(90deg,transparent 0,#000 42%);animation:escEntra 1s ease-out both}' +
    '.cab .foto i{position:absolute;inset:0;background-size:cover;background-repeat:no-repeat;transform-origin:70% 50%;animation:fotoZoom 36s ease-in-out infinite alternate}' +
    '.cab .foto::after{content:"";position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,61,107,.28) 0,rgba(0,61,107,.42) 60%,rgba(0,45,85,.82) 100%)}' +
    '.cab-in,.tabs{z-index:2}' +
    '@keyframes escEntra{from{opacity:0}to{opacity:1}}' +
    '@keyframes fotoZoom{from{transform:scale(1)}to{transform:scale(1.07)}}' +
    '@media (max-width:1100px){.cab .escena{height:92%;opacity:.8}.cab .foto{width:100%}}' +
    '.cab h1{text-shadow:0 1px 14px rgba(0,35,70,.6)}' +
    '@media (max-width:760px){.cab .escena{height:48%;opacity:.6}.cab .foto{opacity:.4}}' +
    '@media (prefers-reduced-motion:reduce){.cab .escena,.cab .foto,.cab .foto i{animation:none}}';
  document.head.appendChild(css);

  function pausar(d) {
    var reducir = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    var svg = d.querySelector('svg');
    if (reducir && svg && svg.pauseAnimations) { try { svg.pauseAnimations(); } catch (e) { } }
  }
  function escena(cab, f, sobre) {
    var d = document.createElement('div');
    d.className = 'escena' + (sobre ? ' sobre-foto' : '');
    d.setAttribute('aria-hidden', 'true');
    d.innerHTML = '<svg viewBox="0 0 ' + W + ' ' + H + '" preserveAspectRatio="xMaxYMax meet" focusable="false" role="presentation">' + f() + '</svg>';
    cab.insertBefore(d, cab.firstChild);
    pausar(d);
  }
  function montar() {
    var cab = document.querySelector('.cab');
    if (!cab) return;
    var slug = (window.REG && window.REG.slug) || 'ohiggins';
    Array.prototype.forEach.call(cab.querySelectorAll('.escena,.foto'), function (e) { e.remove(); });
    if (FOTOS[slug] == null) { escena(cab, ESC[slug] || ESC.ohiggins, false); return; }
    var url = 'img/regiones/' + slug + '.jpg', im = new Image();
    im.onload = function () {
      var d = document.createElement('div');
      d.className = 'foto'; d.setAttribute('aria-hidden', 'true');
      d.innerHTML = '<i style="background-image:url(' + url + ');background-position:50% ' + FOTOS[slug] + '%"></i>';
      cab.insertBefore(d, cab.firstChild);
      escena(cab, movimiento, true);
    };
    im.onerror = function () { escena(cab, ESC[slug] || ESC.ohiggins, false); };   // si falta la foto, se muestra la ilustración
    im.src = url;
  }
  window.ESCENAS = { montar: montar, lista: Object.keys(ESC) };
  montar();
})();
