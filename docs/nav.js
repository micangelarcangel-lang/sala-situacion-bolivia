/* NAVEGACIÓN DE LA SALA DE SITUACIÓN — UN SOLO MANIFIESTO
   De este bloque salen: el menú superior (áreas, ítems y «para qué sirve» de cada uno), el buscador universal Ctrl+K, el resaltado del área y del ítem activos
   y las pruebas automáticas (tests/test_navegacion.py lo lee tal cual: es JSON válido).
   Reglas: cada destino aparece UNA sola vez en el menú · cada área y cada ítem dicen para qué sirven · toda página del sistema está aquí (en el menú o en «paginas»).
   Para añadir una página o un ítem basta una línea en el manifiesto: el menú, el buscador y las pruebas se enteran solos. */
(function () {
  "use strict";
  var NAV = /*NAV:INICIO*/{
    "areas": [
      {"id": "hoy", "t": "Hoy", "ic": "home", "h": "index.html", "para": "Saber qué pasa ahora y qué exige atención.", "it": [
        {"id": "parte", "t": "Parte de situación", "h": "index.html", "ic": "home", "para": "Leer: qué pasó y qué es lo más grave hoy, con los tipos de evento y lo que más se mueve.", "k": "resumen portada inicio tablero alertas hoy situacion parte boletin leer"},
        {"id": "triangulacion", "t": "Triangulación", "h": "triangulacion.html", "ic": "radar", "para": "Priorizar: dónde coinciden varias fuentes independientes y qué verificar primero.", "k": "triangulacion centro de mando coincidencia fuentes prioridad confirmar verificar priorizar"},
        {"id": "mapa-vivo", "t": "Mapa en vivo", "h": "mapa-vivo.html", "ic": "map", "para": "Explorar: dónde está ocurriendo algo ahora, con capas de avisos, focos de calor, sismos y ríos.", "k": "mapa capas focos calor avisos senamhi sismos rios vivo ahora explorar"}
      ]},
      {"id": "amenazas", "t": "Amenazas", "ic": "storm", "cols": 2, "h": "index.html#tipos", "para": "Estudiar un tipo de evento a fondo: mapa, tendencias, registro e informes.", "it": [
        {"id": "geologica", "t": "Geológica", "h": "modulo.html?t=geológica", "cat": "geológica", "ic": "mount", "para": "Sismos, deslizamientos, actividad volcánica.", "k": "sismo sismos terremoto temblor deslizamiento derrumbe volcan erupcion"},
        {"id": "meteorologica", "t": "Meteorológica", "h": "modulo.html?t=meteorológica", "cat": "meteorológica", "ic": "sun", "para": "Tormentas, granizo, heladas, vientos, olas de calor o frío.", "k": "lluvia tormenta granizo helada viento ola calor frio senamhi aviso"},
        {"id": "hidrologica", "t": "Hidrológica", "h": "modulo.html?t=hidrológica", "cat": "hidrológica", "ic": "water", "para": "Inundaciones, desbordes, crecidas, riadas.", "k": "inundacion desborde crecida riada rio rios caudal lago"},
        {"id": "climatologica", "t": "Climatológica", "h": "modulo.html?t=climatológica", "cat": "climatológica", "ic": "fire", "para": "Sequía, incendios forestales, El Niño / La Niña.", "k": "incendio incendios quema sequia nino nina focos calor spi"},
        {"id": "biologica", "t": "Biológica (salud)", "h": "modulo.html?t=biológica", "cat": "biológica", "ic": "virus", "para": "Brotes, epidemias, zoonosis, intoxicaciones.", "k": "dengue sarampion brote epidemia zoonosis rabia intoxicacion malaria chikungunya fiebre amarilla covid influenza epidemiologia"},
        {"id": "tecnologica", "t": "Tecnológica", "h": "modulo.html?t=tecnológica", "cat": "tecnológica", "ic": "bolt", "para": "Derrames, explosiones, incendios de edificios, colapsos.", "k": "derrame explosion colapso gas incendio edificio quimico industrial"},
        {"id": "antropogenica", "t": "Antropogénica", "h": "modulo.html?t=antropogénica", "cat": "antropogénica", "ic": "car", "para": "Accidentes de tránsito, conflictos, bloqueos.", "k": "accidente transito bloqueo conflicto marcha vehiculo carretera"},
        {"id": "salud", "t": "Impacto en salud", "h": "modulo.html?t=salud", "ic": "heart", "para": "Víctimas y afectación sumando todos los tipos de evento.", "k": "salud victimas fallecidos heridos afectados afectacion impacto transversal"}
      ]},
      {"id": "territorio", "t": "Territorio", "ic": "map", "buscador": true, "h": "mapa.html", "para": "Conocer el riesgo y la situación de un lugar.", "it": [
        {"id": "mapa-terr", "t": "Mapa de territorios", "h": "mapa.html", "ic": "compass", "para": "Ver dónde se concentra el riesgo: indicadores por departamento o municipio y su propio índice.", "k": "mapa riesgo indice indicadores departamento municipio vulnerabilidad servicios salud"},
        {"id": "explorador", "t": "Explorador de municipios", "h": "explorador.html", "ic": "target", "para": "Ordenar y comparar: ranking por indicador y comparación lado a lado.", "k": "explorador comparar comparacion ranking ordenar indicadores municipios poblacion"}
      ]},
      {"id": "informes", "t": "Informes", "ic": "doc", "h": "informes.html", "para": "Producir y descargar documentos para informar o decidir.", "it": [
        {"id": "generar", "t": "Generar informe", "h": "informes.html", "ic": "doc", "para": "A pedido: de un hecho, un tema o un período, con PDF.", "k": "informe reporte pdf hecho tema periodo generar imprimir"},
        {"id": "expedientes", "t": "Sucesos en seguimiento", "h": "expediente.html", "ic": "files", "para": "Un solo informe por suceso, redactado por IA, con la fuente de cada cifra.", "k": "expediente suceso informe ia triangulacion seguimiento cifras fuentes"},
        {"id": "boletines", "t": "Boletines", "h": "index.html#rep", "ic": "files", "para": "Archivo de los boletines automáticos: alertas, diarios, semanales y mensuales.", "k": "boletin boletines diario semanal mensual pdf archivo"}
      ]},
      {"id": "datos", "t": "Datos y fuentes", "ic": "db", "h": "fuentes.html", "para": "Comprobar de dónde viene cada dato y reutilizarlo.", "it": [
        {"id": "tabla", "t": "Tabla de eventos", "h": "index.html#ev", "ic": "list", "para": "Buscar y filtrar los registros por tipo, lugar y fecha.", "k": "tabla eventos registros filtrar buscar base lista"},
        {"id": "descargas", "t": "Descargas y datos abiertos", "h": "index.html#dat", "ic": "dl", "para": "Bajar la base completa en formatos abiertos: CSV, Excel, JSON, GeoJSON y CAP.", "k": "descargar csv excel json geojson cap datos abiertos api exportar"},
        {"id": "fuentes", "t": "Fuentes y estado", "h": "fuentes.html", "ic": "broadcast", "para": "Qué fuentes alimentan el sistema y si cada una está respondiendo.", "k": "fuentes estado lectura medios portales senamhi usgs sedes cobertura"},
        {"id": "metodo", "t": "Indicadores y metodología", "h": "indicadores.html", "ic": "info", "para": "Cómo se calculan el riesgo, los niveles de alerta y cada indicador.", "k": "metodologia indicadores riesgo calculo niveles definiciones formula"}
      ]}
    ],
    "paginas": {
      "index.html": {"area": "hoy"},
      "centro.html": {"area": "hoy", "t": "Triangulación", "interna": true},
      "modulo.html": {"area": "amenazas"},
      "geologica.html": {"area": "amenazas", "item": "geologica"},
      "meteorologica.html": {"area": "amenazas", "item": "meteorologica"},
      "hidrologica.html": {"area": "amenazas", "item": "hidrologica"},
      "climatologica.html": {"area": "amenazas", "item": "climatologica"},
      "biologica.html": {"area": "amenazas", "item": "biologica"},
      "tecnologica.html": {"area": "amenazas", "item": "tecnologica"},
      "departamento.html": {"area": "territorio", "t": "Ficha de departamento"},
      "municipio.html": {"area": "territorio", "t": "Ficha de municipio"},
      "informe.html": {"area": "informes", "t": "Informe técnico de un hecho"},
      "expediente.html": {"area": "informes", "item": "expedientes"},
      "tema.html": {"area": "informes", "t": "Informe por tema"},
      "evento.html": {"area": "*", "t": "Informe de un evento"},
      "reporte.html": {"area": "*", "t": "Reporte para imprimir"},
      "sistema_diseno.html": {"area": "", "t": "Sistema de diseño", "interna": true}
    }
  }/*NAV:FIN*/;
  window.SALA_NAV = NAV;

  /* ---------- utilidades ---------- */
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]; }); }
  function norm(s) { return String(s || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, ""); }
  function url(h) { return encodeURI(h); }   /* solo para las rutas del manifiesto; las de territorios y eventos ya salen codificadas */
  function ic(n) { return (window.S2 && S2.ic) ? S2.ic(n) : ""; }
  function get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  function put(k, v) { try { localStorage.setItem(k, v); } catch (e) {} }
  function sget(k) { try { return sessionStorage.getItem(k); } catch (e) { return null; } }
  function sput(k, v) { try { sessionStorage.setItem(k, v); } catch (e) {} }
  function jget(k, d) { try { return JSON.parse(get(k)) || d; } catch (e) { return d; } }
  function partes(h) { var i = h.indexOf("#"), hash = i >= 0 ? h.slice(i + 1) : "", r = i >= 0 ? h.slice(0, i) : h, j = r.indexOf("?"); return {f: j >= 0 ? r.slice(0, j) : r, q: j >= 0 ? r.slice(j + 1) : "", hash: hash}; }
  function itemsTodos() { var L = []; NAV.areas.forEach(function (a) { a.it.forEach(function (it) { L.push({a: a, it: it}); }); }); return L; }

  /* ---------- dónde estoy: área e ítem activos (misma lógica en el menú, el buscador y las pruebas) ---------- */
  function contexto(pagina, hash, search) {
    var q = new URLSearchParams(search || ""), pg = NAV.paginas[pagina] || {}, mejor = null, pts = -1;
    if (pg.item) { itemsTodos().forEach(function (x) { if (x.it.id === pg.item) mejor = x; }); }
    else {
      itemsTodos().forEach(function (x) {
        var p = partes(x.it.h), n = 0; if (p.f !== pagina) return;
        if (p.q) { var ok = true; new URLSearchParams(p.q).forEach(function (v, k) { if (q.get(k) !== v) ok = false; }); if (!ok) return; n += 2; }
        if (p.hash) { if (p.hash !== hash) return; n += 1; } else if (pagina === "index.html" && hash && hash !== "res") return;
        if (n > pts) { mejor = x; pts = n; }
      });
    }
    var area = mejor ? mejor.a.id : (pg.area != null ? pg.area : "");
    if (area === "*") area = sget("sala_area") || "informes";
    else if (area) sput("sala_area", area);
    return {area: area, item: mejor ? mejor.it.id : "", pagina: pagina};
  }


  /* ---------- ruta de migas: sale del manifiesto y es igual en todas las páginas (antes cada módulo escribía la suya a mano y decía «Tablero») ----------
     migas()      → Hoy › Área › Página actual            migas([{t, h}, …]) → Hoy › Área › … (para niveles más profundos: departamento, municipio) */
  function migas(extra) {
    var f = location.pathname.split("/").pop() || "index.html", c = contexto(f, location.hash.slice(1), location.search), pg = NAV.paginas[f] || {}, ar = null, it = null, L = [{t: "Hoy", h: "index.html"}];
    NAV.areas.forEach(function (a) { if (a.id === c.area) ar = a; a.it.forEach(function (x) { if (x.id === c.item) it = x; }); });
    if (ar && ar.id !== "hoy") L.push({t: ar.t, h: url(ar.h || ar.it[0].h)});   /* los enlaces de «extra» ya vienen codificados */
    if (extra) extra.forEach(function (x) { L.push(x); }); else L.push({t: it ? it.t : (pg.t || document.title.split(" — ")[0])});
    return L.map(function (x, i) {
      var ultimo = i === L.length - 1;
      return (i ? '<span class="tsep" aria-hidden="true">›</span>' : "") + (ultimo || !x.h ? '<b' + (ultimo ? ' aria-current="page"' : "") + '>' + esc(x.t) + '</b>' : '<a href="' + esc(x.h) + '">' + esc(x.t) + '</a>');
    }).join("");
  }

  /* ---------- menú superior ---------- */
  function htmlArea(a, ctx) {
    var S = (window.S2 && S2.S) || {}, col = S.COLCAT || {};
    var li = a.it.map(function (it) {
      var act = ctx.item === it.id, c = it.cat ? col[it.cat] : "";
      return '<li><a class="nx-i' + (act ? " act" : "") + '" href="' + esc(url(it.h)) + '"' + (act ? ' aria-current="page"' : "") + (c ? ' style="--c:' + c + '"' : "") + '>' +
        '<span class="nx-ic">' + ic(it.ic) + '</span><span class="nx-tx"><b>' + esc(it.t) + '</b><small>' + esc(it.para) + '</small></span>' +
        (it.cat ? '<span class="nx-bd" data-cat="' + esc(it.cat) + '" hidden></span>' : "") + '</a></li>';
    }).join("");
    var q = a.buscador ? '<div class="nx-q"><label for="nxq">Ir directo a un departamento o municipio</label><div class="nx-qb">' + ic("search") +
      '<input id="nxq" type="search" placeholder="Escribe: El Alto, Beni, Achacachi…" autocomplete="off" spellcheck="false" role="combobox" aria-expanded="false" aria-controls="nxqr" aria-autocomplete="list"></div>' +
      '<ul id="nxqr" class="nx-qr" role="listbox" hidden></ul><div class="nx-rec" id="nxrec" hidden></div></div>' : "";
    return '<div class="nx-g' + (ctx.area === a.id ? " on" : "") + '" data-g="' + a.id + '"><button class="nx-b" type="button" aria-expanded="false" aria-controls="nxp-' + a.id + '">' + ic(a.ic) + '<span>' + esc(a.t) + '</span>' +
      (a.id === "amenazas" ? '<i class="nx-pt" id="nxpt" hidden></i>' : "") + ic("caret") + '</button>' +
      '<div class="nx-p' + (a.cols ? " wide" : "") + '" id="nxp-' + a.id + '" role="region" aria-label="' + esc(a.t) + '"><div class="nx-h"><b>' + esc(a.t) + '</b><span>' + esc(a.para) + '</span></div>' + q +
      '<ul class="nx-l' + (a.cols ? " c2" : "") + '">' + li + '</ul></div></div>';
  }
  function html(ctx) { return NAV.areas.map(function (a) { return htmlArea(a, ctx); }).join(""); }
  function botonBuscar() {
    var mac = /Mac|iPhone|iPad/.test(navigator.platform || "");
    return '<button class="ghost" id="btnBuscar" type="button" aria-haspopup="dialog" data-tip="Buscar un tipo de evento, un territorio, un informe o un dato">' + ic("search") + '<span class="nx-lb">Buscar</span><kbd class="nx-kb">' + (mac ? "⌘K" : "Ctrl K") + '</kbd></button>';
  }
  function refrescar() {
    var ctx = contexto(location.pathname.split("/").pop() || "index.html", location.hash.slice(1), location.search);
    [].forEach.call(document.querySelectorAll(".hdr .nx-g[data-g]"), function (g) { g.classList.toggle("on", g.dataset.g === ctx.area); });
    var id = ctx.item, hit = null;
    [].forEach.call(document.querySelectorAll(".hdr .nx-i"), function (a) { a.classList.remove("act"); a.removeAttribute("aria-current"); });
    NAV.areas.forEach(function (ar, i) { ar.it.forEach(function (it, j) { if (it.id === id) hit = document.querySelectorAll(".hdr .nx-g[data-g='" + ar.id + "'] .nx-i")[j]; }); });
    if (hit) { hit.classList.add("act"); hit.setAttribute("aria-current", "page"); }
  }

  /* ---------- indicadores en vivo (los mismos números que las tarjetas del inicio: función compartida S2.conteoTipos) ---------- */
  var EV = [];
  function datos(ev, conteo) {
    EV = ev || [];
    if (!conteo) return;
    var col = (window.S2 && S2.NIVCOL) || [], txt = (window.S2 && S2.NIVTXT) || [], top = -1;
    [].forEach.call(document.querySelectorAll(".nx-bd[data-cat]"), function (b) {
      var r = conteo[b.dataset.cat]; if (!r) return;
      var lv = r.n24 && r.mx24 >= 0 ? Math.min(3, Math.floor(r.mx24)) : -1;
      if (lv > top) top = lv;
      b.hidden = false; b.style.setProperty("--nv", lv >= 0 ? col[lv] : "#7b8da6");
      b.innerHTML = "<b>" + r.n24 + "</b> en 24 h";
      b.title = r.n24 + " en las últimas 24 h · " + r.n30 + " en 30 días" + (lv >= 0 ? " · nivel más alto de hoy: " + String(txt[lv] || "").toLowerCase() : "");
    });
    var pt = document.getElementById("nxpt");
    if (pt) { pt.hidden = top < 0; if (top >= 0) { pt.style.setProperty("--nv", col[top]); pt.title = "Hay eventos hoy · nivel más alto: " + String(txt[top] || "").toLowerCase(); } }
  }

  /* ---------- territorios (buscador del menú y del Ctrl+K) ---------- */
  var TER = null, TERP = null;
  function territorios() {
    if (TER) return Promise.resolve(TER);
    if (!TERP) TERP = fetch("buscar_territorios.json?t=" + Math.floor(Date.now() / 3600e3)).then(function (r) { return r.json(); }).then(function (j) {
      TER = [].concat(j.dep.map(function (d) { return {n: d, d: "", dep: true, x: norm(d)}; }), j.mun.map(function (m) { return {n: m[0], d: m[1], dep: false, x: norm(m[0])}; }));
      return TER;
    }).catch(function () { TER = []; return TER; });
    return TERP;
  }
  function hrefTer(t) { return t.dep ? "departamento.html?d=" + encodeURIComponent(t.n) : "municipio.html?d=" + encodeURIComponent(t.d) + "&m=" + encodeURIComponent(t.n); }
  function buscaTer(q, max) {
    var s = norm(q).trim(); if (!s || !TER) return [];
    var tk = s.split(/\s+/), r = [];
    TER.forEach(function (t) {
      var pt = 0;
      if (t.x === s) pt = 100; else if (t.x.indexOf(s) === 0) pt = 80; else {
        var pal = t.x.split(/\s+/), ok = tk.every(function (k) { return pal.some(function (w) { return w.indexOf(k) === 0; }); });
        if (ok) pt = 60; else if (t.x.indexOf(s) >= 0) pt = 40;
      }
      if (pt) r.push({t: t, p: pt + (t.dep ? 5 : 0)});
    });
    r.sort(function (a, b) { return b.p - a.p || a.t.n.localeCompare(b.t.n, "es"); });
    return r.slice(0, max || 8).map(function (x) { return x.t; });
  }
  function recordaTer() {
    var f = location.pathname.split("/").pop(), q = new URLSearchParams(location.search), d = q.get("d"), m = q.get("m");
    if ((f !== "departamento.html" && f !== "municipio.html") || !d) return;
    var n = f === "municipio.html" && m ? m : d, it = {n: n, d: f === "municipio.html" ? d : "", dep: f === "departamento.html", h: location.pathname.split("/").pop() + location.search};
    var L = jget("sala_terr_rec", []).filter(function (x) { return x.h !== it.h; }); L.unshift(it); put("sala_terr_rec", JSON.stringify(L.slice(0, 6)));
  }
  function pintaRecientes() {
    var el = document.getElementById("nxrec"); if (!el) return;
    var L = jget("sala_terr_rec", []).slice(0, 4); if (!L.length) { el.hidden = true; return; }
    el.hidden = false; el.innerHTML = '<span>Recientes</span>' + L.map(function (x) { return '<a class="nx-chip" href="' + esc(x.h) + '">' + esc(x.n) + (x.d ? ' <small>' + esc(x.d) + '</small>' : "") + '</a>'; }).join("");
  }
  function iniciaBuscadorMenu() {
    var inp = document.getElementById("nxq"), ul = document.getElementById("nxqr"); if (!inp) return;
    var sel = -1, L = [];
    function pinta() {
      L = buscaTer(inp.value, 7); sel = L.length ? 0 : -1;
      ul.hidden = !L.length; inp.setAttribute("aria-expanded", L.length ? "true" : "false");
      ul.innerHTML = L.map(function (t, i) { return '<li role="option" id="nxqo' + i + '" aria-selected="' + (i === sel) + '"><a href="' + esc(hrefTer(t)) + '"><b>' + esc(t.n) + '</b><small>' + (t.dep ? "Departamento · ficha" : "Municipio de " + esc(t.d) + " · ficha") + '</small></a></li>'; }).join("");
      if (sel >= 0) inp.setAttribute("aria-activedescendant", "nxqo0"); else inp.removeAttribute("aria-activedescendant");
    }
    function marca(i) { sel = i; [].forEach.call(ul.children, function (li, k) { li.setAttribute("aria-selected", k === i); }); if (i >= 0) inp.setAttribute("aria-activedescendant", "nxqo" + i); }
    inp.addEventListener("focus", function () { territorios().then(function () { if (inp.value) pinta(); }); });
    inp.addEventListener("input", function () { territorios().then(pinta); });
    inp.addEventListener("keydown", function (e) {
      if (e.key === "ArrowDown" && L.length) { e.preventDefault(); marca((sel + 1) % L.length); e.stopPropagation(); }
      else if (e.key === "ArrowUp" && L.length) { e.preventDefault(); marca((sel - 1 + L.length) % L.length); e.stopPropagation(); }
      else if (e.key === "Enter" && sel >= 0) { e.preventDefault(); location.href = hrefTer(L[sel]); }
    });
    inp.addEventListener("click", function (e) { e.stopPropagation(); });
  }

  /* ---------- buscador universal (Ctrl/⌘ + K, «/» o el botón Buscar) ---------- */
  var STOP = {de: 1, del: 1, en: 1, la: 1, el: 1, los: 1, las: 1, y: 1, por: 1, hoy: 1, ahora: 1, un: 1, una: 1, ver: 1, ir: 1, a: 1};
  function accionesPaleta() {
    var root = document.documentElement, claro = root.getAttribute("data-theme") === "light";
    return [
      {t: claro ? "Cambiar a tema oscuro" : "Cambiar a tema claro", para: "Apariencia de toda la Sala de Situación", ic: "palette", k: "tema claro oscuro apariencia modo noche dia", fn: function () { var b = document.querySelector('.nx-seg[data-k="tema"] button[data-v="' + (claro ? "dark" : "light") + '"]'); if (b) b.click(); }},
      {t: "Recorrido guiado de esta página", para: "Un minuto: qué hay en esta pantalla y cómo se usa", ic: "help", k: "guia ayuda recorrido tutorial como se usa", fn: function () { var b = document.getElementById("btnTour"); if (b) b.click(); }},
      {t: "Imprimir esta página", para: "Versión para papel o PDF del navegador", ic: "print", k: "imprimir pdf papel", fn: function () { window.print(); }}
    ];
  }
  function indicePaleta() {
    var L = [];
    NAV.areas.forEach(function (a) { a.it.forEach(function (it) { L.push({g: "Ir a", t: it.t, s: a.t + " · " + it.para, h: url(it.h), ic: it.ic, x: norm(it.t + " " + a.t + " " + it.k), w: 20, c: it.cat}); }); });
    NAV.areas.forEach(function (a) { var p = a.it[0]; L.push({g: "Ir a", t: a.t, s: "Área · " + a.para, h: url(p.h), ic: a.ic, x: norm(a.t + " area " + a.para), w: 12}); });
    accionesPaleta().forEach(function (a) { L.push({g: "Acciones", t: a.t, s: a.para, fn: a.fn, ic: a.ic, x: norm(a.t + " " + a.k), w: 4}); });
    return L;
  }
  var CP = {el: null, inp: null, ul: null, sel: 0, res: [], prev: null};
  function resultadosPaleta(q) {
    var s = norm(q).trim(), r = [];
    if (!s) {
      var rec = jget("sala_pal_rec", []);
      if (rec.length) r = r.concat(rec.slice(0, 5).map(function (x) { x.g = "Recientes"; return x; }));
      var sug = ["parte", "triangulacion", "mapa-vivo", "explorador", "fuentes"];
      NAV.areas.forEach(function (a) { a.it.forEach(function (it) { if (sug.indexOf(it.id) >= 0) r.push({g: "Sugerencias", t: it.t, s: a.t + " · " + it.para, h: url(it.h), ic: it.ic}); }); });
      return r.concat(accionesPaleta().slice(0, 2).map(function (a) { return {g: "Acciones", t: a.t, s: a.para, fn: a.fn, ic: a.ic}; })).filter(function (x, i, A) { return A.findIndex(function (y) { return y.t === x.t && y.g === x.g; }) === i; });
    }
    var rest = s;
    // 1) territorios: se reconoce el nombre dentro de la frase («dengue en El Alto») y se quita para buscar el resto
    var ter = [];
    if (TER) {
      ter = buscaTer(s, 6);
      TER.forEach(function (t) { if (t.x.length > 3 && (" " + s + " ").indexOf(" " + t.x + " ") >= 0 && ter.indexOf(t) < 0) ter.unshift(t); });
      TER.forEach(function (t) { if (t.x.length > 3 && (" " + rest + " ").indexOf(" " + t.x + " ") >= 0) rest = (" " + rest + " ").replace(" " + t.x + " ", " ").trim(); });
    }
    var tk = rest.split(/\s+/).filter(function (w) { return w && !STOP[w]; });
    // 2) páginas, módulos y acciones: todas las palabras que sobran deben aparecer
    if (tk.length) indicePaleta().forEach(function (it) {
      var pt = 0, ok = tk.every(function (k) {
        var pal = it.x.split(/\s+/), tt = norm(it.t);
        if (tt.indexOf(k) === 0) { pt += 40; return true; }
        if (pal.some(function (w) { return w.indexOf(k) === 0; })) { pt += 25; return true; }
        if (it.x.indexOf(k) >= 0) { pt += 10; return true; }
        return false;
      });
      if (ok) r.push({g: it.g, t: it.t, s: it.s, h: it.h, fn: it.fn, ic: it.ic, c: it.c, p: pt + it.w});
    });
    r.sort(function (a, b) { return b.p - a.p; });
    r = r.slice(0, 7);
    var tr = ter.slice(0, 5).map(function (t) { return {g: "Territorios", t: t.n, s: t.dep ? "Departamento · ficha de riesgo, mapa y reporte" : "Municipio de " + t.d + " · ficha de riesgo, mapa y reporte", h: hrefTer(t), ic: t.dep ? "globe" : "compass"}; });
    // 3) eventos recientes cuyo título o lugar contenga todas las palabras (solo si hay al menos 3 letras)
    var ev = [];
    if (s.length >= 3 && EV.length) {
      var ws = s.split(/\s+/).filter(function (w) { return w && !STOP[w]; });
      if (ws.length) {
        var hit = EV.filter(function (e) { var h = e.__x || (e.__x = norm(e.titulo + " " + (e.lugar || "") + " " + (e.fuente || ""))); return ws.every(function (w) { return h.indexOf(w) >= 0; }); });
        hit.sort(function (a, b) { return (b.ts || 0) - (a.ts || 0); });
        ev = hit.slice(0, 4).map(function (e) { return {g: "Eventos", t: e.titulo, s: (e.fuente || "") + " · " + (window.S2 ? S2.ago(e.ts) : ""), h: "evento.html?id=" + encodeURIComponent(e.id), ic: "siren"}; });
      }
    }
    return r.filter(function (x) { return x.g === "Ir a"; }).concat(tr, ev, r.filter(function (x) { return x.g !== "Ir a"; }));
  }
  function pintaPaleta() {
    var q = CP.inp.value; CP.res = resultadosPaleta(q);
    var h = "", g = "", n = 0;
    if (!CP.res.length) h = '<li class="cp-vacio" role="presentation">Nada coincide con «' + esc(q) + '». Prueba con un tipo de evento (sismo, dengue, incendio), un lugar (El Alto, Beni) o un dato (descargar, fuentes).</li>';
    CP.res.forEach(function (x, i) {
      if (x.g !== g) { g = x.g; h += '<li class="cp-gh" role="presentation">' + esc(g) + '</li>'; }
      h += '<li role="option" id="cpo' + i + '" aria-selected="' + (i === CP.sel) + '"><a class="cp-r" href="' + (x.h ? esc(x.h) : "#") + '" data-i="' + i + '"' + (x.c ? ' style="--c:' + x.c + '"' : "") + '><span class="cp-ic">' + ic(x.ic || "arrow") + '</span><span class="cp-t"><b>' + esc(x.t) + '</b><small>' + esc(x.s || "") + '</small></span></a></li>';
    });
    CP.ul.innerHTML = h; CP.inp.setAttribute("aria-activedescendant", CP.res.length ? "cpo" + CP.sel : "");
  }
  function marcaPaleta(i) {
    if (!CP.res.length) return; CP.sel = (i + CP.res.length) % CP.res.length;
    [].forEach.call(CP.ul.querySelectorAll("[role=option]"), function (li) { li.setAttribute("aria-selected", li.id === "cpo" + CP.sel); });
    CP.inp.setAttribute("aria-activedescendant", "cpo" + CP.sel);
    var li = document.getElementById("cpo" + CP.sel); if (li && li.scrollIntoView) li.scrollIntoView({block: "nearest"});
  }
  function elige(i) {
    var x = CP.res[i]; if (!x) return;
    if (x.g !== "Recientes" && (x.h || x.fn) && x.g !== "Acciones") { var rec = jget("sala_pal_rec", []).filter(function (y) { return y.h !== x.h; }); rec.unshift({t: x.t, s: x.s, h: x.h, ic: x.ic}); put("sala_pal_rec", JSON.stringify(rec.slice(0, 6))); }
    cierraPaleta(true);
    if (x.fn) { setTimeout(x.fn, 30); return; }
    location.href = x.h;
  }
  function creaPaleta() {
    var d = document.createElement("div"); d.className = "cp"; d.id = "cp"; d.hidden = true;
    d.innerHTML = '<div class="cp-box" role="dialog" aria-modal="true" aria-label="Buscar en la Sala de Situación"><div class="cp-in">' + ic("search") +
      '<input id="cpi" type="text" role="combobox" aria-expanded="true" aria-controls="cpl" aria-autocomplete="list" placeholder="Buscar un tipo de evento, un lugar, un informe o un dato…" autocomplete="off" spellcheck="false"><kbd>Esc</kbd></div>' +
      '<ul class="cp-l" id="cpl" role="listbox" aria-label="Resultados"></ul><div class="cp-f"><span><kbd>↑</kbd><kbd>↓</kbd> moverse</span><span><kbd>Enter</kbd> abrir</span><span><kbd>Esc</kbd> cerrar</span><span class="cp-h">Prueba: sismo · dengue · El Alto · descargar</span></div></div>';
    document.body.appendChild(d);
    CP.el = d; CP.inp = d.querySelector("#cpi"); CP.ul = d.querySelector("#cpl");
    d.addEventListener("mousedown", function (e) { if (e.target === d) cierraPaleta(); });
    CP.inp.addEventListener("input", function () { CP.sel = 0; pintaPaleta(); });
    CP.ul.addEventListener("click", function (e) { var a = e.target.closest(".cp-r"); if (!a) return; e.preventDefault(); elige(+a.dataset.i); });
    CP.ul.addEventListener("mousemove", function (e) { var a = e.target.closest(".cp-r"); if (a && +a.dataset.i !== CP.sel) marcaPaleta(+a.dataset.i); });
    d.addEventListener("keydown", function (e) {
      if (e.key === "Escape") { e.preventDefault(); cierraPaleta(); }
      else if (e.key === "ArrowDown") { e.preventDefault(); marcaPaleta(CP.sel + 1); }
      else if (e.key === "ArrowUp") { e.preventDefault(); marcaPaleta(CP.sel - 1); }
      else if (e.key === "Enter") { e.preventDefault(); elige(CP.sel); }
      else if (e.key === "Tab") { e.preventDefault(); CP.inp.focus(); }
    });
  }
  function abrePaleta(texto) {
    if (!CP.el) creaPaleta();
    CP.prev = document.activeElement; CP.el.hidden = false; document.documentElement.classList.add("cp-abierto");
    [].forEach.call(document.querySelectorAll(".hdr .nx-g.open"), function (g) { g.classList.remove("open"); });
    CP.inp.value = texto || ""; CP.sel = 0; pintaPaleta(); CP.inp.focus();
    territorios().then(function () { if (!CP.el.hidden) pintaPaleta(); });
  }
  function cierraPaleta(sinFoco) {
    if (!CP.el || CP.el.hidden) return; CP.el.hidden = true; document.documentElement.classList.remove("cp-abierto");
    if (!sinFoco && CP.prev && CP.prev.focus) try { CP.prev.focus(); } catch (e) {}
  }

  /* ---------- arranque (lo llama S2.header una vez pintado el encabezado) ---------- */
  var GLOBAL = false;
  function init() {
    recordaTer(); pintaRecientes(); iniciaBuscadorMenu();
    var b = document.getElementById("btnBuscar"); if (b) b.addEventListener("click", function () { abrePaleta(); });
    if (GLOBAL) return; GLOBAL = true;   /* lo que sigue es del documento, no del encabezado: se registra una sola vez */
    document.addEventListener("keydown", function (e) {
      var ed = e.target && (e.target.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName));
      if ((e.key === "k" || e.key === "K") && (e.ctrlKey || e.metaKey) && !e.shiftKey && !e.altKey) { e.preventDefault(); CP.el && !CP.el.hidden ? cierraPaleta() : abrePaleta(); }
      else if (e.key === "/" && !ed && !e.ctrlKey && !e.metaKey && !e.altKey) { e.preventDefault(); abrePaleta(); }
    });
    window.addEventListener("hashchange", refrescar);
  }

  window.NAVUI = {NAV: NAV, contexto: contexto, migas: migas, html: html, botonBuscar: botonBuscar, datos: datos, init: init, refrescar: refrescar, abrir: abrePaleta, cerrar: cierraPaleta, norm: norm};
})();
