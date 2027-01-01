/* Módulo Tecnológica: explosiones y fugas de gas, incendios de edificios e instalaciones, colapsos de estructuras,
   derrames/contaminación y accidentes industriales o mineros.
   Qué hay y qué NO hay (se dice también en la interfaz):
   · No existe fuente oficial abierta de estos hechos en Bolivia: se detectan en la prensa y todo es PRELIMINAR.
   · Filtro estricto sobre las notas: solo hechos con vínculo con Bolivia (se descartan otros países, explosivos incautados,
     «colapso energético/económico», notas explicativas o de seguimiento) y las notas del mismo hecho se agrupan en uno.
   · La ubicación es la del municipio o departamento nombrado en el titular, no el punto exacto: por eso no se calcula población expuesta.
   Mapa: íconos por tipo (forma propia) con tamaño según víctimas, o hechos por departamento; contexto a pedido; datos solo al pasar el cursor. */
var TEC = (function () {
  var S = SALA, X = S2, M = MAPAZ, A, T, D, map = null, PN = null, LG = {d: "", m: ""}, SEL = null, HE = [], MOD = null, NREV = 0;
  var DIA = 864e5, NOW = Date.now();
  var st = {v: "hechos", tipo: "", per: 1, pob: false, sal: false, eme: false};
  var TIPOS = [
    ["ind", "Accidente industrial o minero", /accidente (laboral|minero|industrial)|mineros? (mueren?|muri|fallec|atrapad|sepultad|herid)|(mina|socav[oó]n).{0,40}(derrumb|colaps|atrapad|fallec|muert)|(trabajador|obrer|oper[ao]rio)\w*.{0,60}(quemadur|fallec|muri|herid|terapia).{0,60}(planta|f[aá]brica|empresa|mina|obra|ingenio)|(planta|f[aá]brica|ingenio).{0,60}(trabajador|obrer)\w*.{0,40}(quemadur|herid|fallec|terapia)|intoxicaci[oó]n.{0,30}\bmina/i],
    ["exp", "Explosión o fuga de gas", /explosi[oó]n(?! de (delicias|sabor|color|alegr|vida|creatividad|talento|ventas|precios))|explot(a|an|ó|aron|ar)\b|estall[oó]|fuga de gas|garrafas?|bombonas?|cilindros? de (gas|glp)|gasoducto|poliducto|detonaci[oó]n|deflagraci/i],
    ["inc", "Incendio de edificio o instalación", /incendi(o|a|an|aron)|se incendi|siniestro/i],
    ["col", "Colapso de estructura", /colaps|se derrumb|se desplom|desplom|cae (el|un|una) (puente|muro|techo|edificio|losa)|puente.{0,20}(cae|colaps)|sufre (un )?derrumbe|(edificio|construcci[oó]n|obra).{0,40}derrumbe/i],
    ["dre", "Derrame o contaminación", /derrame|fuga de (petr|combustible|crudo|amon|cloro|qu[ií]mic)|relaves?|vertido|cianuro|mercurio|contamina\w+ (del|de|el|la) (r[ií]o|agua|suelo|lago|laguna)|(r[ií]o|agua|suelo|lago).{0,30}contamina/i]
  ];
  var TRI = S.TRI;      // escala única de confianza (Alta/Media/Baja), la misma de todo el sistema
  var TN = {}; TIPOS.forEach(function (t) { TN[t[0]] = t[1]; });
  var COL = {exp: "#ff8a4c", inc: "#ff5d8f", col: "#9aa7b8", dre: "#2fc6dd", ind: "#f0b429"};
  function $(i) { return document.getElementById(i); }
  function esc(s) { return S.esc(s == null ? "" : String(s)); }
  function fmt(n, d) { return n == null ? "—" : (d ? Number(n).toFixed(d).replace(".", ",") : Math.round(n).toLocaleString("es-BO")); }
  function norm(t) { return String(t || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, ""); }
  function g(t, body) { return '<div class="glg"><b>' + t + '</b><div>' + body + '</div></div>'; }
  function tarjeta(col, ic, tit, big, sub, extra, sp) { return '<div class="card cpc" style="--k:' + col + '"><div class="eye">' + X.ic(ic) + '<span>' + tit + '</span></div><div class="big">' + big + '</div><div class="sub">' + sub + '</div>' + (extra || "") + '<div class="sp" style="color:' + col + '">' + (sp || "") + '</div></div>'; }
  function dato(k, v, full) { return '<div class="gpar' + (full ? " full" : "") + '"><span>' + k + '</span><b>' + v + '</b></div>'; }
  function chip(t, c, tit) { return '<span style="display:inline-block;white-space:nowrap;padding:1px 8px;border-radius:999px;font-weight:700;font-size:11.5px;color:#fff;background:' + c + '" title="' + esc(tit || "") + '">' + t + '</span>'; }
  function top(o, n) { return Object.keys(o).sort(function (a, b) { return o[b] - o[a]; }).slice(0, n); }
  function ahora(ms) { var h = (NOW - ms) / 36e5; return h < 1 ? "hace menos de 1 h" : h < 48 ? "hace " + Math.round(h) + " h" : "hace " + Math.round(h / 24) + " días"; }
  function fch(ms) { return S.diaKey(ms).slice(8, 10) + "/" + S.diaKey(ms).slice(5, 7); }

  /* ---------- hechos: vienen del motor único (motor_hechos.py → hechos.json) ----------
     Un clasificador de aprendizaje automático decide el tipo y si la nota cuenta un hecho ocurrido; el motor agrupa las notas del mismo hecho,
     descarta otros países, alertas y opinión, y lo cruza con fuentes no periodísticas. Este módulo solo lo dibuja (no tiene reglas propias). */
  function prep(HD) {
    var ev = {}; (D.ev || []).forEach(function (e) { ev[e.id] = e; });
    var lim = function (t) { return String(t || "").replace(/\s*https?:\/\/\S+/g, "").replace(/&nbsp;/g, " ").replace(/\s+/g, " ").trim(); };
    MOD = (HD && HD.modelo) || null; NREV = ((HD && HD.revisar) || []).length;
    HE = ((HD && HD.hechos) || []).filter(function (x) { return x.t === "tecnológica" && TN[x.ic]; }).map(function (x) {
      var muni = x.la != null && !!x.lu && !/\(departamento\)/.test(x.lu), fa = x.fal || 0, he = x.her || 0, vic = fa + he;
      var h = {id: x.id, k: x.ic, t0: x.ts, t1: x.tu, titulo: lim(x.ti), url: x.u, nm: x.m || 0, n: x.n || 0, d: (x.d || [])[0] || "", lat: muni ? x.la : null, lon: muni ? x.lo : null, m: muni, lug: x.lu || "", fa: fa, he: he, vic: vic,
        s: fa > 0 || vic >= 5 ? (vic >= 5 ? 3 : 2) : he > 0 ? 1 : 0, nc: x.nc, fi: x.fi || 1, pr: x.pr, of: x.of, co: x.co || [], md: x.md || [],
        enl: (x.ids || []).map(function (i) { return ev[i]; }).filter(Boolean).slice(0, 6).map(function (e) { return {t: lim(e.titulo), f: e.fuente, u: e.url}; })};
      if (h.m && T.donde) { var mu = T.donde(h.lat, h.lon); if (mu) { h.mn = mu.n; h.d = mu.d || h.d; h.lug = mu.n + (h.d ? ", " + h.d : ""); } }
      if (!h.lug) h.lug = h.d ? h.d + " (departamento)" : "sin ubicar";
      return h;
    });
    HE.sort(function (a, b) { return b.t1 - a.t1; });
  }
  function enLugar(h) { return (!LG.d || h.d === LG.d) && (!LG.m || h.mn === LG.m); }
  function enPer(h) { return st.per === 0 || h.t1 >= NOW - st.per * DIA; }
  function lista(todosTipos) { return HE.filter(function (h) { return enLugar(h) && enPer(h) && (todosTipos || !st.tipo || h.k === st.tipo); }); }

  /* ---------- tarjetas ---------- */
  function pulso() {
    var L = lista(true), cv = L.filter(function (h) { return h.vic > 0; }), fa = L.reduce(function (a, h) { return a + h.fa; }, 0), he = L.reduce(function (a, h) { return a + h.he; }, 0), ct = {}; L.forEach(function (h) { ct[h.k] = (ct[h.k] || 0) + 1; });
    var ul = L.slice().sort(function (a, b) { return b.t1 - a.t1; })[0], c2 = L.filter(function (h) { return h.nc === "Alta" || h.nc === "Media"; }).length, per = st.per === 1 ? "24 h" : st.per ? st.per + " días" : "período disponible", h = "";
    h += tarjeta("#ff8a4c", "bolt", "Hechos detectados · " + per, fmt(L.length) + ' <small>hechos</small>', cv.length ? '<b>' + cv.length + ' con víctimas</b>: ' + fa + ' fallecido(s) y ' + he + ' herido(s) según la prensa.' : 'Ninguno con víctimas informadas.', '<div class="nota" style="margin-top:4px">Solo prensa: no hay fuente oficial abierta. Preliminar.</div>');
    h += tarjeta("#c2255c", "list", "Por tipo", top(ct, 1).length ? esc(TN[top(ct, 1)[0]].split(" o ")[0]) + ' <small>' + ct[top(ct, 1)[0]] + '</small>' : "—", top(ct, 5).length ? top(ct, 5).map(function (k) { return '<span style="display:inline-flex;align-items:center;gap:4px;margin:2px 10px 2px 0">' + M.ico(k, 16) + esc(TN[k]) + ' <b>' + ct[k] + '</b></span>'; }).join("") : 'Sin hechos en este período y lugar.', "");
    h += tarjeta("#0b7285", "clock", "Último hecho", ul ? (S.viene(ul.t0, ul.t1) ? "desde el " + S.diaMes(ul.t0) : ahora(ul.t1)) : "—", ul ? '<b>' + esc(ul.titulo.slice(0, 110)) + '</b><br>' + esc(ul.lug) : 'Sin hechos.', "");
    h += tarjeta(c2 === L.length && L.length ? "#2e9e5b" : "#e08a00", "check", "Corroboración", fmt(c2) + ' <small>de ' + fmt(L.length) + ' con confianza alta o media</small>', L.length - c2 ? (L.length - c2) + ' hecho(s) con confianza baja: una sola fuente por ahora, sin otro medio ni fuente oficial que lo respalde.' : 'Todos con confianza alta o media.', '<div class="nota" style="margin-top:4px">' + esc(TRI.regla) + '</div>');
    $("tPul").innerHTML = h;
  }

  /* ---------- mapa ---------- */
  var DEPC = [[1, "#ffd6a5"], [2, "#ffad66"], [4, "#f26a1b"], [7, "#b83200"]];
  function colDep(n) { var c = "rgba(0,0,0,0)"; DEPC.forEach(function (x) { if (n >= x[0]) c = x[1]; }); return c; }
  function geoDeps() {
    var L = lista(), ct = {}; L.forEach(function (h) { if (h.d) ct[h.d] = (ct[h.d] || 0) + 1; });
    return M.fc(T.D.geoDep.features.map(function (f) { var n = ct[f.properties.n] || 0; return {type: "Feature", geometry: f.geometry, properties: {n: f.properties.n, c: colDep(n), h: n}}; }));
  }
  function geoHechos() {
    var pos = {}, F = [];
    lista().forEach(function (h) {
      if (h.lat == null) return; var key = h.lat.toFixed(2) + "|" + h.lon.toFixed(2), i = pos[key] = (pos[key] || 0) + 1, a = i * 2.4, r = i === 1 ? 0 : .035 + .012 * Math.floor(i / 6);
      F.push({type: "Feature", geometry: {type: "Point", coordinates: [h.lon + r * Math.cos(a), h.lat + r * Math.sin(a)]}, properties: {id: h.id, k: h.k, s: h.s, h: Math.round((NOW - h.t1) / 36e5), t: h.titulo.slice(0, 120), l: h.lug, fa: h.fa, he: h.he, nm: h.nm, ago: S.cuando(h.t0, h.t1), tn: TN[h.k]}});
    });
    return M.fc(F);
  }
  function bajo(m) {
    var osc = document.documentElement.getAttribute("data-theme") === "dark";
    m.addSource("td", {type: "geojson", data: geoDeps()}); m.addSource("th", {type: "geojson", data: geoHechos()});
    m.addLayer({id: "td-f", type: "fill", source: "td", paint: {"fill-color": ["get", "c"], "fill-opacity": .62}, layout: {visibility: st.v === "dep" ? "visible" : "none"}});
    m.addLayer({id: "td-o", type: "line", source: "td", filter: ["==", ["get", "n"], ""], paint: {"line-color": osc ? "#ffffff" : "#000000", "line-width": 3}});
    var f = ["match", ["get", "s"], 3, 1.45, 2, 1.2, 1];
    m.addLayer({id: "th-i", type: "symbol", source: "th", layout: {"icon-image": ["concat", "i-", ["get", "k"]], "icon-size": ["interpolate", ["linear"], ["zoom"], 4, ["*", .62, f], 7, ["*", .85, f], 10, ["*", 1.1, f]], "icon-allow-overlap": true, "icon-ignore-placement": true, visibility: st.v === "hechos" ? "visible" : "none", "symbol-sort-key": ["-", 0, ["get", "s"]]}, paint: {"icon-opacity": ["case", ["<", ["get", "h"], 168], 1, .62]}});
  }
  function listo(m) {
    var pop = m._pop; m._pobOn = false; setTimeout(capasVista, 0);
    m.on("mousemove", "th-i", function (e) {
      var p = e.features[0].properties; m.getCanvas().style.cursor = "pointer";
      pop.setLngLat(e.features[0].geometry.coordinates).setHTML('<div class="pop"><b style="margin:0">' + esc(p.tn) + ' · ' + esc(p.l) + '</b>' + esc(p.t) + '<br>' + esc(p.ago) + ' · ' + (p.fa || p.he ? '<b>' + p.fa + ' fallecido(s), ' + p.he + ' herido(s)</b>' : 'sin víctimas informadas') + ' · ' + p.nm + ' medio(s)<br><i>Ubicación del municipio mencionado, no el punto exacto. Preliminar.</i><br>clic para ver el detalle</div>').addTo(m);
    });
    m.on("mouseleave", "th-i", function () { pop.remove(); m.getCanvas().style.cursor = ""; });
    m.on("click", "th-i", function (e) { SEL = {id: e.features[0].properties.id}; detalle(); tabla(); });
    m.on("mousemove", "td-f", function (e) {
      if (m.queryRenderedFeatures(e.point, {layers: ["th-i"]}).length) return; var p = e.features[0].properties; m.getCanvas().style.cursor = "pointer";
      pop.setLngLat(e.lngLat).setHTML('<div class="pop"><b style="margin:0">' + esc(p.n) + '</b>' + p.h + ' hecho(s) tecnológico(s) en el período<br>clic para ver el detalle</div>').addTo(m);
    });
    m.on("mouseleave", "td-f", function () { pop.remove(); m.getCanvas().style.cursor = ""; });
    m.on("click", "td-f", function (e) { if (m.queryRenderedFeatures(e.point, {layers: ["th-i"]}).length) return; SEL = {d: e.features[0].properties.n}; refrescaMapa(); detalle(); tabla(); });
  }
  function refrescaMapa() {
    if (!map || !map._ok) return; map.getSource("td").setData(geoDeps()); map.getSource("th").setData(geoHechos());
    map.setFilter("td-o", ["==", ["get", "n"], SEL && SEL.d ? SEL.d : ""]); capasVista();
  }
  var GRUPOS = [
    {t: "Base", items: [{id: "dep", t: "Departamentos", on: true, sw: "#cfe0f7"}, {id: "mun", t: "Límites municipales", on: true, sw: "#9db4d4", h: "Se ven al acercar el mapa"}]},
    {t: "Vigilancia", items: [{id: "th", t: "Hechos por tipo (íconos)", on: true, v: "hechos", sw: "#ff8a4c"}, {id: "td", t: "Hechos por departamento", on: true, v: "dep", sw: "#f26a1b"}]},
    {t: "Contexto (a pedido)", items: [{id: "pob", t: "Población", on: false, sw: "#8461f0"}, {id: "sal", t: "Hospitales y centros de salud", on: false, sw: "#34d17a"}, {id: "eme", t: "Bomberos y policía", on: false, sw: "#ff6b5e"}]}
  ];
  function capasVista() {
    if (!map || !map._ok || !PN) return; var on = function (id) { return PN.get(id); };
    M.vis(map, "td-f", st.v === "dep" && on("td")); M.vis(map, "th-i", st.v === "hechos" && on("th"));
    M.vis(map, "d-l", on("dep")); M.vis(map, "m-l", on("mun"));
    M.vis(map, "ex-f", on("pob")); M.vis(map, "ex-l", on("pob")); M.vis(map, "inf-s", on("sal")); M.vis(map, "inf-s2", on("sal")); M.vis(map, "inf-s1", on("sal")); M.vis(map, "inf-e", on("eme")); M.vis(map, "inf-p", on("eme"));
  }
  function leyenda() {
    var h = "", on = function (id) { return PN && PN.get(id); };
    if (st.v === "hechos") h += g("Tipo de hecho (forma y color propios)", '<span class="gesc">' + TIPOS.map(function (t) { return '<span style="display:inline-flex;align-items:center;gap:6px">' + M.ico(t[0], 20) + t[1] + '</span>'; }).join("") + '</span><small>Tamaño: mayor si hay heridos, fallecidos o 5 o más víctimas. Más tenue = hecho de hace más de 7 días. La posición es la del municipio nombrado.</small>');
    else h += g("Hechos por departamento", '<span class="gesc">' + [["#ffd6a5", "1"], ["#ffad66", "2–3"], ["#f26a1b", "4–6"], ["#b83200", "7 o más"]].map(function (x) { return '<span><i style="background:' + x[0] + '"></i>' + x[1] + '</span>'; }).join("") + '</span><small>Hechos agrupados detectados en prensa en el período elegido.</small>');
    if (on("pob")) h += M.leyendaPob(); if (on("sal") || on("eme")) h += M.legInfra(on("sal"), on("eme"));
    $("tL").innerHTML = h;
  }

  /* ---------- controles, detalle, tabla y gráficos ---------- */
  function controles() {
    var ch = function (t, k, val, cur, ico) { return '<button type="button" data-k="' + k + '" data-v="' + val + '"' + (String(cur) === String(val) ? ' class="on"' : "") + '>' + (ico || "") + t + '</button>'; };
    var ct = {}; lista(true).forEach(function (h) { ct[h.k] = (ct[h.k] || 0) + 1; });
    $("tCtl").innerHTML = '<div class="cg"><b>Tipo</b>' + ch("Todos", "tipo", "", st.tipo) + TIPOS.map(function (t) { return ch(t[1].split(" o ")[0].replace("Accidente industrial", "Industrial / minero") + (ct[t[0]] ? " (" + ct[t[0]] + ")" : ""), "tipo", t[0], st.tipo, M.ico(t[0], 16)); }).join("") + '</div>' +
      '<div class="cg"><b>Período</b>' + ch("24 h", "per", 1, st.per) + ch("7 días", "per", 7, st.per) + ch("30 días", "per", 30, st.per) + ch("Todo lo disponible", "per", 0, st.per) + '</div>';
    [].forEach.call($("tCtl").querySelectorAll("button[data-k]"), function (b) { b.onclick = function () { st[b.dataset.k] = b.dataset.k === "per" ? +b.dataset.v : b.dataset.v; SEL = null; dibuja(); }; });
  }
  function ayuda() {
    var L = lista();
    var nm = L.filter(function (h) { return h.lat != null; }).length;
    $("tH").innerHTML = '<b>' + fmt(L.length) + ' hecho(s)</b> detectados en prensa' + (L.length ? ' (' + nm + ' con municipio: ícono en el mapa; ' + (L.length - nm) + ' solo con departamento o sin ubicar: vista «Por departamento» y tabla)' : '') + (st.tipo ? ' · ' + esc(TN[st.tipo]) : '') + (LG.d ? ' · ' + esc(LG.m || LG.d) : '') + ' <span class="nota">— Preliminar: no hay fuente oficial abierta. Pase el cursor sobre un ícono para ver el hecho; toque para ver el detalle y las notas.</span>';
  }
  function detalle() {
    var el = $("tDet"); if (!el) return;
    var h = SEL && SEL.id ? HE.filter(function (x) { return x.id === SEL.id; })[0] : null;
    if (h) {
      el.innerHTML = '<div class="xc gfi"><div class="gfi-h"><div style="display:flex;gap:10px;align-items:center">' + M.ico(h.k, 34) + '<div><h3>' + esc(TN[h.k]) + '</h3><div class="nota">' + esc(h.lug) + ' · ' + fch(h.t0) + ' · ' + (S.viene(h.t0, h.t1) ? "última nota " : "") + ahora(h.t1) + '</div></div></div></div>' +
        '<p style="margin:8px 0"><b>' + esc(h.titulo) + '</b></p><div class="gpars">' + dato("Fallecidos", h.fa ? h.fa : "ninguno informado") + dato("Heridos", h.he ? h.he : "ninguno informado") + dato("Confianza", (h.nc || "Baja") + " · " + h.fi + (h.fi === 1 ? " fuente independiente" : " fuentes independientes")) + dato("Medios", h.nm) + dato("Notas agrupadas", h.n) + '</div>' +
        '<div class="gsec">Notas</div>' + h.enl.map(function (e) { return '<div class="nota" style="margin:4px 0"><a href="' + esc(S.urlOk(e.u)) + '" target="_blank" rel="noopener">' + esc(e.t.slice(0, 110)) + '</a> · ' + esc(e.f || "") + '</div>'; }).join("") +
        '<div class="nota" style="margin-top:8px">' + chip(h.fi >= 2 ? "Respaldado por " + h.fi + " fuentes independientes" : "Una sola fuente por ahora", h.fi >= 2 ? TRI.texto.Alta : TRI.texto.Media) + ' Cifras tomadas de los titulares; la prensa puede variar. <b>Ubicación = ' + (h.m ? 'centro del municipio mencionado' : 'departamento mencionado') + ', no el punto exacto:</b> por eso no se calcula población expuesta.</div></div>';
      return;
    }
    if (SEL && SEL.d) {
      var L = HE.filter(function (x) { return x.d === SEL.d && enPer(x); }), ct = {}; L.forEach(function (x) { ct[x.k] = (ct[x.k] || 0) + 1; });
      el.innerHTML = '<div class="xc gfi"><div class="gfi-h"><div><h3>' + esc(SEL.d) + '</h3><div class="nota">' + L.length + ' hecho(s) en el período</div></div></div>' + (L.length ? '<table class="mlist"><tr><th>Tipo</th><th>Hechos</th></tr>' + top(ct, 5).map(function (k) { return '<tr><td>' + M.ico(k, 16) + ' ' + esc(TN[k]) + '</td><td>' + ct[k] + '</td></tr>'; }).join("") + '</table>' : '<div class="nota">Sin hechos detectados.</div>') + '</div>';
      return;
    }
    el.innerHTML = '<div class="xc xhint"><h3>Tecnológica</h3>Toque un ícono para ver el hecho, sus víctimas informadas y las notas de prensa de las que sale.</div>';
  }
  function tabla() {
    var L = lista().filter(function (h) { return !SEL || !SEL.d || h.d === SEL.d; });
    $("tTab").innerHTML = '<div class="card" style="margin-top:12px"><h3>Hechos detectados</h3><p class="nota">Cada fila agrupa las notas de prensa del mismo hecho. Sin fuente oficial: confianza según cuántos medios lo reportan.</p>' +
      (L.length ? '<table class="mlist"><tr><th title="Fecha de la primera nota detectada, no necesariamente del hecho">Fecha (1.ª nota)</th><th>Tipo</th><th>Hecho</th><th>Lugar</th><th>Víctimas</th><th title="Alta, media o baja según las fuentes independientes que lo respaldan (triangulación del motor)">Confianza</th></tr>' + L.map(function (h) {
        return '<tr data-id="' + h.id + '" style="cursor:pointer"' + (SEL && SEL.id === h.id ? ' class="sel"' : "") + '><td>' + fch(h.t0) + '</td><td>' + M.ico(h.k, 18) + ' ' + esc(TN[h.k]) + '</td><td>' + esc(h.titulo.slice(0, 120)) + '</td><td>' + esc(h.lug) + '</td><td>' + (h.vic ? '<b>' + h.fa + ' fall. / ' + h.he + ' her.</b>' : "—") + '</td><td>' + chip(h.nc || "Baja", TRI.texto[h.nc] || TRI.texto.Baja, h.nm + (h.nm === 1 ? " medio" : " medios") + " · " + h.fi + (h.fi === 1 ? " fuente independiente" : " fuentes independientes")) + '</td></tr>'; }).join("") + '</table>' : '<p class="nota">Sin hechos en este período y lugar.</p>') +
      (function () { var q = MOD && MOD.calidad, c = q && q.tipo ? Math.round(q.tipo.exactitud * 100) : null; return '<p class="nota" style="margin-top:8px"><b>Cómo se decide qué es un hecho:</b> el motor único de la Sala clasifica cada nota con un modelo de aprendizaje automático' + (c ? ' (acierto del tipo ≈ ' + c + ' % en validación cruzada con ' + q.n_revisados + ' titulares revisados; etiquetas aún sin validar por el CCES)' : '') + ', descarta otros países, alertas, prevención y opinión, agrupa las notas del mismo hecho y lo cruza con fuentes no periodísticas. ' + (NREV ? NREV + ' nota(s) de baja confianza quedan en revisión. ' : '') + 'Si un hecho está mal clasificado, use «¿Mal clasificado?» en el panel de Hechos de otro módulo: el modelo aprende de esa corrección.</p></div>'; })();
    [].forEach.call($("tTab").querySelectorAll("tr[data-id]"), function (r) { r.onclick = function () { SEL = {id: r.dataset.id}; var h = HE.filter(function (x) { return x.id === r.dataset.id; })[0]; if (h && h.lat != null && map && map._ok) map.easeTo({center: [h.lon, h.lat], zoom: Math.max(map.getZoom(), 8), duration: 700}); detalle(); tabla(); }; });
  }
  function graficos() {
    var L = lista(), sem = 7 * DIA, nS = st.per && st.per <= 7 ? 1 : 6, ks = TIPOS.map(function (t) { return t[0]; }), cat = [], dat = {}; ks.forEach(function (k) { dat[k] = []; });
    for (var i = nS - 1; i >= 0; i--) { var ini = NOW - (i + 1) * sem; cat.push(i === 0 ? "últ. 7 d" : "hace " + (i + 1) + " sem"); ks.forEach(function (k) { dat[k].push(HE.filter(function (h) { return enLugar(h) && h.k === k && h.t1 >= ini && h.t1 < ini + sem; }).length); }); }
    X.chart("tG1", {tooltip: {trigger: "axis", axisPointer: {type: "shadow"}}, legend: {top: 0}, grid: {left: 36, right: 12, top: 34, bottom: 28}, xAxis: {type: "category", data: cat}, yAxis: {type: "value", minInterval: 1},
      series: ks.map(function (k) { return {name: TN[k], type: "bar", stack: "s", data: dat[k], itemStyle: {color: COL[k]}}; })});
    var ds = {}; L.forEach(function (h) { var d = h.d || "sin ubicar"; ds[d] = ds[d] || {}; ds[d][h.k] = (ds[d][h.k] || 0) + 1; });
    var dk = Object.keys(ds).sort(function (a, b) { return tot(ds[a]) - tot(ds[b]); });
    function tot(o) { return Object.keys(o).reduce(function (a, k) { return a + o[k]; }, 0); }
    if (!dk.length) $("tG2").innerHTML = '<div class="vacio">Sin hechos en este período y lugar.</div>';
    else X.chart("tG2", {tooltip: {trigger: "axis", axisPointer: {type: "shadow"}}, grid: {left: 100, right: 24, top: 8, bottom: 22}, xAxis: {type: "value", minInterval: 1}, yAxis: {type: "category", data: dk},
      series: ks.map(function (k) { return {name: TN[k], type: "bar", stack: "d", data: dk.map(function (d) { return ds[d][k] || 0; }), itemStyle: {color: COL[k]}}; })});
  }
  function dibuja() { ayuda(); controles(); pulso(); refrescaMapa(); detalle(); tabla(); graficos(); leyenda(); }
  function vista(v) {
    st.v = v; SEL = null; [].forEach.call(document.querySelectorAll(".cvw button"), function (b) { b.classList.toggle("on", b.dataset.v === v); });
    if (PN) PN.vista(v); dibuja();
  }
  function html() {
    return '<nav class="tnav" aria-label="Ruta">' + X.migas() + '</nav><h1 class="th">Tecnológica <small>explosiones, incendios de edificios, colapsos, derrames y accidentes industriales</small></h1>' +
      '<div class="cap">Fuente: prensa boliviana. <b>No existe una fuente oficial abierta de estos hechos</b>: todo es preliminar. Solo se muestran hechos con vínculo con Bolivia; se descartan otros países, explosivos incautados, «colapso» económico o energético y notas explicativas, y las notas del mismo hecho se agrupan en una.</div>' +
      '<div class="cpul" id="tPul"></div><div class="xq"><div class="xs1" id="lgBox"></div></div>' +
      '<div class="cvw"><b>Ver en el mapa</b><button type="button" data-v="hechos">' + X.ic("bolt") + 'Hechos por tipo</button><button type="button" data-v="dep">' + X.ic("map") + 'Por departamento</button></div>' +
      '<div class="cvc" id="tCtl"></div><div class="xhelp" id="tH"></div>' +
      '<div class="xg"><div class="xmw"><div class="xtool" id="tTool"><span class="xtl">Mapa base</span><button type="button" data-b="calles" class="on">Calles</button><button type="button" data-b="topo">Relieve</button><button type="button" data-b="sat">Satélite</button><button type="button" data-b="none">Sin mapa</button></div><div style="position:relative"><div class="xmap" id="tMap"></div><div id="tCapas"></div><div class="xav" id="tAv" style="top:14px" hidden></div></div><div class="xleg" id="tL"></div></div>' +
      '<div class="xside"><div id="tDet"></div></div></div><div id="tTab"></div><div id="eviP"></div>' +
      '<div class="g3" style="grid-template-columns:repeat(2,minmax(0,1fr))"><div class="card"><h3>Hechos por semana y tipo</h3><div id="tG1" style="height:300px"></div><p class="nota">Cuenta hechos agrupados, no notas. La prensa disponible cubre unas 5 semanas.</p></div>' +
      '<div class="card"><h3>Hechos por departamento y tipo</h3><div id="tG2" style="height:300px"></div><p class="nota">Solo hechos con departamento identificado en el titular.</p></div></div>';
  }
  function iniciar() {
    TERR.cargar().then(function (t) {
      T = t; A = TERR.api; D = T.D; A.estilos(); X.header("modulo.html"); document.title = "Tecnológica — Sala de Situación Bolivia"; M.iniciar(T);
      return fetch("hechos.json?t=" + Date.now(), {cache: "no-store"}).then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; });
    }).then(function (HD) {
      prep(HD);
      $("app").innerHTML = html(); if (window.EVI) EVI.panel("eviP", "tecnológica", D);
      LUGAR.init(T, $("lgBox"), LG, function () { SEL = null; dibuja(); LUGAR.ajusta(map, T, LG); });
      [].forEach.call(document.querySelectorAll(".cvw button"), function (b) { b.onclick = function () { vista(b.dataset.v); }; b.classList.toggle("on", b.dataset.v === st.v); });
      pulso(); ayuda(); controles(); detalle(); tabla(); graficos();
      map = M.crear({id: "tMap", av: "tAv", tool: "#tTool", bajo: bajo, alto: function () {}, listo: listo, refInfra: "del punto", evitar: ["td-f"]});
      PN = M.panelCapas($("tCapas"), GRUPOS, function () { capasVista(); leyenda(); }, {vista: st.v});
      leyenda();
    });
  }
  return {iniciar: iniciar, dbg: function () { return {HE: HE, D: D, MOD: MOD}; }};
})();
