/* Selector de región compartido por «Licitaciones vigentes» y «Seguimiento de cerradas».
   - La región se elige con el parámetro ?region=<slug> de la dirección (sin parámetro = O'Higgins; ?region=pais = todo el país).
   - Cargar datos: REG.vigentes() y REG.cerradas() devuelven el mismo formato que antes (data.json / cerradas.json),
     ya combinado cuando se pide todo el país.
   - Cambiar de región recarga la página: así ningún filtro ni estado queda mezclado entre regiones. */
(function () {
  'use strict';
  // slug, nombre para mostrar, nombre corto, comunas de la región
  var LISTA = [
    ['arica', 'Región de Arica y Parinacota', 'Arica y Parinacota', 4],
    ['tarapaca', 'Región de Tarapacá', 'Tarapacá', 7],
    ['antofagasta', 'Región de Antofagasta', 'Antofagasta', 9],
    ['atacama', 'Región de Atacama', 'Atacama', 9],
    ['coquimbo', 'Región de Coquimbo', 'Coquimbo', 15],
    ['valparaiso', 'Región de Valparaíso', 'Valparaíso', 38],
    ['metropolitana', 'Región Metropolitana de Santiago', 'Metropolitana', 52],
    ['ohiggins', 'Región de O\'Higgins', 'O\'Higgins', 33],
    ['maule', 'Región del Maule', 'Maule', 30],
    ['nuble', 'Región de Ñuble', 'Ñuble', 21],
    ['biobio', 'Región del Biobío', 'Biobío', 33],
    ['araucania', 'Región de La Araucanía', 'La Araucanía', 32],
    ['losrios', 'Región de Los Ríos', 'Los Ríos', 12],
    ['loslagos', 'Región de Los Lagos', 'Los Lagos', 30],
    ['aysen', 'Región de Aysén', 'Aysén', 10],
    ['magallanes', 'Región de Magallanes y la Antártica Chilena', 'Magallanes', 11]
  ];
  var POR = {}; LISTA.forEach(function (r) { POR[r[0]] = r; });
  var TOTAL_COMUNAS = LISTA.reduce(function (a, r) { return a + r[3]; }, 0);

  var slug = 'ohiggins';
  try {
    var p = new URLSearchParams(location.search).get('region');
    if (p === 'pais' || POR[p]) slug = p;
  } catch (e) { /* navegador antiguo: se queda O'Higgins */ }
  var pais = slug === 'pais';

  var REG = {
    slug: slug,
    pais: pais,
    esOH: slug === 'ohiggins',
    lista: LISTA,
    titulo: pais ? 'Todo el país' : POR[slug][1],
    corto: pais ? 'Todo el país' : POR[slug][2],
    comunas: pais ? TOTAL_COMUNAS : POR[slug][3],
    indice: null
  };
  REG.enLugar = pais ? 'en todo el país' : 'en la ' + REG.titulo;      // «en la Región de Valparaíso»
  REG.deLugar = pais ? 'de todo el país' : 'de la ' + REG.titulo;
  REG.alLugar = pais ? 'todo el país' : 'la ' + REG.titulo;
  REG.lugarCorto = pais ? 'en todo el país' : 'en ' + REG.corto;
  REG.nombreDe = function (s) { return POR[s] ? POR[s][1] : String(s || ''); };
  REG.cortoDe = function (s) { return POR[s] ? POR[s][2] : ''; };
  REG.nuevaUrl = function (s) {
    return location.pathname + (s === 'ohiggins' ? '' : '?region=' + s);
  };
  REG.href = function (base) {
    return base + (slug === 'ohiggins' ? '' : '?region=' + slug);
  };

  /* Nombres de comuna: las de O'Higgins se normalizan con la lista oficial (en cada página); las demás se muestran
     con mayúscula inicial si la API las entrega en MAYÚSCULAS. */
  var MINUS = { de: 1, del: 1, la: 1, las: 1, los: 1, y: 1, el: 1 };
  REG.tituloComuna = function (raw) {
    var t = String(raw == null ? '' : raw).trim();
    if (!t) return '';
    if (t !== t.toUpperCase()) return t;
    return t.toLowerCase().split(' ').map(function (w, i) {
      return (i > 0 && MINUS[w]) ? w : w.charAt(0).toUpperCase() + w.slice(1);
    }).join(' ');
  };

  function getJSON(url) {
    return fetch(url + '?v=' + Date.now(), { cache: 'no-store' }).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.json();
    });
  }
  function maxFecha(arr) {
    var m = '';
    arr.forEach(function (x) { if (x && String(x) > m) m = String(x); });
    return m || null;
  }

  var pIndice = null;
  REG.cargarIndice = function () {
    if (!pIndice) pIndice = getJSON('regiones.json').then(function (d) { REG.indice = d; return d; }, function () { return null; });
    return pIndice;
  };

  /* Todas las regiones: se leen los 16 archivos y se combinan en un solo objeto con el formato de siempre. */
  function todas(sufijo) {
    return Promise.all(LISTA.map(function (r) {
      return getJSON('regiones/' + r[0] + sufijo + '.json').catch(function () { return null; });
    })).then(function (ds) {
      var ok = ds.filter(Boolean);
      if (!ok.length) throw new Error('no hay archivos por región todavía');
      return ok;
    });
  }

  REG.vigentes = function () {
    if (!pais) {
      return getJSON('regiones/' + slug + '.json').catch(function (e) {
        if (slug === 'ohiggins') return getJSON('data.json');   // instalación anterior, sin vista por región
        throw e;
      });
    }
    return todas('').then(function (ok) {
      var base = ok.slice().sort(function (a, b) { return String(b.generado || '').localeCompare(String(a.generado || '')); })[0];
      var desde = maxFecha(ok.map(function (d) { return d.historial_desde; }));
      var hist = [], lics = [];
      ok.forEach(function (d) {
        lics = lics.concat(d.licitaciones || []);
        (d.historial || []).forEach(function (h) {
          // la serie del país empieza cuando empezó a registrarse todo el país
          if (!desde || String(h[0]) >= desde) hist.push(h);
        });
      });
      return {
        generado: base.generado, generado_texto: base.generado_texto, fuente: base.fuente,
        total_activas_pais: base.total_activas_pais, total_region: lics.length,
        sin_clasificar: base.sin_clasificar || 0, sin_migrar: base.sin_migrar || 0,
        parcial: !!base.parcial, demo: !!base.demo,
        historial_desde: desde, historial: hist, licitaciones: lics, pais: true
      };
    });
  };

  REG.cerradas = function () {
    if (!pais) {
      return getJSON('regiones/' + slug + '-cerradas.json').catch(function (e) {
        if (slug === 'ohiggins') return getJSON('cerradas.json');
        throw e;
      });
    }
    return todas('-cerradas').then(function (ok) {
      var lics = [];
      ok.forEach(function (d) { lics = lics.concat(d.licitaciones || []); });
      var base = ok[0];
      return {
        generado: base.generado, generado_texto: base.generado_texto, fuente: base.fuente,
        desde: maxFecha(ok.map(function (d) { return d.desde; })),
        total: lics.length, solo_afines: false, licitaciones: lics, pais: true
      };
    });
  };

  /* Estilos del selector (usa la paleta del panel) */
  var css = document.createElement('style');
  css.textContent =
    '.reg-sel{display:inline-flex;align-items:center;gap:8px;margin-top:10px;padding:4px 5px 4px 13px;border-radius:999px;' +
    'background:rgba(255,255,255,.13);border:1px solid rgba(255,255,255,.38);color:#fff;font-size:13.5px;font-weight:600}' +
    '.reg-sel svg{width:16px;height:16px;flex:none}' +
    '.reg-sel select{font:inherit;font-weight:700;color:#003D6B;background:#fff;border:0;border-radius:999px;padding:7px 12px;max-width:380px;cursor:pointer}' +
    '.reg-sel select:focus-visible{outline:3px solid #E74100;outline-offset:2px}' +
    '.reg-nota{font-size:13px;color:#C9DCF0;margin:6px 0 0;max-width:70ch}' +
    '.marca{max-width:100%}.marca>div{min-width:0;max-width:100%}' +
    '.reg-sel{max-width:100%;box-sizing:border-box}.reg-sel select{flex:1 1 auto;min-width:0;max-width:none}' +
    '@media print{.reg-sel{display:none!important}}';
  document.head.appendChild(css);

  /* Pone el selector en la cabecera y actualiza título, enlaces de las pestañas y textos de la página.
     opciones.metrica: 'vigentes' (cuenta de vigentes) o 'cerradas' (cuenta de cerradas afines). */
  REG.montar = function (opciones) {
    opciones = opciones || {};
    var base = opciones.titulo || '';
    var h1 = document.querySelector('.cab h1');
    if (h1 && base) h1.textContent = base + ' · ' + REG.titulo;
    if (base) document.title = base + ' · ' + REG.titulo + ' | CChC';
    document.querySelectorAll('.tabs a').forEach(function (a) {
      var h = a.getAttribute('href') || '';
      a.setAttribute('href', REG.href(h === './' || h === '' ? './' : h));
    });
    var cont = document.querySelector('.marca > div') || (h1 && h1.parentNode);
    if (!cont) return;
    var w = document.createElement('label');
    w.className = 'reg-sel';
    w.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 21s-7-6.2-7-11a7 7 0 0 1 14 0c0 4.8-7 11-7 11z"/><circle cx="12" cy="10" r="2.5"/></g></svg>' +
      '<span>Región</span><select id="reg-select" aria-label="Elegir región"></select>';
    cont.appendChild(w);
    var sel = w.querySelector('select');
    function llenar() {
      var ix = REG.indice && REG.indice.regiones, m = opciones.metrica === 'cerradas' ? 'cerradas_afines' : 'vigentes';
      var tot = 0, h = '';
      LISTA.forEach(function (r) { if (ix && ix[r[0]]) tot += ix[r[0]][m] || 0; });
      function op(v, t, n) {
        return '<option value="' + v + '"' + (v === slug ? ' selected' : '') + '>' + t + (n == null ? '' : ' (' + n.toLocaleString('es-CL') + ')') + '</option>';
      }
      h += op('ohiggins', POR.ohiggins[1], ix && ix.ohiggins ? ix.ohiggins[m] : null);
      h += op('pais', 'Todo el país', ix ? tot : null);
      h += '<optgroup label="Otras regiones">';
      LISTA.forEach(function (r) { if (r[0] !== 'ohiggins') h += op(r[0], r[1], ix && ix[r[0]] ? ix[r[0]][m] : null); });
      h += '</optgroup>';
      sel.innerHTML = h;
      sel.value = slug;
    }
    llenar();
    sel.addEventListener('change', function () { location.href = REG.nuevaUrl(sel.value); });
    REG.cargarIndice().then(function (d) { if (d) llenar(); });
    if (!REG.esOH) {
      var n = document.createElement('p');
      n.className = 'reg-nota';
      n.textContent = 'La región es la de la unidad que compra, que no siempre es donde se ejecuta la obra.';
      cont.appendChild(n);
    }
  };

  window.REG = REG;
})();
