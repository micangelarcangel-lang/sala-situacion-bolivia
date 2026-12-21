/* Triangulación: dónde coinciden hoy FAMILIAS de fuentes independientes (oficial nacional, satélite, internacional, modelo, prensa: las de SALA.TRI)
   y qué verificar primero. Una sola función: PRIORIZAR (una cola de municipios ordenada por cuántas familias señalan el mismo peligro).
   No es un resumen del día (eso es el Parte de situación) ni un mapa de capas (eso es el Mapa en vivo): el mapa de esta página solo ubica.
   Todo se calcula en el navegador con los archivos reales del repositorio. Si no hay dato, se dice "sin señal" o "sin fuente conectada". */
var TRIPAG = (function () {
  var S = SALA, X = S2, A, T, DIA = 864e5, AHORA = Date.now(), HOY = S.diaKey(AHORA), map = null, sel = null, TODOS = false, SG = {}, R = {}, LISTA = [], LAB = [], NO = {};
  var FAM = [
    {k: "ofi", n: "Oficial nacional", s: "Oficial", i: "shield", d: "SENAMHI, San Calixto (sismos M ≥ 4,0) y Min. Salud", c: "#4c8dff"},
    {k: "sat", n: "Satélite", s: "Satélite", i: "radar", d: "NASA FIRMS: focos de calor (últimos 3 días)", c: "#ff8a3d"},
    {k: "int", n: "Internacional", s: "Internac.", i: "globe", d: "USGS, GDACS y NASA EONET (7 días)", c: "#a67cff"},
    {k: "mod", n: "Modelo", s: "Modelo", i: "cube", d: "GloFAS: ríos sobre el umbral alto P90", c: "#19b8a6"},
    {k: "pre", n: "Prensa", s: "Prensa", i: "news", d: "Notas con ubicación (7 días)", c: "#8d98ab"}
  ];
  var FC = {}; FAM.forEach(function (f) { FC[f.k] = f; });
  var TIPOS = [["geológica", "Geológica"], ["meteorológica", "Meteorológica"], ["hidrológica", "Hidrológica"], ["climatológica", "Climatológica"], ["biológica", "Biológica"], ["tecnológica", "Tecnológica"], ["antropogénica", "Antropogénica"], ["otra", "Sin clasificar"]];
  var CV = ["#8d98ab", "#f5b700", "#f26a1b", "#d7263d", "#a3004d"], CVT = ["Sin señal", "1 familia", "2 familias", "3 familias", "4+ familias"];
  function esc(s) { return S.esc(s == null ? "" : String(s)); }
  function $(i) { return document.getElementById(i); }
  function fmt(n, d) { return A.fmt(n, d); }
  function cv(n) { return CV[Math.min(n, 4)]; }
  function fechaC(s) { return s ? new Date(s + "T12:00:00").toLocaleDateString("es-BO", {day: "2-digit", month: "short"}) : "—"; }
  function ms(iso) { var t = Date.parse(iso); return isNaN(t) ? null : t; }
  function osc() { return document.documentElement.getAttribute("data-theme") === "dark"; }

  /* ---------- señales por municipio ---------- */
  function vacio() { return {ofi: [], sis: [], sat: 0, int: [], mod: [], pre: []}; }
  function calcular() {
    var D = T.D, idx = {}; SG = {}; LISTA = []; NO = {sinUbicar: [], proximos: 0, vigentes: 0, maxNiv: -1};
    T.lista.forEach(function (m) { idx[m.n + " (" + m.d + ")"] = m; SG[m.k] = vacio(); });
    /* institucional: avisos SENAMHI vigentes hoy (inicio <= hoy <= fin) con municipios ubicados */
    T.avisos.forEach(function (a) {
      if (a.inicio > HOY) { NO.proximos++; return; }
      NO.vigentes++; NO.maxNiv = Math.max(NO.maxNiv, a.nivel_num != null ? a.nivel_num : -1);
      var mm = (a.municipios || []).map(function (z) { return idx[z]; }).filter(Boolean);
      if (!mm.length) NO.sinUbicar.push(a);
      mm.forEach(function (m) { SG[m.k].ofi.push(a); });
    });
    /* oficial nacional (Observatorio San Calixto): sismos M>=4,0 en 7 días (criterio de alerta del CCES) */
    var sis = ((D.sismos_oficiales || {}).sismos) || [];
    NO.sismos = sis.filter(function (s) { var t = ms(String(s.fecha_local).replace(" ", "T") + "-04:00"); s._t = t; return t && t >= AHORA - 7 * DIA && s.mag >= 4; });
    NO.sismos.forEach(function (s) { var m = T.donde(+s.lat, +s.lon); if (m) SG[m.k].sis.push(s); });
    /* satélite: focos de calor de los últimos 3 días */
    var d0 = S.diaKey(AHORA - 2 * DIA); NO.focos3 = 0; NO.focosDep = {};
    T.focos.forEach(function (p) { if (p[3] < d0) return; NO.focos3++; NO.focosDep[p[4]] = (NO.focosDep[p[4]] || 0) + 1; var m = T.M[p[4] + "|" + p[5]] || T.donde(p[0], p[1]); if (m) SG[m.k].sat++; });
    /* internacional: USGS, GDACS y NASA EONET con ubicación, últimos 7 días */
    NO.int7 = 0; NO.intSinPunto = 0;
    D.ev.forEach(function (e) {
      if (S.TRI.familia(e.origen) !== "Internacional" || e.ts < AHORA - 7 * DIA) return; NO.int7++;
      if (e.lat == null || e.lon == null) { NO.intSinPunto++; return; }
      var m = T.donde(+e.lat, +e.lon); if (m) SG[m.k].int.push(e);
    });
    /* modelo: ríos con caudal previsto sobre P90 (nivel >= 2) */
    var pts = ((D.caudales || {}).puntos) || []; NO.rios = pts; NO.riosAltos = pts.filter(function (p) { return (p.nivel || 0) >= 2; });
    NO.riosAltos.forEach(function (p) { var m = T.donde(+p.lat, +p.lon); p._m = m; if (m) SG[m.k].mod.push(p); });
    /* prensa: notas de 7 días con coordenadas (las que solo traen departamento no se pueden poner en un municipio) */
    NO.prensa7 = 0; NO.prensaSinPunto = 0;
    D.ev.forEach(function (e) {
      if (e.origen !== "prensa" || e.ts < AHORA - 7 * DIA) return; NO.prensa7++;
      if (e.lat == null || e.lon == null) { NO.prensaSinPunto++; return; }
      var m = T.donde(+e.lat, +e.lon); if (m) SG[m.k].pre.push(e);
    });
    var RI = A.indices(T);
    T.lista.forEach(function (m) {
      var s = SG[m.k], por = {};
      function suma(c, f) { if (c === "otra" || !c) return; (por[c] = por[c] || {})[f] = 1; }
      s.ofi.forEach(function (a) { suma(catAviso(a), "ofi"); }); s.sis.forEach(function () { suma("geológica", "ofi"); }); s.int.forEach(function (e) { suma(e.categoria, "int"); });
      if (s.sat > 0) suma("climatológica", "sat"); s.mod.forEach(function () { suma("hidrológica", "mod"); }); s.pre.forEach(function (e) { suma(e.categoria, "pre"); });
      var best = null; Object.keys(por).forEach(function (c) { var n = Object.keys(por[c]).length; if (!best || n > best.n) best = {c: c, n: n, f: Object.keys(por[c])}; });
      var hay = []; if (s.ofi.length || s.sis.length) hay.push("ofi"); if (s.sat > 0) hay.push("sat"); if (s.int.length) hay.push("int"); if (s.mod.length) hay.push("mod"); if (s.pre.length) hay.push("pre");
      var sev = Math.max(-1, s.ofi.reduce(function (a, x) { return Math.max(a, x.nivel_num != null ? x.nivel_num : 0); }, -1), s.mod.reduce(function (a, p) { return Math.max(a, p.nivel || 0); }, -1));
      var o = {m: m, f: best ? best.f : [], n: best ? best.n : (hay.length ? 1 : 0), cat: best ? best.c : null, hay: hay, por: por, sev: sev, R: (RI[m.k] || {}).R, ri: RI[m.k]}; R[m.k] = o; if (o.n) LISTA.push(o);
    });
    LISTA.sort(function (a, b) { return b.n - a.n || b.sev - a.sev || (b.R || 0) - (a.R || 0); });
  }
  function catAviso(a) { var t = a.tipo || ((/HIDROL/i.test(a.titulo || "") ? "hidrológica" : /METEOR/i.test(a.titulo || "") ? "meteorológica" : /GEOL/i.test(a.titulo || "") ? "geológica" : "")); return t; }

  /* ---------- HTML ---------- */
  function actual(iso) { var t = typeof iso === "number" ? iso : ms(iso); return t ? X.ago(t) : "sin dato"; }
  function html() {
    var D = T.D, h = "";
    h += '<div class="cm-top"><div class="cm-parte" id="cmP"></div></div>';
    h += '<div class="cm-fam" id="cmF" role="list" aria-label="Las cinco familias de fuentes independientes y lo que dice cada una hoy"></div>';
    h += '<div class="cm-main"><div class="cm-box cm-q"><h2>Dónde coinciden las fuentes</h2><div class="cap" id="cmCap"></div><div class="cm-lg" id="cmLg"></div><div class="cm-rh" id="cmRh" aria-hidden="true"></div><ol class="cm-rk" id="cmRk"></ol><div class="cm-mas" id="cmMas"></div></div>';
    h += '<div class="cm-side"><div class="cm-box"><div class="cm-lh"><h2>Dónde está</h2><button class="btn s" id="cmBol" type="button" data-tip="Volver a la vista de todo el país">Ver toda Bolivia</button></div><div class="cm-mw"><div class="cm-map" id="cmMap"></div><div class="cm-lab" id="cmLab"></div></div><div class="cm-leg" id="cmLeg"></div></div>';
    h += '<div class="cm-box cm-fi" id="cmFi"><div style="color:var(--mut);font-size:13px">Toque un municipio de la lista o del mapa para ver qué dice cada fuente.</div></div></div></div>';
    h += '<section class="cm-mx"><h2>Matriz de evidencia por tipo de evento <span style="font-weight:500;font-size:13px;color:var(--mut)">· últimos 7 días</span></h2><div class="cap">Cuántos hechos distintos aporta cada familia de fuentes. Una trama rayada significa que el sistema no tiene ninguna fuente conectada de esa familia para ese tipo: es un punto ciego.</div><div id="cmM"></div></section>';
    h += '<div class="cm-nota"><b>Cómo se lee.</b> «Convergencia» cuenta cuántas familias de fuentes independientes señalan el <b>mismo tipo de peligro</b> en el mismo municipio (por ejemplo, satélite y prensa sobre incendios); un aviso meteorológico y un accidente de tránsito no se refuerzan entre sí. No es una probabilidad ni un nivel de riesgo, y no es el nivel Alta/Media/Baja de cada hecho (que además cuenta cada medio de prensa independiente): aquí solo se cuentan familias. Una sola familia = por confirmar; dos o más = coinciden. Los focos de calor incluyen quemas agrícolas. Las notas de prensa sin coordenadas no se pueden poner en un municipio y por eso no cuentan en el mapa. Lectura automática, <b>por validar con el CCES</b>. Datos de cada fuente: ver «Fuentes y estado».</div>';
    return h;
  }
  function parte() {
    var n2 = LISTA.filter(function (o) { return o.n >= 2; }), n1 = LISTA.length - n2.length, top = n2.slice(0, 3);
    var fd = Object.keys(NO.focosDep).sort(function (a, b) { return NO.focosDep[b] - NO.focosDep[a]; })[0], rA = NO.riosAltos;
    var h = '<div class="cm-eye">Triangulación · ' + new Date(AHORA).toLocaleDateString("es-BO", {weekday: "long", day: "numeric", month: "long", timeZone: "America/La_Paz"}) + '</div>';
    h += '<h1><span class="cm-big' + (n2.length ? '' : ' z') + '">' + n2.length + '</span><span>municipio' + (n2.length === 1 ? '' : 's') + ' con coincidencia de 2 o más familias de fuentes</span></h1>';
    var lk = function (o) { return '<a href="#" class="cm-lk" data-k="' + esc(o.m.k) + '"><b>' + esc(o.m.n) + '</b></a> <small>(' + esc(o.m.d) + ', ' + esc(o.cat) + ')</small>'; };
    if (top.length) h += '<div class="cm-ln"><i style="--c:#d7263d"></i><div>Verifique primero: ' + top.map(lk).join('; ') + '. <small>' + n1 + ' municipios más con una sola familia de fuentes: por confirmar.</small></div></div>';
    else h += '<div class="cm-ln"><i style="--c:#f5b700"></i><div><small>' + n1 + ' municipios con una sola familia de fuentes: por confirmar.</small></div></div>';
    $("cmP").innerHTML = h;
    [].forEach.call($("cmP").querySelectorAll(".cm-lk"), function (a) { a.onclick = function (e) { e.preventDefault(); elegir(a.dataset.k, true); verMapa(); }; });
    /* las cinco familias son los «testigos» de la triangulación: cada tarjeta dice qué señala hoy y qué tan fresca es */
    function tarde(a, b) { return (ms(a) || 0) >= (ms(b) || 0) ? a : b; }
    var fu = {ofi: tarde((T.D.senamhi_alertas || {}).actualizado, (T.D.sismos_oficiales || {}).actualizado), sat: (T.D.focos_detectados || {}).actualizado, int: (T.D.eventos_unificados || {}).generado, mod: (T.D.caudales || {}).actualizado, pre: (T.D.eventos_unificados || {}).generado};
    var sg = {
      ofi: [NO.vigentes + ' <small>aviso' + (NO.vigentes === 1 ? '' : 's') + '</small> · ' + NO.sismos.length + ' <small>sismo' + (NO.sismos.length === 1 ? '' : 's') + ' M≥4</small>', NO.sinUbicar.length ? NO.sinUbicar.length + ' aviso' + (NO.sinUbicar.length === 1 ? ' sin zona ubicada' : 's sin zona ubicada') + ': no entra' + (NO.sinUbicar.length === 1 ? '' : 'n') + ' en el mapa' : ''],
      sat: [fmt(NO.focos3) + ' <small>focos de calor (3 d)</small>', fd ? 'la mayoría en ' + esc(fd) : ''],
      int: [fmt(NO.int7) + ' <small>eventos (7 d)</small>', NO.intSinPunto ? NO.intSinPunto + ' sin ubicación: no entran en el mapa' : ''],
      mod: [rA.length + '/' + NO.rios.length + ' <small>ríos sobre el umbral P90</small>', rA.length ? rA.map(function (p) { return esc(p.rio); }).join(', ') : ''],
      pre: [fmt(NO.prensa7) + ' <small>notas (7 d)</small>', NO.prensaSinPunto ? fmt(NO.prensaSinPunto) + ' sin coordenadas: no entran en el mapa' : '']
    };
    $("cmF").innerHTML = FAM.map(function (f) { return '<div class="cm-f" role="listitem" style="--c:' + f.c + '"><div class="cm-fh"><i class="cm-k co">' + X.ic(f.i) + '</i><b>' + f.n + '</b></div><strong>' + sg[f.k][0] + '</strong><span>' + f.d + (sg[f.k][1] ? ' · ' + sg[f.k][1] : '') + '</span><em>' + actual(fu[f.k]) + '</em></div>'; }).join("");
  }
  /* en pantallas angostas el mapa queda debajo de la lista: al elegir algo se lleva la vista hasta él, para que el cambio se vea */
  function verMapa() { var m = $("cmMap"); if (m && m.scrollIntoView) m.scrollIntoView({block: "center", behavior: "smooth"}); }
  /* estado de una familia en un municipio: 2 = coincide con otra en el mismo peligro, 1 = señal aislada (por confirmar), 0 = sin señal */
  function estado(o, k) { if (o.hay.indexOf(k) < 0) return 0; return o.n >= 2 && o.f.indexOf(k) >= 0 ? 2 : 1; }
  function chip(o, f) {
    var e = estado(o, f.k), tx = e === 2 ? "coincide en " + o.cat : e === 1 ? (o.n >= 2 ? "señala otro tema" : "señal aislada: por confirmar") : "sin señal";
    return '<i class="cm-k ' + ["off", "se", "co"][e] + '" style="--c:' + f.c + '" role="img" aria-label="' + f.n + ': ' + tx + '" title="' + f.n + ': ' + tx + '">' + X.ic(f.i) + '</i>';
  }
  function chips(o) { return '<span class="cm-ks">' + FAM.map(function (f) { return chip(o, f); }).join("") + '</span>'; }
  function cabecera() {
    $("cmRh").innerHTML = '<span></span><span>Municipio</span>' + FAM.map(function (f) { return '<span class="cm-fc" style="--c:' + f.c + '" title="' + f.n + ': ' + f.d + '">' + X.ic(f.i) + '<em>' + f.s + '</em></span>'; }).join("") + '<span class="cm-fc" title="Cuántas familias coinciden en el mismo peligro"><em>Coinc.</em></span>';
    $("cmLg").innerHTML = FAM.map(function (f) { return '<span style="--c:' + f.c + '" title="' + f.d + '"><i class="cm-k co">' + X.ic(f.i) + '</i>' + f.s + '</span>'; }).join("");
  }
  function lista() {
    var n2 = LISTA.filter(function (o) { return o.n >= 2; }).length, L = TODOS ? LISTA : LISTA.slice(0, Math.max(10, Math.min(n2, 20))), resto = LISTA.length - L.length;
    $("cmCap").innerHTML = n2 + ' con 2 o más familias · ' + (LISTA.length - n2) + ' con una. Verifique de arriba hacia abajo: familias que coinciden, gravedad del aviso o río, riesgo base. <span class="cm-key"><i class="cm-sw"></i> lleno: coincide en el mismo peligro</span><span class="cm-key"><i class="cm-sw se"></i> contorno: señal aislada, por confirmar</span><span class="cm-key"><i class="cm-sw off"></i> vacío: sin señal</span>';
    $("cmRk").innerHTML = L.length ? L.map(function (o, i) { return '<li data-k="' + esc(o.m.k) + '"' + (o.m.k === sel ? ' class="on"' : '') + ' tabindex="0"><span class="n">' + (i + 1) + '</span><span class="t"><b>' + esc(o.m.n) + '</b><small>' + esc(o.m.d) + ' · ' + (o.n >= 2 ? esc(o.cat) : 'una familia') + '</small></span>' + chips(o) + '<span class="cm-cv" style="--c:' + cv(o.n) + (o.n === 1 ? ';color:#1b1400' : '') + '" title="' + o.n + (o.n === 1 ? ' familia' : ' familias') + '">' + o.n + '</span></li>'; }).join("") : '<li style="grid-template-columns:1fr;cursor:default"><span style="color:var(--mut);font-size:13px">Hoy ningún municipio tiene señal de ninguna fuente.</span></li>';
    $("cmMas").innerHTML = resto > 0 ? '<button class="btn s" id="cmMasB" type="button">Mostrar los ' + resto + ' restantes (una sola familia)</button>' : (TODOS && LISTA.length > 10 ? '<button class="btn s" id="cmMasB" type="button">Mostrar solo los primeros</button>' : "");
    if ($("cmMasB")) $("cmMasB").onclick = function () { TODOS = !TODOS; lista(); };
    function ir(k) { elegir(k, true); if (window.matchMedia && matchMedia("(max-width:1100px)").matches) verMapa(); }
    [].forEach.call(document.querySelectorAll("#cmRk li[data-k]"), function (li) { li.onclick = function () { ir(li.dataset.k); }; li.onkeydown = function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); ir(li.dataset.k); } }; });
  }
  function ficha() {
    var o = sel && R[sel], box = $("cmFi"); if (!o) { box.innerHTML = '<div style="color:var(--mut);font-size:13px">Toque un municipio del mapa o de la lista para ver qué dice cada fuente.</div>'; return; }
    var s = SG[o.m.k], h = '<h3>' + esc(o.m.n) + ' <small>' + esc(o.m.d) + '</small></h3><div style="margin-top:4px;font-size:12.5px"><span class="cm-cv" style="--c:' + cv(o.n) + '">' + o.n + ' ' + (o.n === 1 ? 'familia' : 'familias') + '</span> &nbsp;riesgo base: <b>' + (o.ri ? esc(o.ri.niv[1]) + ' (' + fmt(o.R, 1) + ')' : 'sin dato') + '</b> <small style="color:var(--mut)">· relativo entre municipios</small></div>' + (o.n >= 2 ? '<div style="margin-top:6px;font-size:12.8px"><b>Coinciden en ' + esc(o.cat) + ':</b> ' + o.f.map(function (k) { return FC[k].n.toLowerCase(); }).join(' + ') + '.</div>' : (o.n === 1 ? '<div style="margin-top:6px;font-size:12.8px;color:var(--mut)">Ningún tipo de peligro tiene dos familias de fuentes aquí: por confirmar.</div>' : ''));
    h += tend(o.m.k);
    function fila(k, ok, tx) { return '<div class="cm-fr' + (ok ? '' : ' no') + '" style="--c:' + FC[k].c + '"><i class="cm-k ' + ["off", "se", "co"][estado(o, k)] + '">' + X.ic(FC[k].i) + '</i><div><b>' + FC[k].n + ':</b> ' + tx + '</div></div>'; }
    var tAv = s.ofi.map(function (a) { return '<a href="' + esc(a.url || a.pdf) + '" target="_blank" rel="noopener">' + esc((a.nivel || "").toLowerCase()) + ' · ' + esc(a.fenomeno || a.titulo) + '</a> (hasta ' + fechaC(a.fin) + ')'; }),
      tSi = s.sis.map(function (q) { return 'sismo M ' + String(q.mag).replace(".", ",") + ', ' + esc(q.fecha_local.slice(5, 10).split("-").reverse().join("/")) + ', prof. ' + fmt(q.prof_km) + ' km (San Calixto)'; });
    h += fila("ofi", tAv.length + tSi.length, tAv.length + tSi.length ? tAv.concat(tSi).join("; ") : 'sin aviso vigente ni sismo M≥4 en 7 días');
    h += fila("sat", s.sat > 0, s.sat > 0 ? fmt(s.sat) + ' focos de calor en 3 días' : 'sin focos en 3 días');
    h += fila("int", s.int.length, s.int.length ? s.int.slice().sort(function (a, b) { return b.ts - a.ts; }).slice(0, 3).map(function (e) { var t = esc(e.titulo.length > 90 ? e.titulo.slice(0, 88) + "…" : e.titulo); return (e.url ? '<a href="' + esc(e.url) + '" target="_blank" rel="noopener">' + t + '</a>' : t) + ' (' + esc(e.fuente || "") + ')'; }).join("; ") : 'sin reporte internacional en 7 días');
    h += fila("mod", s.mod.length, s.mod.length ? s.mod.map(function (p) { return esc(p.rio) + ' (' + esc(p.nombre) + '): ' + Math.round((p.ratio_p90_max_10d || 0) * 100) + ' % del P90' + ', máx. 10 d ' + fmt(p.caudal_max_10d) + ' m³/s'; }).join("; ") : 'sin río sobre P90 en este municipio');
    h += fila("pre", s.pre.length, s.pre.length ? s.pre.slice().sort(function (a, b) { return ((b.categoria === o.cat) - (a.categoria === o.cat)) || b.ts - a.ts; }).slice(0, 3).map(function (e) { var ok = o.n >= 2 && e.categoria === o.cat; return '<a href="' + esc(e.url) + '" target="_blank" rel="noopener">' + esc(e.titulo.length > 90 ? e.titulo.slice(0, 88) + "…" : e.titulo) + '</a> <small>(' + esc(e.fuente) + ' · ' + (ok ? '<b>corrobora: ' + esc(e.categoria) + '</b>' : 'otro tema: ' + esc(e.categoria)) + ')</small>'; }).join("<br>") + (s.pre.length > 3 ? '<br><small>y ' + (s.pre.length - 3) + ' más</small>' : '') : 'sin notas con ubicación en 7 días');
    h += '<div class="cm-act"><a class="btn p s" href="municipio.html?d=' + encodeURIComponent(o.m.d) + '&m=' + encodeURIComponent(o.m.n) + '">Ficha completa</a><a class="btn s" href="reporte.html?dep=' + encodeURIComponent(o.m.d) + '&mun=' + encodeURIComponent(o.m.n) + '">Reporte</a></div>';
    box.innerHTML = h;
  }
  /* Tendencia del riesgo diario (docs/riesgo_historial.json, lo escribe riesgo.yml). Con menos de 2 días no se inventa una tendencia. */
  var HIST = null;
  function tend(k) {
    var f = HIST && HIST.fechas, v = HIST && HIST.municipios && HIST.municipios[k];
    if (!f || !v) return "";
    var pts = []; f.forEach(function (d, i) { if (v[i] != null) pts.push([d, v[i]]); });
    var fd = function (d) { return d.slice(8) + "/" + d.slice(5, 7); };
    if (pts.length < 2) return '<div style="margin-top:6px;font-size:12px;color:var(--mut)">Tendencia del riesgo: la serie diaria comenzó el ' + (f[0] ? fd(f[0]) : "—") + '; se mostrará con 2 días o más.</div>';
    var u = pts[pts.length - 1], ref = pts[0], lim = Date.parse(u[0]) - 7 * DIA;
    pts.forEach(function (q) { if (Date.parse(q[0]) <= lim) ref = q; });
    var dl = u[1] - ref[1], dd = Math.round((Date.parse(u[0]) - Date.parse(ref[0])) / DIA), W = 120, H = 28, mn = Math.min.apply(null, pts.map(function (q) { return q[1]; })), mx = Math.max.apply(null, pts.map(function (q) { return q[1]; })), rg = (mx - mn) || 1;
    var d = pts.map(function (q, i) { return (i / (pts.length - 1) * (W - 6) + 3).toFixed(1) + "," + (H - 4 - (q[1] - mn) / rg * (H - 8)).toFixed(1); }).join(" ");
    var col = Math.abs(dl) < .2 ? "var(--mut)" : dl > 0 ? "#d7263d" : "#2e9e5b";
    return '<div style="margin-top:6px;display:flex;gap:10px;align-items:center;font-size:12.3px"><svg width="' + W + '" height="' + H + '" viewBox="0 0 ' + W + ' ' + H + '" aria-label="Riesgo diario"><polyline points="' + d + '" fill="none" stroke="' + col + '" stroke-width="2" stroke-linejoin="round"/></svg><span>Riesgo diario ' + (Math.abs(dl) < .2 ? 'estable' : (dl > 0 ? '<b style="color:' + col + '">↑ sube ' : '<b style="color:' + col + '">↓ baja ') + fmt(Math.abs(dl), 1) + '</b>') + ' <small style="color:var(--mut)">en ' + dd + ' d</small></span></div>';
  }
  function tablaMatriz() { EVI.tabla($("cmM"), T.D); }

  /* ---------- mapa: sin mosaicos de calles (tapaban los colores); solo tierra, límites continuos y el color de la convergencia ---------- */
  function paleta() { return osc() ? {bg: "#080d16", tierra: "#172131", lm: "#c4b8f0", ld: "#efeaff", lp: "#f3efff", ph: "rgba(5,10,20,.8)", n1: .45} : {bg: "#dde5ef", tierra: "#fbfcfe", lm: "#3b2d6b", ld: "#1d1440", lp: "#241a47", ph: "rgba(255,255,255,.85)", n1: .6}; }
  function colorFeat(o) { return o.n === 1 ? "#7c97c4" : o.n ? cv(o.n) : "rgba(0,0,0,0)"; }
  function geoMun() { var K = paleta(); return {type: "FeatureCollection", features: T.lista.map(function (m) { var o = R[m.k]; return {type: "Feature", properties: {k: m.k, c: colorFeat(o), o: o.n >= 2 ? .92 : o.n === 1 ? K.n1 : 0, s: m.k === sel ? 1 : 0}, geometry: m.f.geometry}; })}; }
  function leyenda() {
    $("cmLeg").innerHTML = [0, 1, 2, 3, 4].map(function (n) { return '<span><i style="background:' + (n === 1 ? "#7c97c4" : n ? CV[n] : "transparent") + ';opacity:' + (n === 1 ? .6 : 1) + '"></i>' + (n === 0 ? 'Sin señal' : n === 1 ? '1 familia (tenue: por confirmar)' : CVT[n] + ' sobre el mismo peligro') + '</span>'; }).join("");
  }
  function crearMapa() {
    var K = paleta(), zz = function (a, b, c) { return ["interpolate", ["linear"], ["zoom"], 3, a, 7, b, 11, c]; };
    map = new maplibregl.Map({container: "cmMap", style: {version: 8, sources: {}, layers: [{id: "bg", type: "background", paint: {"background-color": K.bg}}]}, bounds: [[-69.8, -22.9], [-57.4, -9.6]], fitBoundsOptions: {padding: 6}, attributionControl: false, dragRotate: false, pitchWithRotate: false});
    map.touchZoomRotate.disableRotation();
    map.addControl(new maplibregl.NavigationControl({showCompass: false}), "top-right"); map.addControl(new maplibregl.ScaleControl({unit: "metric"}), "bottom-right");
    var pop = new maplibregl.Popup({closeButton: false, closeOnClick: false, offset: 8});
    map.on("load", function () {
      map.addSource("mun", {type: "geojson", data: geoMun()}); map.addSource("dep", {type: "geojson", data: T.D.geoDep});
      map.addLayer({id: "tierra", type: "fill", source: "mun", paint: {"fill-color": K.tierra}});
      map.addLayer({id: "mun-f", type: "fill", source: "mun", paint: {"fill-color": ["get", "c"], "fill-opacity": ["get", "o"]}});
      map.addLayer({id: "mun-l", type: "line", source: "mun", paint: {"line-color": K.lm, "line-width": zz(.5, .8, 1.2), "line-opacity": zz(.32, .62, .88)}});
      map.addLayer({id: "dep-l", type: "line", source: "dep", layout: {"line-join": "round"}, paint: {"line-color": K.ld, "line-width": zz(1.1, 1.7, 2.4), "line-opacity": .92}});
      if (T.D.geoPais) {
        map.addSource("pais", {type: "geojson", data: T.D.geoPais}); var lay = {"line-cap": "round", "line-join": "round"};
        map.addLayer({id: "pais-h", type: "line", source: "pais", layout: lay, paint: {"line-color": K.ph, "line-width": zz(3.2, 5, 8)}});
        map.addLayer({id: "pais-l", type: "line", source: "pais", layout: lay, paint: {"line-color": K.lp, "line-width": zz(1.4, 2.4, 4)}});
      }
      map.addLayer({id: "sel-l", type: "line", source: "mun", filter: ["==", ["get", "s"], 1], paint: {"line-color": "#ffffff", "line-width": 3.2}});
      map.addLayer({id: "sel-l2", type: "line", source: "mun", filter: ["==", ["get", "s"], 1], paint: {"line-color": "#0b4f94", "line-width": 1.3}});
      map.on("mousemove", "mun-f", function (e) { var o = R[e.features[0].properties.k]; if (!o) return; map.getCanvas().style.cursor = "pointer"; pop.setLngLat(e.lngLat).setHTML('<div class="pop"><b style="margin:0">' + esc(o.m.n) + '</b> · ' + esc(o.m.d) + '<br>' + (o.n >= 2 ? 'coinciden ' + o.n + ' familias de fuentes en ' + esc(o.cat) : o.n === 1 ? 'una familia de fuentes (por confirmar)' : 'sin señal hoy') + '</div>').addTo(map); });
      map.on("mouseleave", "mun-f", function () { map.getCanvas().style.cursor = ""; pop.remove(); });
      map.on("click", "mun-f", function (e) { elegir(e.features[0].properties.k, false); });
      map.on("move", rotular); rotular();
    });
  }
  /* marcadores con pulso sobre los municipios donde coinciden ≥ 2 familias (y el elegido), con su nombre si cabe; se crean una vez y solo se mueven, para que el pulso no se reinicie al desplazar el mapa */
  var PIN = {};
  function rotular() {
    if (!map) return;
    var e = $("cmLab"), W = e.clientWidth, H = e.clientHeight, L = LISTA.filter(function (o) { return o.n >= 2; }).slice(0, 8).map(function (o) { return o.m.k; }), ocu = [], vivos = {}, ps = {};
    if (sel) { var q = L.indexOf(sel); if (q >= 0) L.splice(q, 1); L.unshift(sel); }
    /* primero los puntos (ocupan lugar), luego los nombres por prioridad: a la derecha, a la izquierda, debajo o encima, el primero que no tape otro ni se salga del mapa */
    L.forEach(function (k) { var p = map.project(A.cenPoly(R[k].m.f.geometry)); ps[k] = p; if (p.x > -12 && p.y > -12 && p.x < W + 12 && p.y < H + 12) ocu.push([p.x - 9, p.y - 9, p.x + 9, p.y + 9]); });
    L.forEach(function (k) {
      var o = R[k], m = o.m, p = ps[k], on = k === sel, P = PIN[k], lab = null, w = m.n.length * 6.8 + 18, fuera = p.x < -12 || p.y < -12 || p.x > W + 12 || p.y > H + 12;
      if (!P) { P = PIN[k] = {p: document.createElement("span"), l: document.createElement("span")}; P.l.textContent = m.n; e.appendChild(P.p); e.appendChild(P.l); }
      vivos[k] = 1;
      if (!fuera) [[10, 0, ""], [-14 - w, 0, "l"], [-w / 2, 22, "c"], [-w / 2, -22, "c"]].some(function (c) {
        var x0 = p.x + c[0], y0 = p.y + c[1], caja = [x0, y0 - 12, x0 + w, y0 + 12];
        if (caja[0] < 0 || caja[2] > W || caja[1] < 0 || caja[3] > H) return false;
        if (ocu.some(function (b) { return caja[0] < b[2] && caja[2] > b[0] && caja[1] < b[3] && caja[3] > b[1]; })) return false;
        lab = {caja: caja, cl: c[2], dy: c[1]}; return true;
      });
      if (lab) ocu.push(lab.caja);
      P.p.className = "cm-pin" + (on ? " sel" : ""); P.p.style.cssText = "left:" + p.x.toFixed(1) + "px;top:" + p.y.toFixed(1) + "px;--c:" + cv(o.n) + (fuera ? ";display:none" : "");
      P.l.className = "cm-lb" + (on ? " sel" : "") + (lab && lab.cl ? " " + lab.cl : ""); P.l.style.cssText = "left:" + p.x.toFixed(1) + "px;top:" + (p.y + (lab ? lab.dy : 0)).toFixed(1) + "px" + (lab ? "" : ";display:none");
    });
    Object.keys(PIN).forEach(function (k) { if (!vivos[k]) { PIN[k].p.remove(); PIN[k].l.remove(); delete PIN[k]; } });
  }
  function refrescar() { if (!map || !map.getSource("mun")) return; map.getSource("mun").setData(geoMun()); leyenda(); rotular(); }
  function elegir(k, vuela) {
    sel = k; ficha(); [].forEach.call(document.querySelectorAll("#cmRk li"), function (li) { li.classList.toggle("on", li.dataset.k === k); });
    if (map && vuela && R[k]) { var b = R[k].m.bb; map.fitBounds([[b[0], b[1]], [b[2], b[3]]], {padding: 70, maxZoom: 7.2, duration: 700}); }
    refrescar();
  }
  function iniciar() {
    TERR.cargar().then(function (t) {
      T = t;
      return fetch("riesgo_historial.json?t=" + Date.now()).then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; }).then(function (h) { HIST = h; });
    }).then(function () {
      A = TERR.api; A.estilos(); X.header("triangulacion.html"); document.title = "Triangulación — Sala de Situación Bolivia";
      X.live(T.D.eventos_unificados && T.D.eventos_unificados.generado); calcular(); $("app").innerHTML = html(); parte(); cabecera(); lista(); tablaMatriz(); leyenda(); crearMapa();
      $("cmBol").onclick = function () { sel = null; ficha(); lista(); map.fitBounds([[-69.8, -22.9], [-57.4, -9.6]], {padding: 6, duration: 600}); refrescar(); };
    });
  }
  return {iniciar: iniciar};
})();
