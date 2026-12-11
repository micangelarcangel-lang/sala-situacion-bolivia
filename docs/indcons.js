/* Sala de Situación Bolivia — constructor de indicadores (CONS)
   El catálogo de indicadores no puede cubrirlo todo: aquí cada persona arma el suyo cruzando las variables que le interesan.
   Método (el mismo de «Mi índice» del Mapa de territorios, aquí visto en gráficas):
     1. cada variable se convierte a una escala 0–1 entre los municipios del ámbito elegido (percentil, mín–máx o mín–máx robusto);
     2. si la variable debe REDUCIR el indicador (p. ej. alfabetismo en una vulnerabilidad), se invierte;
     3. se combinan con pesos (promedio ponderado, media geométrica o máximo) y se expresa de 0 a 10;
     4. un municipio sin al menos el 60 % del peso con dato queda «sin dato suficiente»: no se imputa nada.
   Es un indicador RELATIVO entre municipios (no una probabilidad) y el cruce de dos variables es un análisis ecológico: describe territorios, no personas. */
var CONS = (function () {
  "use strict";
  var S = SALA, A = TERR.api, fmt = A.fmt, esc = S.esc, NIV = A.NIVR, C5 = ["#2e9e5b", "#8bc34a", "#f5b700", "#f26a1b", "#d7263d"], MAXV = 8;
  var INE = "INE, Censo 2024", DI = "DesInventar Sendai (UNDRR/PNUD), Bolivia", SIST = "Índice de riesgo del sistema (método INFORM adaptado; por validar con el CCES)";
  var G = {R: "Riesgo del sistema (0–10)", P: "Población y territorio", C: "Condiciones de vida (INE, Censo 2024)", S: "Servicios y capacidad de respuesta", H: "Amenazas históricas (DesInventar, 1970–2015)", N: "Señales actuales"};

  function num(x) { return x != null && !isNaN(x) && isFinite(x); }
  function corto(s, n) { s = String(s); return s.length > n ? s.slice(0, n - 1) + "…" : s; }

  /* ───────── catálogo de variables por municipio ───────── */
  function catalogo(T) {
    if (T._cons) return T._cons;
    var I = A.indices(T), L = [], by = {};
    function add(id, g, t, u, f, o) { var v = {id: id, g: g, t: t, u: u, f: f, dir: 1, dec: 1, fuente: "", periodo: "", def: ""}; Object.keys(o || {}).forEach(function (k) { v[k] = o[k]; }); L.push(v); by[id] = v; }
    function nb(k) { return function (m) { var x = T.nb && T.nb.municipios[m.k]; return x && x[k] != null ? x[k] : null; }; }
    function ed(k) { return function (m) { var x = T.ed && T.ed.municipios[m.k]; return x && x[k] != null ? x[k] : null; }; }
    function cl(n) { return function (m) { var c = (I[m.k].cL || []).filter(function (q) { return q.n === n; })[0]; return c && num(c.v) ? c.v : null; }; }
    function rec(m) { return (T.dh && T.dh.municipios[m.k]) || []; }
    [["R", "Índice de riesgo (0–10)", "/10"], ["A", "Amenaza (0–10)", "/10"], ["V", "Vulnerabilidad (0–10)", "/10"], ["L", "Falta de capacidad de respuesta (0–10)", "/10"]].forEach(function (q) {
      add("ri_" + q[0], G.R, q[1], q[2], function (m) { return I[m.k][q[0]]; }, {fuente: SIST, periodo: "actual", def: "Componente del índice de riesgo municipal del sistema (0 = mejor, 10 = peor), relativo a los 339 municipios."});
    });
    add("pob", G.P, "Población", " hab.", function (m) { return m.pob; }, {dec: 0, fuente: "INE, proyecciones de población 2024–2034", periodo: "año en curso", def: "Habitantes estimados del municipio."});
    add("km2", G.P, "Superficie", " km²", function (m) { return m.km2; }, {dec: 0, fuente: "Límites municipales generalizados del sistema", periodo: "estático", def: "Superficie aproximada del municipio."});
    add("dens", G.P, "Densidad de población", " hab/km²", function (m) { return m.km2 ? m.pob / m.km2 : null; }, {fuente: "INE (población) y límites del sistema", periodo: "año en curso", def: "Habitantes por km²."});
    [["nbi24", "Pobreza por NBI", "%", 1, "Población con al menos una necesidad básica insatisfecha."], ["ext24", "Pobreza extrema (indigente + marginal)", "%", 1, "Población en pobreza extrema por NBI."], ["agua24", "Agua y saneamiento inadecuados", "%", 1, "Población con carencia de agua y saneamiento."], ["ener24", "Insumos energéticos inadecuados", "%", 1, "Población con carencia de energía para cocinar o iluminar."], ["esp24", "Espacios insuficientes en la vivienda", "%", 1, "Población en viviendas con hacinamiento."], ["sal24", "Inadecuada atención en salud", "%", 1, "Población sin acceso adecuado a atención de salud (componente del NBI)."]].forEach(function (q) {
      add(q[0], G.C, q[1], " " + q[2], nb(q[0]), {dir: q[3], fuente: INE + " (cuadros NBI)", periodo: "2024", def: q[4]});
    });
    [["alf24", "Alfabetismo, 15+ años", "%", -1, "Personas de 15 años o más que saben leer y escribir."], ["est24", "Años promedio de estudio, 19+", "años", -1, "Años promedio de estudio de personas de 19 años o más."], ["asis24", "Asistencia escolar, 4–17 años", "%", -1, "Niñas, niños y adolescentes que asisten a la escuela."], ["ning24", "Sin instrucción, 19+ años", "%", 1, "Personas de 19 años o más sin ningún nivel de instrucción."]].forEach(function (q) {
      add(q[0], G.C, q[1], " " + q[2], ed(q[0]), {dir: q[3], fuente: INE + " (cuadros de educación)", periodo: "2024", def: q[4]});
    });
    add("est10k", G.S, "Establecimientos de salud por 10 000 hab.", " por 10 mil hab.", function (m) { return m.pob ? m.est.length / m.pob * 1e4 : null; }, {dir: -1, fuente: "OpenStreetMap (establecimientos) e INE", periodo: "oct. 2026", def: "Establecimientos de salud mapeados dentro del municipio por cada 10 000 habitantes.", limite: "OpenStreetMap está incompleto: un valor bajo puede ser vacío de mapeo."});
    add("hosp", G.S, "Distancia al hospital más cercano", " km", cl("Distancia al hospital"), {fuente: "OpenStreetMap (línea recta desde el centro del municipio)", periodo: "oct. 2026", def: "0 si hay hospital dentro del municipio; si no, kilómetros en línea recta al más cercano.", limite: "Línea recta, no por carretera; OpenStreetMap incompleto."});
    add("bomb", G.S, "Distancia a bomberos o rescate", " km", cl("Distancia a bomberos/rescate"), {fuente: "OpenStreetMap (línea recta)", periodo: "oct. 2026", def: "0 si hay bomberos o rescate dentro del municipio; si no, kilómetros en línea recta.", limite: "Línea recta; OpenStreetMap incompleto."});
    add("veh", G.S, "Vehículos registrados por 1 000 hab.", " por mil hab.", cl("Pocos vehículos por habitante"), {dir: -1, dec: 0, fuente: "Parque automotor (INE) y población", periodo: "2025", def: "Vehículos registrados por cada mil habitantes (indicador de movilidad y respuesta)."});
    PRF.HZ.forEach(function (h) {
      add("di_" + h.id, G.H, h.n, " registros", function (m) { return rec(m).filter(function (r) { return h.ev.indexOf(r[2]) >= 0; }).length; }, {dec: 0, fuente: DI, periodo: "1970–2015", def: "Desastres registrados de tipo: " + h.ev.join(", ") + ".", limite: "Subregistro, sobre todo en municipios pequeños; sin eventos posteriores a 2015."});
    });
    add("di_tot", G.H, "Todos los desastres registrados", " registros", function (m) { return rec(m).length; }, {dec: 0, fuente: DI, periodo: "1970–2015", def: "Número total de desastres registrados en el municipio.", limite: "Subregistro; sin eventos posteriores a 2015."});
    add("di_mu", G.H, "Fallecidos por desastres", " personas", function (m) { return rec(m).reduce(function (s, r) { return s + (r[3] || 0); }, 0); }, {dec: 0, fuente: DI, periodo: "1970–2015", def: "Suma de fallecidos de los desastres registrados."});
    add("di_af", G.H, "Afectados por desastres", " personas", function (m) { return rec(m).reduce(function (s, r) { return s + (r[5] || 0); }, 0); }, {dec: 0, fuente: DI, periodo: "1970–2015", def: "Suma de personas afectadas en los desastres registrados."});
    add("foc", G.N, "Focos de calor", " focos", function (m) { return m.foc; }, {dec: 0, fuente: (T.D.focos_puntos || {}).fuente || "NASA FIRMS", periodo: "últimos " + T.dias.length + " días con detección", def: "Focos de calor detectados por satélite dentro del municipio.", limite: "Un foco no es necesariamente un incendio."});
    add("av", G.N, "Aviso SENAMHI vigente (0 = ninguno … 4 = rojo)", "", function (m) { return m.av < 0 ? 0 : m.av + 1; }, {dec: 0, fuente: "SENAMHI, avisos vigentes", periodo: "actual", def: "Nivel del aviso más alto vigente: 0 ninguno, 1 verde, 2 amarillo, 3 naranja, 4 rojo."});
    var SI = (T.D.sismos_oficiales || {}).sismos || [];
    add("sis", G.N, "Sismos a ≤100 km del centro del municipio", " sismos", function (m) { var c = A.centroM(m); return SI.filter(function (s) { return A.hav(c[0], c[1], s.lat, s.lon) <= 100; }).length; }, {dec: 0, fuente: "Observatorio San Calixto", periodo: "desde oct. de 2026", def: "Sismos registrados a 100 km o menos del centro aproximado del municipio.", limite: "Ventana corta; no describe la amenaza sísmica de largo plazo."});
    return (T._cons = {L: L, by: by});
  }
  function valores(T, v) {
    T._consv = T._consv || {};
    if (!T._consv[v.id]) { var o = {}; T.lista.forEach(function (m) { var x = v.f(m); if (num(x)) o[m.k] = +x; }); T._consv[v.id] = o; }
    return T._consv[v.id];
  }

  /* ───────── cálculo ───────── */
  function normaliza(tipo, arr) {
    var s = arr.slice().sort(function (a, b) { return a - b; }), n = s.length;
    if (tipo === "pct") return function (v) { var lo = 0, hi = n, md; while (lo < hi) { md = (lo + hi) >> 1; if (s[md] < v) lo = md + 1; else hi = md; } var a = lo; hi = n; while (lo < hi) { md = (lo + hi) >> 1; if (s[md] <= v) lo = md + 1; else hi = md; } return n > 1 ? ((a + lo - 1) / 2) / (n - 1) : .5; };
    var a0 = tipo === "mmr" ? IG.quant(s, .05) : s[0], b0 = tipo === "mmr" ? IG.quant(s, .95) : s[n - 1];
    return function (v) { return b0 > a0 ? Math.max(0, Math.min(1, (v - a0) / (b0 - a0))) : .5; };
  }
  function calcular(T, st, lista) {
    var cat = catalogo(T), its = st.vars.map(function (sv) { return {sv: sv, v: cat.by[sv.id]}; }).filter(function (z) { return z.v; });
    var NR = its.map(function (z) {
      var vals = valores(T, z.v), arr = []; lista.forEach(function (m) { if (vals[m.k] != null) arr.push(vals[m.k]); });
      return {z: z, vals: vals, n: arr.length, f: arr.length ? normaliza(st.nor, arr) : null, min: arr.length ? Math.min.apply(0, arr) : null, max: arr.length ? Math.max.apply(0, arr) : null};
    });
    var tw = its.reduce(function (s, z) { return s + z.sv.w; }, 0);
    var rows = lista.map(function (m) {
      var sw = 0, sa = 0, sl = 0, mx = 0, parts = [];
      NR.forEach(function (r) {
        var raw = r.vals[m.k]; if (raw == null || !r.f) { parts.push({id: r.z.v.id, t: r.z.v.t, raw: null, x: null, w: r.z.sv.w, c: 0}); return; }
        var x = r.f(raw); if (r.z.sv.dir < 0) x = 1 - x;
        sw += r.z.sv.w; sa += r.z.sv.w * x; sl += r.z.sv.w * Math.log(Math.max(x, .05)); mx = Math.max(mx, x);
        parts.push({id: r.z.v.id, t: r.z.v.t, raw: raw, x: x, w: r.z.sv.w, c: 0});
      });
      var v = null, par = tw ? sw / tw : 0;
      if (sw && par >= .6) {
        v = 10 * (st.agr === "geo" ? Math.exp(sl / sw) : st.agr === "max" ? mx : sa / sw);
        var den = 0; parts.forEach(function (p) { if (p.x != null) den += st.agr === "max" ? (p.x === mx ? 1 : 0) : p.w * p.x; });
        parts.forEach(function (p) { p.c = p.x == null || !den ? 0 : v * (st.agr === "max" ? (p.x === mx ? 1 : 0) : p.w * p.x) / den; });
      }
      return {k: m.k, n: m.n, d: m.d, pob: m.pob, v: v, par: par, parts: parts};
    });
    var ok = rows.filter(function (r) { return r.v != null; }).sort(function (a, b) { return b.v - a.v; }); ok.forEach(function (r, i) { r.rank = i + 1; });
    return {rows: rows, ok: ok, NR: NR, its: its, tw: tw};
  }
  /* correlaciones (análisis ecológico entre municipios) */
  function pearson(x, y) { var n = x.length, mx = 0, my = 0, i; if (n < 3) return null; for (i = 0; i < n; i++) { mx += x[i]; my += y[i]; } mx /= n; my /= n; var sxy = 0, sxx = 0, syy = 0; for (i = 0; i < n; i++) { sxy += (x[i] - mx) * (y[i] - my); sxx += (x[i] - mx) * (x[i] - mx); syy += (y[i] - my) * (y[i] - my); } return sxx && syy ? sxy / Math.sqrt(sxx * syy) : null; }
  function rangos(a) { var ix = a.map(function (v, i) { return i; }).sort(function (p, q) { return a[p] - a[q]; }), r = Array(a.length), i = 0; while (i < ix.length) { var j = i; while (j + 1 < ix.length && a[ix[j + 1]] === a[ix[i]]) j++; var av = (i + j) / 2 + 1; for (var k = i; k <= j; k++) r[ix[k]] = av; i = j + 1; } return r; }
  function fuerza(r) { var a = Math.abs(r); return (a < .2 ? "muy débil" : a < .4 ? "débil" : a < .6 ? "moderada" : a < .8 ? "fuerte" : "muy fuerte") + (r > 0 ? " positiva" : " negativa"); }

  /* ───────── plantillas ───────── */
  var PRE = [
    {n: "Vulnerabilidad social", t: "Vulnerabilidad social", v: [["nbi24", 2, 1], ["ext24", 2, 1], ["agua24", 1, 1], ["ning24", 1, 1], ["est24", 1, -1]]},
    {n: "Brecha de atención en salud", t: "Brecha de atención en salud", v: [["hosp", 2, 1], ["est10k", 2, -1], ["sal24", 1, 1], ["veh", 1, -1], ["pob", 1, 1]]},
    {n: "Amenazas climáticas históricas", t: "Amenazas climáticas históricas", v: [["di_sequia", 1, 1], ["di_helada", 1, 1], ["di_granizo", 1, 1], ["di_inund", 1, 1]]}
  ];
  var NOR = [["pct", "Percentil entre municipios (recomendado)"], ["mm", "Mín–máx (conserva las distancias)"], ["mmr", "Mín–máx robusto (P5–P95, limita extremos)"]];
  var AGR = [["ari", "Promedio ponderado (compensa unas variables con otras)"], ["geo", "Media geométrica (penaliza que una variable sea muy baja)"], ["max", "Máximo (manda la variable más desfavorable; ignora pesos)"]];

  function css() {
    if (document.getElementById("cons-css")) return;
    var s = document.createElement("style"); s.id = "cons-css";
    s.textContent = ".cons{margin-top:14px}.cons>h2{margin:0 0 2px;font-size:18px}.cons .cp{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:10px 0}.cons .cp label{font-size:12.5px;color:var(--mut,#5b6678);display:flex;gap:6px;align-items:center}.cons .cp input[type=text]{min-width:210px}" +
      ".cons .cg{display:grid;gap:14px;grid-template-columns:minmax(0,1.5fr) minmax(0,1fr);align-items:start}@media(max-width:900px){.cons .cg{grid-template-columns:1fr}}" +
      ".cons .cb{border:1px solid var(--line,#d5dbe5);border-radius:12px;padding:12px 14px;background:var(--card,#fff)}.cons .cb h3{margin:0 0 8px;font-size:11.5px;text-transform:uppercase;letter-spacing:.05em;color:var(--mut,#5b6678)}" +
      ".cons .cv{display:grid;grid-template-columns:minmax(0,1fr) auto auto auto;gap:8px;align-items:center;padding:7px 0;border-bottom:1px solid var(--line,#d5dbe5)}.cons .cv:last-child{border-bottom:0}.cons .cv b{font-size:13.5px}.cons .cv small{display:block;color:var(--mut,#5b6678);font-size:11.5px}.cons .cv select{max-width:170px}" +
      ".cons .cf{font-size:13px;line-height:1.55;margin:12px 0 4px;padding:10px 12px;border-left:4px solid var(--brand2,#3b82c4);background:rgba(90,140,200,.08);border-radius:0 8px 8px 0}.cons .cn{font-size:12.5px;color:var(--mut,#5b6678);margin:6px 0 0;line-height:1.5}" +
      ".cons .ca{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}.cons table.cft{width:100%;border-collapse:collapse;font-size:12.5px}.cons table.cft th,.cons table.cft td{padding:5px 8px;border-bottom:1px solid var(--line,#d5dbe5);text-align:left;vertical-align:top}" +
      ".cons .igg{margin-top:12px}.cons .cx{margin-top:16px}.cons .cx h3{margin:0 0 6px;font-size:15px}";
    document.head.appendChild(s);
  }

  /* ───────── vistas propias del ranking: aportes apilados y mapa ───────── */
  function vApil(D, t) {
    var it = D.items.slice(0, 14).reverse();
    return {color: IG.PAL, legend: {top: 0, type: "scroll", textStyle: {color: t.mut, fontSize: 11.5}}, grid: {left: 6, right: 30, top: 34, bottom: 6, containLabel: true},
      tooltip: {trigger: "axis", axisPointer: {type: "shadow"}, confine: true, backgroundColor: t.dark ? "#1b2433" : "#fff", borderColor: t.line, textStyle: {color: t.ink, fontSize: 12.5}, valueFormatter: function (v) { return fmt(v, 1); }},
      xAxis: {type: "value", axisLabel: {color: t.mut, fontSize: 11.5}, splitLine: {lineStyle: {color: t.line, opacity: .7}}}, yAxis: {type: "category", data: it.map(function (x) { return x.n; }), axisLabel: {color: t.ink, fontSize: 12}, axisTick: {show: false}, axisLine: {show: false}},
      series: D.vars.map(function (vv, j) { return {type: "bar", name: corto(vv.t, 30), stack: "a", barMaxWidth: 18, data: it.map(function (x) { return +((x.parts[j] || {c: 0}).c || 0).toFixed(2); }), itemStyle: {color: IG.PAL[j % IG.PAL.length]}}; })};
  }
  function vMapa(D, t) {
    var c = D.cortes, nom = {}; D.items.forEach(function (x) { nom[x.k] = x.n; });
    return {tooltip: {trigger: "item", confine: true, backgroundColor: t.dark ? "#1b2433" : "#fff", borderColor: t.line, textStyle: {color: t.ink, fontSize: 12.5}, formatter: function (p) { return esc(nom[p.name] || p.name) + ": <b>" + (p.value == null || isNaN(p.value) ? "sin dato suficiente" : fmt(p.value, 1) + " / 10") + "</b>"; }},
      visualMap: {type: "piecewise", right: 4, bottom: 6, itemWidth: 12, itemHeight: 12, textStyle: {color: t.mut, fontSize: 11}, pieces: [{lte: c[0], color: C5[0], label: "20 % más bajo"}, {gt: c[0], lte: c[1], color: C5[1], label: " "}, {gt: c[1], lte: c[2], color: C5[2], label: " "}, {gt: c[2], lte: c[3], color: C5[3], label: " "}, {gt: c[3], color: C5[4], label: "20 % más alto"}], outOfRange: {color: t.dark ? "#303846" : "#dfe5ec"}},
      series: [{type: "map", map: D.mapa, aspectScale: D.asp, roam: false, nameProperty: "name", layoutCenter: ["46%", "50%"], layoutSize: "96%", label: {show: false}, itemStyle: {borderColor: t.dark ? "#0b1220" : "#fff", borderWidth: .4, areaColor: t.dark ? "#303846" : "#dfe5ec"}, emphasis: {label: {show: false}, itemStyle: {borderColor: t.ink, borderWidth: 1.2}},
        data: D.items.map(function (x) { return x.sel ? {name: x.k, value: x.v, itemStyle: {borderColor: "#111", borderWidth: 2.6}} : {name: x.k, value: x.v}; })}]};
  }

  /* ───────── interfaz ───────── */
  function leer() { try { var h = location.hash; if (h.indexOf("#ind=") === 0) return JSON.parse(decodeURIComponent(h.slice(5))); } catch (e) {} return null; }
  function montar(host, T, d, m) {
    css(); var cat = catalogo(T), st, hash = leer(), L = T.DEP[d] || T.lista, aid = "cons-" + (m ? "m" : "d");
    function def() { var p = PRE[0]; return {t: p.t, nor: "pct", agr: "ari", alc: "dep", vars: p.v.map(function (z) { return {id: z[0], w: z[1], dir: z[2]}; }), x: "nbi24", y: "hosp", sel: null}; }
    st = def();
    if (hash && hash.v) { st = {t: hash.t || "Mi indicador", nor: hash.n || "pct", agr: hash.a || "ari", alc: hash.c || "dep", vars: (hash.v || []).filter(function (z) { return cat.by[z[0]]; }).slice(0, MAXV).map(function (z) { return {id: z[0], w: Math.max(1, Math.min(5, +z[1] || 1)), dir: z[2] < 0 ? -1 : 1}; }), x: cat.by[hash.x] ? hash.x : "nbi24", y: cat.by[hash.y] ? hash.y : "hosp"}; if (!st.vars.length) st = def(); }
    st.sel = m ? m.k : null;
    host.className = "cons card"; host.id = "consHost";
    host.innerHTML = '<h2>Construya su indicador</h2><div class="cap">El catálogo no puede cubrir todos los indicadores: elija las variables que quiere cruzar, dígale al sistema si cada una <b>aumenta o reduce</b> el indicador y cuánto pesa. Misma metodología que «Mi índice» del <a href="mapa.html">Mapa de territorios</a> (allí lo ve en el mapa; aquí en gráficas). <b>Es un indicador relativo entre municipios, no una probabilidad.</b></div>' +
      '<div class="cp"><span style="font-size:12.5px;font-weight:700">Plantillas de ejemplo:</span>' + PRE.map(function (p, i) { return '<button type="button" class="btn s" data-p="' + i + '">' + esc(p.n) + '</button>'; }).join("") + '<button type="button" class="btn s" data-p="x">Empezar vacío</button></div>' +
      '<div class="cp"><label>Nombre del indicador <input type="text" id="cNom" maxlength="60"></label><label>Municipios comparados <select id="cAlc"><option value="dep">' + esc(d) + ' (' + L.length + ' municipios)</option><option value="bol">Toda Bolivia (' + T.lista.length + ' municipios)</option></select></label></div>' +
      '<div class="cg"><div class="cb"><h3>1 · Variables (hasta ' + MAXV + ')</h3><div id="cVars"></div><div class="cp" style="margin-bottom:0"><select id="cAdd" aria-label="Agregar una variable"></select></div></div>' +
      '<div class="cb"><h3>2 · Método</h3><label class="cn" style="display:block;margin:0 0 4px">Cómo se pasa cada variable a la escala 0–1</label><select id="cNor" style="width:100%">' + NOR.map(function (o) { return '<option value="' + o[0] + '">' + esc(o[1]) + '</option>'; }).join("") + '</select><label class="cn" style="display:block;margin:10px 0 4px">Cómo se combinan</label><select id="cAgr" style="width:100%">' + AGR.map(function (o) { return '<option value="' + o[0] + '">' + esc(o[1]) + '</option>'; }).join("") + '</select><p class="cn" id="cMetN"></p></div></div>' +
      '<div class="cf" id="cFor"></div><div class="igg" id="cOut"></div>' +
      '<div class="cx"><h3>Cruce de dos variables</h3><div class="cn" style="margin:0 0 8px">Elija dos variables cualesquiera del catálogo para ver cómo se relacionan entre los municipios (análisis ecológico: describe territorios, no personas; una relación no prueba causa).</div><div class="cp"><label>Eje horizontal <select id="cX"></select></label><label>Eje vertical <select id="cY"></select></label></div><div class="igg" id="cXY"></div></div>' +
      '<details class="cmp" id="cFicha" style="margin-top:14px"><summary>Ficha del indicador: definición, fuentes y límites</summary><div id="cFichaT"></div></details>' +
      '<div class="ca"><button type="button" class="btn s" id="cLink">Copiar enlace de este indicador</button><button type="button" class="btn s" id="cCsv">Descargar tabla (CSV)</button></div>';
    var $ = function (i) { return host.querySelector("#" + i); }, tmr = null;
    function opts(excl, ph) { var gs = {}, ord = []; cat.L.forEach(function (v) { if (excl && excl.indexOf(v.id) >= 0) return; if (!gs[v.g]) { gs[v.g] = []; ord.push(v.g); } gs[v.g].push(v); }); return (ph ? '<option value="">' + esc(ph) + '</option>' : "") + ord.map(function (g) { return '<optgroup label="' + esc(g) + '">' + gs[g].map(function (v) { return '<option value="' + v.id + '">' + esc(v.t) + '</option>'; }).join("") + '</optgroup>'; }).join(""); }
    function lista() { return st.alc === "bol" ? T.lista : L; }
    function ui() {
      $("cNom").value = st.t; $("cAlc").value = st.alc; $("cNor").value = st.nor; $("cAgr").value = st.agr;
      $("cVars").innerHTML = st.vars.length ? st.vars.map(function (z, i) { var v = cat.by[z.id]; return '<div class="cv"><div><b>' + esc(v.t) + '</b><small>' + esc(v.u.trim() || "índice") + ' · ' + esc(v.fuente) + '</small></div><select data-d="' + i + '" aria-label="Efecto de ' + esc(v.t) + ' en el indicador"><option value="1"' + (z.dir > 0 ? " selected" : "") + '>↑ aumenta el indicador</option><option value="-1"' + (z.dir < 0 ? " selected" : "") + '>↓ lo reduce</option></select><select data-w="' + i + '" aria-label="Peso de ' + esc(v.t) + '">' + [1, 2, 3, 4, 5].map(function (w) { return '<option value="' + w + '"' + (z.w === w ? " selected" : "") + '>peso ' + w + '</option>'; }).join("") + '</select><button type="button" class="btn s" data-r="' + i + '" aria-label="Quitar ' + esc(v.t) + '">Quitar</button></div>'; }).join("") : '<p class="cn">Aún no eligió variables. Agregue al menos dos abajo o use una plantilla.</p>';
      $("cAdd").innerHTML = opts(st.vars.map(function (z) { return z.id; }), "+ Agregar variable…"); $("cAdd").disabled = st.vars.length >= MAXV;
      $("cX").innerHTML = opts(null); $("cY").innerHTML = opts(null); $("cX").value = st.x; $("cY").value = st.y;
      $("cMetN").textContent = st.agr === "max" ? "Con «máximo» los pesos no cuentan: solo importa la variable más desfavorable de cada municipio." : st.agr === "geo" ? "La media geométrica baja mucho si una variable es muy baja: útil cuando todas deben cumplirse." : "El promedio deja que una variable alta compense otra baja.";
      [].forEach.call(host.querySelectorAll("[data-d]"), function (b) { b.onchange = function () { st.vars[+b.dataset.d].dir = +b.value; res(); }; });
      [].forEach.call(host.querySelectorAll("[data-w]"), function (b) { b.onchange = function () { st.vars[+b.dataset.w].w = +b.value; res(); }; });
      [].forEach.call(host.querySelectorAll("[data-r]"), function (b) { b.onclick = function () { st.vars.splice(+b.dataset.r, 1); ui(); res(); }; });
    }
    function formula(R) {
      if (!R.its.length) return "Elija variables para construir el indicador.";
      var met = {pct: "percentil entre los municipios comparados", mm: "mín–máx", mmr: "mín–máx robusto (P5–P95)"}[st.nor], ag = {ari: "promedio ponderado", geo: "media geométrica ponderada", max: "máximo"}[st.agr];
      return '<b>' + esc(st.t || "Mi indicador") + ' (0–10)</b> = ' + ag + ' de ' + R.its.map(function (z) { return esc(z.v.t) + (z.sv.dir < 0 ? " (invertida)" : "") + (st.agr === "max" ? "" : " ×" + z.sv.w); }).join(" · ") + '. Cada variable se pasa a 0–1 con ' + met + ' y el resultado se expresa de 0 a 10.';
    }
    var ultimo = null;
    function res() {
      var out = $("cOut"), xy = $("cXY"); IG.limpiar(out); out.innerHTML = ""; IG.limpiar(xy); xy.innerHTML = "";
      st.t = $("cNom").value || "Mi indicador";
      var lst = lista(), R = calcular(T, st, lst); ultimo = R;
      $("cFor").innerHTML = formula(R).replace(/ · '\)/, "");
      if (R.its.length < 2 || R.ok.length < 3) {
        out.innerHTML = '<p class="cn">' + (R.its.length < 2 ? "Elija al menos dos variables para ver el indicador." : "Muy pocos municipios con dato suficiente (" + R.ok.length + ") para construir el indicador; pruebe otras variables o «Toda Bolivia».") + '</p>';
      } else {
        var vals = R.ok.map(function (r) { return r.v; }), cortes = [.2, .4, .6, .8].map(function (p) { return IG.quant(vals, p); }), mn = lst.map(function (z) { return z.bb[1] + z.bb[3]; }).reduce(function (a, b) { return a + b; }, 0) / (2 * lst.length), nm = "cons-" + (st.alc === "bol" ? "bol" : d);
        try { echarts.registerMap(nm, {type: "FeatureCollection", features: lst.map(function (z) { return {type: "Feature", properties: {name: z.k}, geometry: z.f.geometry}; })}); } catch (e) { console.error(e); }
        var sinD = lst.length - R.ok.length, top = R.ok.slice(0, 3).map(function (r) { return esc(r.n) + " (" + fmt(r.v, 1) + ")"; }).join(", "), items = R.ok.map(function (r) { return {n: r.n, k: r.k, v: +r.v.toFixed(2), sel: r.k === st.sel, parts: r.parts}; });
        IG.tarjeta(out, {id: "cons-rank", t: esc(st.t || "Mi indicador") === st.t ? st.t : "Mi indicador", sub: "Índice 0–10 · " + (st.alc === "bol" ? "Bolivia" : d) + " · " + R.ok.length + " municipios con dato suficiente", forma: "rank", alto: 380, vistas: ["barras", "apil", "mapa", "hist"],
          extra: {apil: {t: "Aportes", f: vApil}, mapa: {t: "Mapa", f: vMapa}},
          datos: {items: items, unidad: "/10", dec: 1, vars: R.its.map(function (z) { return z.v; }), cortes: cortes, mapa: nm, asp: Math.cos(Math.abs(mn) * Math.PI / 180)},
          valor: {v: fmt(R.ok[0].v, 1), t: "mayor: " + R.ok[0].n, c: C5[4]}, lectura: "Mayor valor: " + top + "." + (sinD ? " " + sinD + " municipio(s) sin dato suficiente (no se imputa nada)." : "") + (st.sel && R.rows.filter(function (r) { return r.k === st.sel; })[0] && R.rows.filter(function (r) { return r.k === st.sel; })[0].rank ? " Su municipio ocupa el puesto " + R.rows.filter(function (r) { return r.k === st.sel; })[0].rank + " de " + R.ok.length + "." : ""),
          meta: {def: formula(R).replace(/<[^>]+>/g, "").replace(/ · '\)/, ""), fuente: R.its.map(function (z) { return z.v.fuente; }).filter(function (v, i, a) { return v && a.indexOf(v) === i; }).join("; "), periodo: "el dato más reciente de cada fuente (ver la ficha del indicador)", unidad: "puntos 0–10 relativos entre municipios", limite: "Indicador relativo, no una probabilidad. Las fuentes tienen fechas distintas y cobertura desigual; no se imputan valores faltantes. Por validar con el CCES."}});
        /* aportes en un municipio elegido */
        var pick = st.sel && R.ok.filter(function (r) { return r.k === st.sel; })[0] || R.ok[0];
        var cardA = document.createElement("div"); cardA.id = "cAp"; out.appendChild(cardA);
        var selA = document.createElement("div"); selA.className = "cn"; selA.innerHTML = '<label>Ver los aportes en <select id="cApS" style="max-width:220px">' + R.ok.slice().sort(function (a, b) { return a.n < b.n ? -1 : 1; }).map(function (r) { return '<option value="' + r.k + '"' + (r.k === pick.k ? " selected" : "") + '>' + esc(r.n) + '</option>'; }).join("") + '</select></label>';
        function pintaAp(k) {
          var r = R.ok.filter(function (z) { return z.k === k; })[0]; IG.limpiar(cardA); cardA.innerHTML = "";
          IG.tarjeta(cardA, {id: "cons-aportes", t: "Qué pesa en " + r.n, sub: "Aporte de cada variable al valor " + fmt(r.v, 1) + " de 10 · " + esc(st.t), forma: "cat", datos: {items: r.parts.filter(function (p) { return p.c > 0; }).map(function (p) { return {n: corto(p.t, 34), v: +p.c.toFixed(2)}; }), unidad: "puntos", dec: 1},
            valor: {v: fmt(r.v, 1), t: "valor del indicador", c: C5[3]}, lectura: (r.parts.some(function (p) { return p.raw == null; }) ? "Faltan datos de: " + r.parts.filter(function (p) { return p.raw == null; }).map(function (p) { return p.t.toLowerCase(); }).join(", ") + " (el indicador se calculó con los demás). " : "") + "La suma de los aportes es el valor del indicador.",
            meta: {def: "Parte del valor del indicador que aporta cada variable (peso × valor 0–1, repartido proporcionalmente).", fuente: "las de cada variable", periodo: "ver la ficha del indicador", unidad: "puntos del indicador (0–10)", limite: "Los aportes dependen de la escala relativa entre municipios del ámbito elegido."}});
        }
        out.insertBefore(selA, cardA); pintaAp(pick.k); $("cApS").onchange = function () { pintaAp(this.value); };
      }
      cruce(lst); ficha(R, lst); url();
    }
    function cruce(lst) {
      var xv = cat.by[st.x], yv = cat.by[st.y], VX = valores(T, xv), VY = valores(T, yv), xs = [], ys = [], pts = [];
      lst.forEach(function (z) { if (VX[z.k] != null && VY[z.k] != null) { xs.push(VX[z.k]); ys.push(VY[z.k]); pts.push({n: z.n, x: VX[z.k], y: VY[z.k], r: z.pob || 1, sel: z.k === st.sel}); } });
      var xyE = $("cXY"); if (pts.length < 5) { xyE.innerHTML = '<p class="cn">Muy pocos municipios con dato en ambas variables (' + pts.length + ').</p>'; return; }
      var pr = pearson(xs, ys), sp = pearson(rangos(xs), rangos(ys));
      IG.tarjeta(xyE, {id: "cons-cruce", t: corto(xv.t, 40) + " y " + corto(yv.t, 40), sub: pts.length + " municipios · " + (st.alc === "bol" ? "Bolivia" : d) + " · tamaño = población", forma: "xy", alto: 340,
        datos: {pts: pts, ex: xv.t + (xv.u ? " (" + xv.u.trim() + ")" : ""), ey: yv.t + (yv.u ? " (" + yv.u.trim() + ")" : ""), er: "habitantes", dec: 1},
        valor: pr == null ? undefined : {v: "r = " + fmt(pr, 2), t: "relación " + fuerza(pr), c: "#3b82c4"},
        lectura: (pr == null ? "No se puede calcular la correlación." : "Correlación de Pearson r = " + fmt(pr, 2) + " y de Spearman ρ = " + fmt(sp, 2) + " (n = " + pts.length + "): relación " + fuerza(sp == null ? pr : sp) + " entre municipios. ") + "Es análisis ecológico: no prueba causa ni describe a las personas.",
        meta: {def: "Cada punto es un municipio con sus valores en las dos variables elegidas; r y ρ miden la intensidad de la relación lineal y de orden.", fuente: xv.fuente + "; " + yv.fuente, periodo: xv.periodo + " / " + yv.periodo, unidad: "las de cada variable", limite: "Solo municipios con dato en ambas variables. Una relación entre territorios no implica causa ni vale para individuos."}});
    }
    function ficha(R, lst) {
      $("cFichaT").innerHTML = '<p class="cn"><b>' + esc(st.t) + '</b> — ' + formula(R).replace(/<[^>]+>/g, "") + ' Ámbito: ' + (st.alc === "bol" ? "los " + T.lista.length + " municipios de Bolivia" : "los " + L.length + " municipios de " + esc(d)) + '. Calculado el ' + new Date().toLocaleDateString("es-BO") + '. Un municipio entra al indicador solo si tiene dato de variables que sumen al menos el 60 % del peso.</p>' +
        '<table class="cft"><tr><th>Variable</th><th>Efecto</th><th>Peso</th><th>Fuente y periodo</th><th>Con dato</th><th>Rango</th></tr>' + R.NR.map(function (r) { var v = r.z.v; return '<tr><td><b>' + esc(v.t) + '</b><br><small>' + esc(v.def) + (v.limite ? " <i>Límite: " + esc(v.limite) + "</i>" : "") + '</small></td><td>' + (r.z.sv.dir < 0 ? "↓ reduce" : "↑ aumenta") + '</td><td>' + r.z.sv.w + '</td><td>' + esc(v.fuente) + '<br>' + esc(v.periodo) + '</td><td>' + r.n + ' de ' + lst.length + '</td><td>' + (r.min == null ? "—" : fmt(r.min, v.dec) + " – " + fmt(r.max, v.dec) + esc(v.u)) + '</td></tr>'; }).join("") + '</table>' +
        '<p class="cn">Indicador compuesto relativo entre municipios; no es una probabilidad ni una predicción. Las fuentes tienen fechas y coberturas distintas (p. ej. DesInventar termina en 2015; OpenStreetMap está incompleto). No se imputan valores faltantes. Lectura por validar con el CCES.</p>';
    }
    function url() { try { history.replaceState(null, "", location.pathname + location.search + "#ind=" + encodeURIComponent(JSON.stringify({t: st.t, n: st.nor, a: st.agr, c: st.alc, v: st.vars.map(function (z) { return [z.id, z.w, z.dir]; }), x: st.x, y: st.y}))); } catch (e) {} }
    host.querySelectorAll("[data-p]").forEach(function (b) { b.onclick = function () { if (b.dataset.p === "x") { st.vars = []; st.t = "Mi indicador"; } else { var p = PRE[+b.dataset.p]; st.vars = p.v.map(function (z) { return {id: z[0], w: z[1], dir: z[2]}; }); st.t = p.t; } ui(); res(); }; });
    $("cNom").onchange = function () { res(); }; $("cAlc").onchange = function () { st.alc = this.value; res(); };
    $("cNor").onchange = function () { st.nor = this.value; res(); }; $("cAgr").onchange = function () { st.agr = this.value; ui(); res(); };
    $("cAdd").onchange = function () { if (this.value && st.vars.length < MAXV) { var v = cat.by[this.value]; st.vars.push({id: v.id, w: 1, dir: v.dir}); ui(); res(); } };
    $("cX").onchange = function () { st.x = this.value; cruce(lista()); url(); }; $("cY").onchange = function () { st.y = this.value; cruce(lista()); url(); };
    $("cLink").onclick = function () { url(); var b = this; try { navigator.clipboard.writeText(location.href); b.textContent = "Enlace copiado"; } catch (e) { b.textContent = "Copie la dirección del navegador"; } setTimeout(function () { b.textContent = "Copiar enlace de este indicador"; }, 1800); };
    $("cCsv").onclick = function () {
      if (!ultimo) return; var R = ultimo, q = function (s) { return '"' + String(s == null ? "" : s).replace(/"/g, '""') + '"'; };
      var cab = ["municipio", "departamento", "poblacion", st.t || "indicador", "puesto", "cobertura_peso_%"].concat(R.its.map(function (z) { return z.v.t + " (valor)"; })).concat(R.its.map(function (z) { return z.v.t + " (aporte)"; }));
      var fil = R.rows.slice().sort(function (a, b) { return (b.v == null ? -1 : b.v) - (a.v == null ? -1 : a.v); }).map(function (r) { return [r.n, r.d, r.pob, r.v == null ? "" : r.v.toFixed(3), r.rank || "", Math.round(r.par * 100)].concat(r.parts.map(function (p) { return p.raw == null ? "" : p.raw; })).concat(r.parts.map(function (p) { return p.c ? p.c.toFixed(3) : ""; })).map(q).join(","); });
      var blob = new Blob(["﻿" + [cab.map(q).join(",")].concat(fil).join("\n")], {type: "text/csv;charset=utf-8"}), a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "indicador_" + (st.t || "mio").toLowerCase().replace(/[^a-z0-9]+/g, "_") + ".csv"; document.body.appendChild(a); a.click(); setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 500);
    };
    ui(); res();
  }
  return {montar: montar, catalogo: catalogo, calcular: calcular, pearson: pearson, rangos: rangos};
})();
