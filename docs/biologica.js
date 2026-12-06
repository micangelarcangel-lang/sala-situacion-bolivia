/* Módulo Biológica: vigilancia de enfermedades y brotes.
   Qué hay y qué NO hay (se dice también en la interfaz):
   · OPS / OMS (alertas y actualizaciones epidemiológicas), boletín epidemiológico semanal del Ministerio de Salud (solo se leen sus frases, no hay cifras abiertas) y notas de prensa.
   · Línea de base histórica del SNIS-VE (2015–2021, casos mensuales por departamento): sirve para saber QUÉ ES HABITUAL en este mes, no para decir qué pasa hoy.
   · No existen cifras oficiales actuales y abiertas de casos por departamento: por eso no se dibuja la «línea del año en curso» del canal endémico ni se estima.
   Mapa: temporada esperada por departamento (índice estacional) o notas de prensa por departamento; contexto a pedido; datos solo al pasar el cursor. */
var BIO = (function () {
  var S = SALA, X = S2, M = MAPAZ, A, T, D, map = null, PN = null, LG = {d: "", m: ""}, SEL = null, COD = {}, CACHE = {};
  var DIS = [["dengue", "Dengue"], ["malaria", "Malaria"], ["ira", "Infecciones respiratorias (IRA)"], ["leishmaniasis", "Leishmaniasis"], ["varicela", "Varicela"]];
  var MES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"], MC = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
  var ENF = [["Dengue", /dengue/, "dengue"], ["Chikungunya", /chikungunya/], ["Sarampión", /sarampi|measles/], ["Tos ferina", /tosferina|tos ferina|coqueluche|pertussis/], ["Influenza", /influenza|gripe|h5n1|ah5/], ["Ébola", /ebola/], ["Rabia", /rabia/], ["Fiebre amarilla", /fiebre amarilla/], ["Malaria", /malaria|paludismo/, "malaria"],
    ["Leishmaniasis", /leishmania/, "leishmaniasis"], ["Varicela", /varicela/, "varicela"], ["Infecciones respiratorias", /respiratoria|\bira\b|neumon/, "ira"], ["Enfermedades diarreicas", /diarre|\beda\b|colera/], ["Coxsackie", /coxsackie/], ["Hantavirus", /hantavirus/], ["Intoxicación", /intoxic/]];
  var IDXC = [[0.5, "#3d5a80", "menos de 0,5× (muy por debajo de lo habitual)"], [0.85, "#7f9cc4", "0,5–0,85×"], [1.15, "#c8d1de", "habitual (0,85–1,15×)"], [1.6, "#ffd166", "1,15–1,6×"], [2.4, "#fb8c00", "1,6–2,4×"], [1e9, "#d7263d", "más de 2,4× (pico de temporada)"]];
  var PRC = [[0, "rgba(0,0,0,0)"], [1, "#bdb2ff"], [2, "#9b8cff"], [4, "#6a4cff"]];
  var RX_HECHO = /brote|\bcasos?\b|muert|fallec|confirm|epidemia|contagi|intoxic|alerta|emergencia sanitaria|infecci|diarre|rabia|sarampi|dengue|tosferina|coqueluche|influenza|gripe|chikungunya|fiebre|ebola|malaria|neumon|hantavirus|carbunco|leptospirosis|colera|vacunaci/i;
  var RX_EXPL = /qu[eé] es\b|c[oó]mo se transmite|paso a paso|gu[ií]a pr[aá]ctica|mitos|todo lo que|consejos|preguntas frecuentes|c[oó]mo prevenir/i;
  var st = {v: "temp", e: "dengue", m: 0, pob: false, sal: false, eme: false, dep: true, mv: "none"};
  var DIA = 864e5, NOW = Date.now();

  function $(i) { return document.getElementById(i); }
  function esc(s) { return S.esc(s == null ? "" : String(s)); }
  function fmt(n, d) { return n == null ? "—" : (d ? Number(n).toFixed(d).replace(".", ",") : Math.round(n).toLocaleString("es-BO")); }
  function norm(t) { return String(t || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, ""); }
  function sum(a, b) { return a + b; }
  function q(L, p) { var a = L.slice().sort(function (x, y) { return x - y; }), i = (a.length - 1) * p, f = Math.floor(i), c = Math.ceil(i); return a[f] + (a[c] - a[f]) * (i - f); }
  function g(t, body) { return '<div class="glg"><b>' + t + '</b><div>' + body + '</div></div>'; }
  function tarjeta(col, ic, tit, big, sub, extra, sp) { return '<div class="card cpc" style="--k:' + col + '"><div class="eye">' + X.ic(ic) + '<span>' + tit + '</span></div><div class="big">' + big + '</div><div class="sub">' + sub + '</div>' + (extra || "") + '<div class="sp" style="color:' + col + '">' + (sp || "") + '</div></div>'; }
  function dato(k, v, full) { return '<div class="gpar' + (full ? " full" : "") + '"><span>' + k + '</span><b>' + v + '</b></div>'; }
  function chip(t, c, tit) { return '<span style="display:inline-block;padding:1px 8px;border-radius:999px;font-weight:700;font-size:11.5px;color:' + (c === "#ffd166" || c === "#c8d1de" ? "#111" : "#fff") + ';background:' + c + '" title="' + esc(tit || "") + '">' + t + '</span>'; }
  function nomEnf(e) { for (var i = 0; i < DIS.length; i++) if (DIS[i][0] === e) return DIS[i][1]; return e; }

  /* ---------- línea de base SNIS-VE: casos mensuales por departamento (2015–2021) ---------- */
  function anos(e) { return Object.keys(((T.snis || {}).d || {})[e] || {}).sort(); }
  function est(e, d) {
    var k = e + "|" + (d || ""); if (CACHE[k]) return CACHE[k];
    var vs = [], ix = [], m, anosU = [];
    for (m = 0; m < 12; m++) { vs.push([]); ix.push([]); }
    anos(e).forEach(function (y) {
      var o = T.snis.d[e][y], a = o && o[d ? COD[d] : "nac"]; if (!a || a.length !== 12 || a.some(function (v) { return v == null; })) return;
      var prom = a.reduce(sum, 0) / 12; if (!(prom > 0)) return; anosU.push(y); a.forEach(function (v, i) { vs[i].push(v); ix[i].push(v / prom); });
    });
    var r = vs.map(function (L, i) { return L.length ? {n: L.length, p25: q(L, .25), med: q(L, .5), p75: q(L, .75), min: Math.min.apply(null, L), max: Math.max.apply(null, L), idx: ix[i].reduce(sum, 0) / ix[i].length} : null; });
    r.anos = anosU; return CACHE[k] = r;
  }
  function claseIdx(v) { if (v == null) return null; for (var i = 0; i < IDXC.length; i++) if (v < IDXC[i][0]) return IDXC[i]; return IDXC[IDXC.length - 1]; }

  /* ---------- señales actuales: OPS/OMS, boletín del Ministerio y prensa ---------- */
  var OPS = [], BOL = null, PR = [], PRX = 0;
  function enfDe(t) { t = norm(t); var o = []; ENF.forEach(function (x) { if (x[1].test(t)) o.push(x[0]); }); return o; }
  function finBoletin(b) {
    var m = /al\s+(\d{1,2})\s+de\s+([a-záéíóú]+)(?:\s+de)?\s+(\d{4})/i.exec(b.periodo || ""); if (!m) return null; var i = MES.indexOf(norm(m[2])); if (i < 0) return null;
    return Date.UTC(+m[3], i, +m[1], 12);
  }
  function prep() {
     var O = D.epidemio_oficial || {};
    OPS = (O.internacional || []).filter(function (x) { var t = Date.parse(x.fecha); return t && NOW - t <= 60 * DIA && t <= NOW + DIA; }).map(function (x) { x._e = enfDe((x.titulo || "") + " " + (x.resumen || "")); x._bol = /bolivia/i.test((x.titulo || "") + " " + (x.resumen || "")); return x; });
    var bs = (O.boletines || []).slice().sort(function (a, b) { return b.semana - a.semana; }); BOL = bs[0] || null; if (BOL) BOL._fin = finBoletin(BOL);
    var todos = (D.ev || []).filter(function (e) { return e.categoria === "biológica" && e.origen === "prensa" && Math.max(e.ts || 0, e.ts_ult || 0) > NOW - 30 * DIA; });
    PR = todos.filter(function (e) { var t = (e.titulo || "") + " " + (e.detalle || ""); return RX_HECHO.test(t) && !RX_EXPL.test(e.titulo || ""); }).map(function (e) { e._e = enfDe((e.titulo || "") + " " + (e.detalle || "")); return e; });
    PRX = todos.length - PR.length;
    COD = {}; var dd = (T.snis || {}).deps || {}; Object.keys(dd).forEach(function (c) { COD[dd[c]] = c; });
  }
  
  function enLugarP(e) { return !LG.d || (e.departamentos || []).indexOf(LG.d) >= 0; }
  function prLugar() { return PR.filter(enLugarP); }
  function prDep(d) { return PR.filter(function (e) { return (e.departamentos || []).indexOf(d) >= 0; }); }
  function conteo(L, f) { var o = {}; L.forEach(function (x) { f(x).forEach(function (k) { o[k] = (o[k] || 0) + 1; }); }); return o; }
  function top(o, n) { return Object.keys(o).sort(function (a, b) { return o[b] - o[a]; }).slice(0, n); }
  function hoyMes() { return +S.diaKey(NOW).slice(5, 7) - 1; }

  /* ---------- tarjetas ---------- */
  function spark(v, col, mx0) {
    var n = v.length, W = 240, H = 46, mx = Math.max.apply(0, v.concat([mx0 || 1])), bw = Math.max(2, (W - 8) / n - 3);
    return '<svg viewBox="0 0 ' + W + ' ' + H + '" preserveAspectRatio="none" role="img" aria-label="Índice estacional por mes">' + v.map(function (a, i) { var h = Math.max(1.5, a / mx * (H - 8)); return '<rect x="' + (4 + i * (W - 8) / n).toFixed(1) + '" y="' + (H - 4 - h).toFixed(1) + '" width="' + bw.toFixed(1) + '" height="' + h.toFixed(1) + '" rx="1.5" fill="' + col + '" opacity="' + (i === st.m ? 1 : .5) + '"/>'; }).join("") + '</svg>';
  }
  function pulso() {
    var h = "", dh = (BOL && BOL._fin) ? Math.round((NOW - BOL._fin) / DIA) : null, bolN = OPS.filter(function (x) { return x._bol; }).length, ce = conteo(OPS, function (x) { return x._e; }), pl = prLugar(), cp = conteo(pl, function (x) { return x._e; });
    h += tarjeta("#2e86de", "virus", "Alertas OPS / OMS · 60 días", fmt(OPS.length) + ' <small>publicaciones</small>', (bolN ? '<b>' + bolN + ' mencionan a Bolivia.</b> ' : 'Ninguna menciona a Bolivia. ') + (top(ce, 3).length ? 'Más citadas: ' + esc(top(ce, 3).map(function (k) { return k + " (" + ce[k] + ")"; }).join(", ")) + '.' : "") , '<div class="nota" style="margin-top:4px">Nacional: no se filtra por lugar.</div>');
    h += tarjeta(dh != null && dh > 21 ? "#e08a00" : "#2e9e5b", "doc", "Boletín epidemiológico (Min. de Salud)", BOL ? 'SE ' + BOL.semana + ' <small>' + esc((BOL.periodo || "").replace(/ 20\d\d$/, "")) + '</small>' : "—",
      BOL ? (dh != null ? '<b>Último boletín leído: hace ' + dh + ' días' + (dh > 21 ? " (desactualizado)" : "") + '.</b> ' : "") + 'Solo se leen sus frases; el boletín no publica cifras abiertas por departamento.' : 'No hay boletín leído.', BOL && BOL.frases && BOL.frases[0] ? '<div class="nota" style="margin-top:4px">«' + esc(BOL.frases[0].replace(/\s+/g, " ").slice(0, 170)) + (BOL.frases[0].length > 170 ? "…" : "") + '»</div>' : "");
    h += tarjeta("#6a4cff", "list", "Prensa: brotes y casos · 30 días", fmt(pl.length) + ' <small>notas' + (LG.d ? ' en ' + esc(LG.d) : '') + '</small>', top(cp, 3).length ? 'Enfermedades: ' + esc(top(cp, 3).map(function (k) { return k + " (" + cp[k] + ")"; }).join(", ")) + '.' : 'Sin notas sobre brotes o casos en este lugar.', '<div class="nota" style="margin-top:4px">Preliminar: no confirma el Ministerio. ' + (PRX ? PRX + ' nota(s) explicativas o sin hecho se excluyeron.' : '') + '</div>');
    var nac = [], mx = 0, mejor = null;
    DIS.forEach(function (d) { var r = est(d[0], ""), x = r[st.m]; if (x && (!mejor || x.idx > mejor.idx)) mejor = {e: d[0], idx: x.idx}; });
    var sp = mejor ? est(mejor.e, "").map(function (x) { return x ? x.idx : 0; }) : [];
    h += tarjeta("#fb8c00", "wave", "Temporada esperada · " + MES[st.m], mejor ? esc(nomEnf(mejor.e).replace(/ \(IRA\)/, "")) + ' <small>' + fmt(mejor.idx, 1) + '× lo habitual</small>' : "—", 'Histórico SNIS 2015–2021 (nacional): casos de este mes frente al promedio mensual del año. <b>Es lo habitual, no lo que pasa hoy.</b>', "", mejor ? spark(sp, "#fb8c00", 2) : "");
    $("bPul").innerHTML = h;
  }

  /* ---------- mapa ---------- */
  function geoDeps() {
    return M.fc(T.D.geoDep.features.map(function (f) {
      var d = f.properties.n, r = est(st.e, d)[st.m], p = prDep(d).length, c = "rgba(0,0,0,0)", i = null;
      if (st.v === "temp") { c = r ? claseIdx(r.idx)[1] : "#6b7585"; i = r ? r.idx : null; } else { for (var k = PRC.length - 1; k >= 0; k--) if (p >= PRC[k][0]) { c = PRC[k][1]; break; } }
      return {type: "Feature", geometry: f.geometry, properties: {n: d, c: c, i: i, p: p}};
    }));
  }
  function bajo(m) {
    var osc = document.documentElement.getAttribute("data-theme") === "dark";
    m.addSource("bd", {type: "geojson", data: geoDeps()});
    m.addLayer({id: "bd-f", type: "fill", source: "bd", paint: {"fill-color": ["get", "c"], "fill-opacity": st.v === "temp" ? .74 : .66}});
    m.addLayer({id: "bd-o", type: "line", source: "bd", filter: ["==", ["get", "n"], ""], paint: {"line-color": osc ? "#ffffff" : "#000000", "line-width": 3}});
    /* determinantes municipales (población, pobreza, agua y saneamiento, servicios…): se pinta debajo de las líneas de límites */
    m.addSource("mv", {type: "geojson", data: {type: "FeatureCollection", features: []}});
    m.addLayer({id: "mv-f", type: "fill", source: "mv", layout: {visibility: "none"}, paint: {"fill-color": "#cfd6df", "fill-opacity": .62}});
  }
  var MVL = null;
  function aplicaMv() {
    if (!map || !map._ok || !map.getSource("mv")) return;
    MVL = st.mv !== "none" ? A.colorMun(T, st.mv) : null;
    if (MVL) { map.getSource("mv").setData(MVL.fc); map.setPaintProperty("mv-f", "fill-color", MVL.fill); map.setPaintProperty("mv-f", "fill-opacity", MVL.op); }
    capasVista(); leyenda();
  }
  function listo(m) {
    var pop = m._pop; m._pobOn = false; setTimeout(capasVista, 0);
    m.on("mousemove", "bd-f", function (e) {
      var p = e.features[0].properties, r = est(st.e, p.n)[st.m]; m.getCanvas().style.cursor = "pointer";
      var cuerpo = st.v === "temp" ? esc(nomEnf(st.e)) + ' en ' + MES[st.m] + ': ' + (r ? '<b>' + fmt(r.idx, 2) + '× lo habitual</b><br>mediana ' + fmt(r.med) + ' casos/mes (rango ' + fmt(r.min) + '–' + fmt(r.max) + ', ' + r.n + ' años)' : 'sin línea de base') + '<br><i>Histórico 2015–2021, no es la situación de hoy.</i>' : '<b>' + p.p + ' nota(s) de prensa</b> en 30 días<br><i>Preliminar: no confirma el Ministerio.</i>';
      pop.setLngLat(e.lngLat).setHTML('<div class="pop"><b style="margin:0">' + esc(p.n) + '</b>' + cuerpo + '<br>clic para ver el detalle</div>').addTo(m);
    });
    m.on("mouseleave", "bd-f", function () { pop.remove(); m.getCanvas().style.cursor = ""; });
    m.on("mousemove", "mv-f", function (e) {
      var p = e.features[0].properties; m.getCanvas().style.cursor = "pointer";
      pop.setLngLat(e.lngLat).setHTML('<div class="pop"><b style="margin:0">' + esc(p.n) + '</b>' + esc(p.d) + '<br>' + esc(MVL ? MVL.nombre : "") + ': <b>' + esc(p.txt) + '</b><br>Población: ' + (p.pob ? fmt(p.pob) : "s/d") + ' · Establecimientos de salud: ' + p.ne + '</div>').addTo(m);
    });
    m.on("mouseleave", "mv-f", function () { pop.remove(); m.getCanvas().style.cursor = ""; });
    setTimeout(aplicaMv, 0);
    m.on("click", "bd-f", function (e) { SEL = {d: e.features[0].properties.n}; refrescaMapa(); detalle(); graficos(); });
  }
  function refrescaMapa() {
    if (!map || !map._ok) return; map.getSource("bd").setData(geoDeps()); map.setPaintProperty("bd-f", "fill-opacity", st.v === "temp" ? .74 : .66);
    map.setFilter("bd-o", ["==", ["get", "n"], SEL ? SEL.d : ""]); capasVista();
  }
  var GRUPOS = [
    {t: "Base", items: [{id: "dep", t: "Departamentos", on: true, sw: "#cfe0f7"}, {id: "mun", t: "Límites municipales", on: true, sw: "#9db4d4", h: "339 municipios, trazo fino"}]},
    {t: "Vigilancia", items: [{id: "bd", t: "Temporada esperada por departamento", on: true, v: "temp", sw: "#fb8c00"}, {id: "bp", t: "Notas de prensa por departamento", on: true, v: "prensa", sw: "#6a4cff"}]},
    {t: "Contexto (a pedido)", items: [{id: "pob", t: "Población", on: false, sw: "#8461f0"}, {id: "sal", t: "Hospitales y centros de salud", on: false, sw: "#34d17a"}, {id: "eme", t: "Bomberos y policía", on: false, sw: "#ff6b5e"}]}
  ];
  function capasVista() {
    if (!map || !map._ok || !PN) return; var on = function (id) { return PN.get(id); };
    var mv = !!MVL; M.vis(map, "bd-f", !mv && (st.v === "temp" ? on("bd") : on("bp"))); M.vis(map, "bd-o", !mv && (st.v === "temp" ? on("bd") : on("bp"))); M.vis(map, "mv-f", mv);
    M.vis(map, "d-l", on("dep")); M.vis(map, "m-l", on("mun"));
    M.vis(map, "ex-f", on("pob")); M.vis(map, "ex-l", on("pob")); M.vis(map, "inf-s", on("sal")); M.vis(map, "inf-s2", on("sal")); M.vis(map, "inf-s1", on("sal")); M.vis(map, "inf-e", on("eme")); M.vis(map, "inf-p", on("eme"));
  }
  function leyenda() {
    var h = "", on = function (id) { return PN && PN.get(id); };
    if (MVL) h += g("Municipios · " + esc(MVL.nombre), '<span class="gesc">' + MVL.leyenda + '</span>');
    else if (st.v === "temp") h += g("Índice estacional · " + esc(nomEnf(st.e)) + " · " + MES[st.m], '<span class="gesc">' + IDXC.map(function (x) { return '<span><i style="background:' + x[1] + '"></i>' + x[2] + '</span>'; }).join("") + '<span><i style="background:#6b7585"></i>sin línea de base</span></span><small>Casos del mes ÷ promedio mensual del año, promedio de 2015–2021 en cada departamento. Mide cuánto sube la temporada, no cuántos casos hay hoy.</small>');
    else h += g("Notas de prensa sobre brotes y casos (30 días)", '<span class="gesc">' + [["#bdb2ff", "1"], ["#9b8cff", "2–3"], ["#6a4cff", "4 o más"]].map(function (x) { return '<span><i style="background:' + x[0] + '"></i>' + x[1] + '</span>'; }).join("") + '</span><small>Solo cuenta notas con departamento identificado. Preliminar: la prensa no confirma casos.</small>');
    if (on("pob")) h += M.leyendaPob(); if (on("sal") || on("eme")) h += M.legInfra(on("sal"), on("eme"));
    $("bL").innerHTML = h;
  }

  /* ---------- controles, detalle, gráficos y cruce ---------- */
  /* determinantes de interés para la vigilancia epidemiológica (mismas variables y fuentes que la ficha municipal) */
  function MVAR() { var ok = ["pob", "dens", "nbi", "agua", "alf", "est", "estab", "vul", "cap"]; return ok.map(function (k) { return (A.VARS || []).filter(function (v) { return v[0] === k; })[0]; }).filter(Boolean); }
  function controles() {
    var h = "", ch = function (t, k, val, cur) { return '<button type="button" data-k="' + k + '" data-v="' + val + '"' + (String(cur) === String(val) ? ' class="on"' : "") + '>' + t + '</button>'; };
    if (st.v === "temp") h = '<div class="cg"><b>Enfermedad</b>' + DIS.map(function (d) { return ch(d[1].replace(/ \(IRA\)/, ""), "e", d[0], st.e); }).join("") + '</div><div class="cg"><b>Mes</b><select id="bMes" aria-label="Mes">' + MES.map(function (m, i) { return '<option value="' + i + '"' + (i === st.m ? " selected" : "") + '>' + m + '</option>'; }).join("") + '</select></div>';
    else h = '<span class="nota">Últimos 30 días; los departamentos sin color no tienen notas con ubicación.</span>';
    h += '<div class="cg"><b>Colorear municipios por</b><select id="bMv" aria-label="Variable municipal"><option value="none">Ninguno (solo límites)</option>' + MVAR().map(function (v) { return '<option value="' + v[0] + '"' + (st.mv === v[0] ? " selected" : "") + '>' + esc(v[1]) + '</option>'; }).join("") + '</select></div>';
    $("bCtl").innerHTML = h;
    var mvs = $("bMv"); if (mvs) mvs.onchange = function () { st.mv = mvs.value; aplicaMv(); };
    [].forEach.call($("bCtl").querySelectorAll("button[data-k]"), function (b) { b.onclick = function () { st.e = b.dataset.v; dibuja(); }; });
    var sel = $("bMes"); if (sel) sel.onchange = function () { st.m = +sel.value; dibuja(); };
  }
  function ayuda() {
    $("bH").innerHTML = st.v === "temp" ? '<b>' + esc(nomEnf(st.e)) + '</b> · ' + MES[st.m] + ' <span class="nota">— Qué tan alta es la temporada en cada departamento según la historia (SNIS-VE 2015–2021). Pase el cursor para ver el valor; toque un departamento para ver el detalle. <b>No es la situación actual: no hay cifras oficiales abiertas de casos de este año.</b></span>' :
      '<b>' + fmt(prLugar().length) + ' notas</b> de prensa sobre brotes y casos · 30 días <span class="nota">— Preliminar; no confirma el Ministerio de Salud. Solo las notas con departamento identificado se colorean.</span>';
  }
  function detalle() {
    var el = $("bDet"); if (!el) return;
    if (!SEL) { el.innerHTML = '<div class="xc xhint"><h3>Biológica</h3>Toque un departamento para ver lo habitual de cada enfermedad este mes y las notas de prensa recientes.</div>'; return; }
    var d = SEL.d, f = DIS.map(function (x) { var r = est(x[0], d)[st.m], c = r ? claseIdx(r.idx) : null; return '<tr><td>' + esc(x[1].replace(/ \(IRA\)/, "")) + '</td><td>' + (r ? fmt(r.med) : "—") + '</td><td>' + (r ? chip(fmt(r.idx, 2) + "×", c[1], c[2]) : chip("sin dato", "#6b7585")) + '</td></tr>'; }).join("");
    var pr = prDep(d).slice(0, 5);
    el.innerHTML = '<div class="xc gfi"><div class="gfi-h"><div><h3>' + esc(d) + '</h3><div class="nota">Lo habitual en ' + MES[st.m] + ' · SNIS-VE 2015–2021</div></div></div>' +
      '<table class="mlist"><tr><th>Enfermedad</th><th>Casos/mes (mediana)</th><th>Índice</th></tr>' + f + '</table>' +
      '<div class="gsec">Prensa · 30 días</div>' + (pr.length ? pr.map(function (e) { return '<div class="nota" style="margin:4px 0"><a href="' + esc(S.urlOk(e.url)) + '" target="_blank" rel="noopener">' + esc((e.titulo || "").slice(0, 120)) + '</a> · ' + esc(e.fuente || "") + '</div>'; }).join("") : '<div class="nota">Sin notas con este departamento.</div>') +
      '<div class="nota" style="margin-top:8px">El índice compara cada mes con el promedio del año en el mismo departamento; la mediana son casos notificados al SNIS-VE.</div></div>';
  }
  function graficos() {
    var d = SEL && SEL.d || LG.d || "", r = est(st.e, d), ok = r.some(function (x) { return x; }), cat = MC;
    $("bGT").textContent = "Canal endémico estacional · " + nomEnf(st.e) + " · " + (d || "Bolivia");
    if (!ok) { $("bG1").innerHTML = '<div class="vacio">Sin línea de base para esta enfermedad en este lugar.</div>'; $("bG1n").textContent = ""; }
    else {
      X.chart("bG1", {tooltip: {trigger: "axis", valueFormatter: function (v) { return fmt(v) + " casos"; }}, legend: {top: 0, data: ["Zona habitual (cuartiles)", "Mediana", "Máximo"]}, grid: {left: 52, right: 14, top: 34, bottom: 28}, xAxis: {type: "category", data: cat, boundaryGap: false}, yAxis: {type: "value", name: "casos/mes", min: 0},
        series: [{name: "p25", type: "line", stack: "b", data: r.map(function (x) { return x ? x.p25 : null; }), symbol: "none", lineStyle: {opacity: 0}, areaStyle: {opacity: 0}, tooltip: {show: false}, silent: true},
          {name: "Zona habitual (cuartiles)", type: "line", stack: "b", data: r.map(function (x) { return x ? x.p75 - x.p25 : null; }), symbol: "none", lineStyle: {opacity: 0}, areaStyle: {color: "#fb8c00", opacity: .28}},
          {name: "Mediana", type: "line", data: r.map(function (x) { return x ? Math.round(x.med) : null; }), symbolSize: 6, lineStyle: {color: "#fb8c00", width: 3}, itemStyle: {color: "#fb8c00"}, markArea: {silent: true, itemStyle: {color: "rgba(106,76,255,.14)"}, data: [[{xAxis: cat[st.m]}, {xAxis: cat[st.m]}]]}},
          {name: "Máximo", type: "line", data: r.map(function (x) { return x ? Math.round(x.max) : null; }), symbol: "none", lineStyle: {color: "#d7263d", type: "dashed", width: 1.6}, itemStyle: {color: "#d7263d"}}]});
      $("bG1n").textContent = "Años con datos: " + (r.anos.length ? r.anos[0] + "–" + r.anos[r.anos.length - 1] + " (" + r.anos.length + ")" : "—") + ". La franja violeta marca el mes elegido. No hay línea del año en curso: el Ministerio no publica cifras abiertas por departamento; no se estima.";
    }
    var ce = conteo(OPS, function (x) { return x._e.length ? x._e : ["Otra"]; }), ks = top(ce, 10).reverse();
    if (!ks.length) $("bG2").innerHTML = '<div class="vacio">Sin publicaciones OPS/OMS en 60 días.</div>';
    else X.chart("bG2", {tooltip: {trigger: "axis", axisPointer: {type: "shadow"}}, grid: {left: 130, right: 30, top: 8, bottom: 18}, xAxis: {type: "value", minInterval: 1}, yAxis: {type: "category", data: ks}, series: [{type: "bar", data: ks.map(function (k) { return ce[k]; }), itemStyle: {color: "#2e86de", borderRadius: [0, 4, 4, 0]}, label: {show: true, position: "right"}}]});
  }
  function cruce() {
    var bm = (BOL && BOL.menciones) || {}, sem = hoyMes(), f = [];
    ENF.forEach(function (x) {
      var ops = OPS.filter(function (o) { return o._e.indexOf(x[0]) >= 0; }), bol = Object.keys(bm).filter(function (k) { return x[1].test(norm(k)); }).reduce(function (a, k) { return a + (bm[k] || 0); }, 0), pr = PR.filter(function (e) { return e._e.indexOf(x[0]) >= 0; }),
        r = x[2] ? est(x[2], "")[sem] : null, hb = r && r.idx >= 1.15, s = (ops.length ? 1 : 0) + (bol ? 1 : 0) + (pr.length ? 1 : 0) + (hb ? 1 : 0);
      if (s) f.push({n: x[0], ops: ops, bol: bol, pr: pr.length, r: r, s: s});
    });
    f.sort(function (a, b) { return b.s - a.s || b.ops.length - a.ops.length; });
    var fila = function (o) {
      var c = o.r ? claseIdx(o.r.idx) : null;
      return '<tr><td><b>' + esc(o.n) + '</b></td><td>' + (o.ops.length ? o.ops.length + (o.ops.some(function (x) { return x._bol; }) ? ' ' + chip("Bolivia", "#d7263d") : "") : "—") + '</td><td>' + (o.bol ? o.bol + ' menciones' : "—") + '</td><td>' + (o.pr || "—") + '</td><td>' + (c ? chip(fmt(o.r.idx, 1) + "×", c[1], c[2]) : "—") + '</td><td>' + chip(o.s + " de 4", o.s >= 3 ? "#d7263d" : o.s === 2 ? "#e08a00" : "#7b8794") + '</td></tr>';
    };
    $("bCruce").innerHTML = '<div class="card" style="margin-top:12px"><h3>Cruce de fuentes por enfermedad</h3><p class="nota">Cuatro familias independientes: alertas OPS/OMS (60 d), boletín del Ministerio de Salud (frases de la última semana leída), prensa (30 d) y temporada histórica de este mes (SNIS-VE). Cuantas más coinciden, más peso tiene la señal. <b>Ninguna es una cifra oficial actual de casos.</b></p>' +
      (f.length ? '<table class="mlist"><tr><th>Enfermedad</th><th>OPS / OMS</th><th>Boletín MSyD</th><th>Prensa</th><th>Temporada de ' + MES[sem] + '</th><th>Coinciden</th></tr>' + f.map(fila).join("") + '</table>' : '<p class="nota">Sin señales en este momento.</p>') + '</div>';
  }
  /* ---------- fuentes y cobertura (estado real de cada lectura, no una lista de intenciones) ---------- */
  function causa(e) {
    e = e || ""; if (/Name or service|getaddrinfo|Errno -2/i.test(e)) return "La dirección web no responde: hay que confirmar la dirección oficial";
    if (/HTTP 403/.test(e)) return "El sitio bloquea la lectura automática"; if (/HTTP 404/.test(e)) return "La página cambió o ya no existe";
    if (/timed out|timeout/i.test(e)) return "No responde (tiempo agotado)"; return e ? e.replace(/^(página|rss): /, "").slice(0, 70) : "";
  }
  var GRP = {sedes: "SEDES de los 9 departamentos", nacional: "Entidades nacionales", internacional: "Organismos internacionales y cooperación", ong: "ONG y redes humanitarias", region: "Países vecinos y región", mundial: "Alertas mundiales"},
      GORD = ["sedes", "nacional", "internacional", "ong", "region", "mundial"], DEPS9 = ["La Paz", "Cochabamba", "Santa Cruz", "Oruro", "Potosí", "Chuquisaca", "Tarija", "Beni", "Pando"];
  function grupoDe(k, f) { return f.grupo || (k.indexOf("sedes-") === 0 ? "sedes" : f.ambito === "Región" ? "region" : f.ambito === "Mundial" ? "mundial" : "nacional"); }
  /* 2 = activa (entrega boletines o alertas) · 1 = responde pero sin boletines legibles (portal con JavaScript o sin publicaciones epidemiológicas) · 0 = no responde */
  function estadoFuente(f) { return f.leidos > 0 && !f.error ? 2 : (f.responde === true || /responde pero sin/.test(f.error || "")) ? 1 : 0; }
  function fuentesCob() {
    var O = D.epidemio_oficial || {}, F = O.fuentes || {}, ks = Object.keys(F), docs = O.documentos || [], ult = {}, G = {};
    docs.forEach(function (x) { var t = Date.parse(x.fecha); if (t && (!ult[x.fuente_id] || t > ult[x.fuente_id])) ult[x.fuente_id] = t; });
    ks.forEach(function (k) { (G[grupoDe(k, F[k])] = G[grupoDe(k, F[k])] || []).push(k); });
    var ESTC = ["#d7263d", "#e08a00", "#2e9e5b"], EST = ["Sin lectura", "Responde, sin boletines", "Activa"];
    var cuenta = function (g) { var L = G[g] || []; return L.filter(function (k) { return estadoFuente(F[k]) === 2; }).length + " de " + L.length; };
    var ok = ks.filter(function (k) { return estadoFuente(F[k]) === 2; }).length;
    var NG = {sedes: "SEDES", nacional: "nacionales", internacional: "internacionales", ong: "ONG"};
    var resumen = ok + " de " + ks.length + " fuentes entregan información hoy. " + Object.keys(NG).filter(function (g) { return (G[g] || []).length; }).map(function (g) { return NG[g] + ": " + cuenta(g); }).join(" · ") + ".";
    var snis = estadoFuente(F["snis-ve"] || {}) === 2 ? "del SNIS-VE solo se leen sus publicaciones (no hay casos recientes por municipio)" : "el SNIS-VE en línea no responde";
    var enlace = function (f, txt) { return f.url ? '<a href="' + esc(f.url) + '" target="_blank" rel="noopener">' + txt + '</a>' : txt; };
    var fila = function (k) {
      var f = F[k], e = estadoFuente(f), dh = ult[k] ? Math.round((NOW - ult[k]) / DIA) : null;
      return '<tr><td><b>' + enlace(f, esc((f.nombre || k).replace(/^Ministerio de Salud y Deportes/, "Min. de Salud y Deportes"))) + '</b></td><td>' + esc(f.ambito || "") + '</td><td>' + chip(e === 2 ? "Activa · " + f.leidos + (f.leidos === 1 ? " leído" : " leídos") : EST[e], ESTC[e]) + '</td><td>' +
        (e === 2 ? (dh != null ? "hace " + dh + " d" : "sin fecha") : '<span class="nota">' + esc(e === 1 ? "El portal responde pero no publica boletines legibles (puede cargar con JavaScript)" : causa(f.error)) + '</span>') + '</td></tr>';
    };
    var sede = {}; (G.sedes || []).forEach(function (k) { var f = F[k], d = f.dep || (f.nombre || "").replace(/^SEDES /, "").replace(/ \(.*$/, ""); sede[d] = k; });
    var tira = '<div style="display:flex;flex-wrap:wrap;gap:6px;margin:8px 0 10px">' + DEPS9.map(function (d) {
      var k = sede[d], f = k ? F[k] : null, e = f ? estadoFuente(f) : 0, c = chip(esc(d) + " · " + (f ? EST[e] : "sin registrar"), ESTC[e], f ? (e === 0 ? causa(f.error) : e === 1 ? "El portal responde pero no publica boletines legibles" : "Boletines y alertas leídos") : "Falta registrar este SEDES");
      return f && f.url ? '<a href="' + esc(f.url) + '" target="_blank" rel="noopener" style="text-decoration:none">' + c + '</a>' : c;
    }).join("") + '</div>';
    var grupos = GORD.filter(function (g) { return (G[g] || []).length; }).map(function (g) {
      var L = G[g].slice().sort(function (a, b) { return estadoFuente(F[b]) - estadoFuente(F[a]) || (F[a].nombre || a).localeCompare(F[b].nombre || b); });
      return '<details style="margin-top:8px"' + (g === "sedes" ? " open" : "") + '><summary style="cursor:pointer"><b>' + GRP[g] + '</b> · ' + cuenta(g) + ' con lectura</summary>' +
        '<table class="mlist"><tr><th>Fuente</th><th>Ámbito</th><th>Estado de lectura</th><th>Último dato</th></tr>' + L.map(fila).join("") + '</table></details>';
    }).join("");
    $("bFuentes").innerHTML = '<div class="card" style="margin-top:12px"><h3>Fuentes y cobertura</h3>' +
      '<p class="nota"><b>' + resumen + '</b> Lo que entra son alertas, comunicados y boletines (texto), prensa y la línea de base histórica del SNIS-VE (2015–2021, municipal y mensual). <b>No hay una fuente abierta con casos notificados recientes por departamento o municipio</b>: el boletín del Ministerio se publica sin cifras abiertas y ' + snis + '. Por eso el mapa muestra lo habitual de la temporada y las señales recientes, no un recuento de casos. Para cifras actuales hay que incorporar los reportes que reciba el CCES (SEDES, redes de salud) como archivo.</p>' + tira + grupos + '</div>';
  }
  function dibuja() { ayuda(); controles(); pulso(); refrescaMapa(); detalle(); graficos(); cruce(); fuentesCob(); leyenda(); }
  function vista(v) {
    st.v = v; SEL = null; [].forEach.call(document.querySelectorAll(".cvw button"), function (b) { b.classList.toggle("on", b.dataset.v === v); });
    if (PN) PN.vista(v); dibuja();
  }
  function html() {
    return '<nav class="tnav"><a href="index.html">Tablero</a><span class="tsep">›</span><b>Tipo de evento · Biológica</b></nav><h1 class="th">Biológica <small>brotes, enfermedades y su temporada</small></h1>' +
      '<div class="cap">Fuentes: OPS / OMS, boletín epidemiológico del Ministerio de Salud, prensa y línea de base del SNIS-VE (2015–2021). <b>No hay cifras oficiales actuales y abiertas de casos por departamento</b>: el mapa muestra lo habitual en cada temporada y las señales recientes, no un recuento de casos. Información preliminar.</div>' +
      '<div class="cpul" id="bPul"></div><div class="xq"><div class="xs1" id="lgBox"></div></div>' +
      '<div class="cvw"><b>Ver en el mapa</b><button type="button" data-v="temp">' + X.ic("wave") + 'Temporada esperada</button><button type="button" data-v="prensa">' + X.ic("list") + 'Notas de prensa</button></div>' +
      '<div class="cvc" id="bCtl"></div><div class="xhelp" id="bH"></div>' +
      '<div class="xg"><div class="xmw"><div class="xtool" id="bTool"><span class="xtl">Mapa base</span><button type="button" data-b="calles" class="on">Calles</button><button type="button" data-b="topo">Relieve</button><button type="button" data-b="sat">Satélite</button><button type="button" data-b="none">Sin mapa</button></div><div style="position:relative"><div class="xmap" id="bMap"></div><div id="bCapas"></div><div class="xav" id="bAv" style="top:14px" hidden></div></div><div class="xleg" id="bL"></div></div>' +
      '<div class="xside"><div id="bDet"></div></div></div><div id="bCruce"></div><div id="bFuentes"></div><div id="eviP"></div>' +
      '<div class="g3" style="grid-template-columns:repeat(2,minmax(0,1fr))"><div class="card"><h3 id="bGT">Canal endémico estacional</h3><div id="bG1" style="height:300px"></div><p class="nota" id="bG1n"></p></div>' +
      '<div class="card"><h3>Publicaciones OPS / OMS por enfermedad (60 días)</h3><div id="bG2" style="height:300px"></div><p class="nota">Cuenta publicaciones, no casos. Un tema muy citado puede ser regional y no estar en Bolivia.</p></div></div>';
  }
  function iniciar() {
    TERR.cargar().then(function (t) {
      T = t; A = TERR.api; D = T.D; A.estilos(); X.header("modulo.html"); document.title = "Biológica — Sala de Situación Bolivia"; M.iniciar(T); st.m = hoyMes(); prep();
      $("app").innerHTML = html(); if (window.EVI) EVI.panel("eviP", "biológica", D);
      LUGAR.init(T, $("lgBox"), LG, function () { SEL = null; dibuja(); LUGAR.ajusta(map, T, LG); });
      [].forEach.call(document.querySelectorAll(".cvw button"), function (b) { b.onclick = function () { vista(b.dataset.v); }; });
      [].forEach.call(document.querySelectorAll(".cvw button"), function (b) { b.classList.toggle("on", b.dataset.v === st.v); });
      pulso(); ayuda(); controles(); detalle(); cruce(); fuentesCob(); graficos();
      map = M.crear({id: "bMap", av: "bAv", tool: "#bTool", bajo: bajo, alto: function () {}, listo: listo, refInfra: "del punto", evitar: ["bd-f"]});
      PN = M.panelCapas($("bCapas"), GRUPOS, function () { capasVista(); leyenda(); }, {vista: st.v});
      leyenda();
    });
  }
  return {iniciar: iniciar};
})();
