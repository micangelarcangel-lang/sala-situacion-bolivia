/* Módulo Tecnológica: explosiones y fugas de gas, incendios de edificios e instalaciones, colapsos de estructuras,
   derrames/contaminación y accidentes industriales o mineros.
   Qué hay y qué NO hay (se dice también en la interfaz):
   · No existe fuente oficial abierta de estos hechos en Bolivia: se detectan en la prensa y todo es PRELIMINAR.
   · Filtro estricto sobre las notas: solo hechos con vínculo con Bolivia (se descartan otros países, explosivos incautados,
     «colapso energético/económico», notas explicativas o de seguimiento) y las notas del mismo hecho se agrupan en uno.
   · La ubicación es la del municipio o departamento nombrado en el titular, no el punto exacto: por eso no se calcula población expuesta.
   Mapa: íconos por tipo (forma propia) con tamaño según víctimas, o hechos por departamento; contexto a pedido; datos solo al pasar el cursor. */
var TEC = (function () {
  var S = SALA, X = S2, M = MAPAZ, A, T, D, map = null, PN = null, LG = {d: "", m: ""}, SEL = null, HE = [], DESC = {}, NREV = 0;
  var DIA = 864e5, NOW = Date.now();
  var st = {v: "hechos", tipo: "", per: 30, pob: false, sal: false, eme: false};
  var TIPOS = [
    ["ind", "Accidente industrial o minero", /accidente (laboral|minero|industrial)|mineros? (mueren?|muri|fallec|atrapad|sepultad|herid)|(mina|socav[oó]n).{0,40}(derrumb|colaps|atrapad|fallec|muert)|(trabajador|obrer|oper[ao]rio)\w*.{0,60}(quemadur|fallec|muri|herid|terapia).{0,60}(planta|f[aá]brica|empresa|mina|obra|ingenio)|(planta|f[aá]brica|ingenio).{0,60}(trabajador|obrer)\w*.{0,40}(quemadur|herid|fallec|terapia)|intoxicaci[oó]n.{0,30}\bmina/i],
    ["exp", "Explosión o fuga de gas", /explosi[oó]n(?! de (delicias|sabor|color|alegr|vida|creatividad|talento|ventas|precios))|explot(a|an|ó|aron|ar)\b|estall[oó]|fuga de gas|garrafas?|bombonas?|cilindros? de (gas|glp)|gasoducto|poliducto|detonaci[oó]n|deflagraci/i],
    ["inc", "Incendio de edificio o instalación", /incendi(o|a|an|aron)|se incendi|siniestro/i],
    ["col", "Colapso de estructura", /colaps|se derrumb|se desplom|desplom|cae (el|un|una) (puente|muro|techo|edificio|losa)|puente.{0,20}(cae|colaps)|sufre (un )?derrumbe|(edificio|construcci[oó]n|obra).{0,40}derrumbe/i],
    ["dre", "Derrame o contaminación", /derrame|fuga de (petr|combustible|crudo|amon|cloro|qu[ií]mic)|relaves?|vertido|cianuro|mercurio|contamina\w+ (del|de|el|la) (r[ií]o|agua|suelo|lago|laguna)|(r[ií]o|agua|suelo|lago).{0,30}contamina/i]
  ];
  var TN = {}; TIPOS.forEach(function (t) { TN[t[0]] = t[1]; });
  var COL = {exp: "#ff8a4c", inc: "#ff5d8f", col: "#9aa7b8", dre: "#2fc6dd", ind: "#f0b429"};
  var RX_EXT = /\b(bangkok|tailandia|riad|arabia|el cairo|egipto|nigeria|pakist[aá]n|india|china|rusia|ucrania|gaza|israel|ir[aá]n|irak|siria|l[ií]bano|beirut|turqu[ií]a|m[eé]xico|argentina|chile|per[uú]|brasil|colombia|cali|medell[ií]n|venezuela|ecuador|paraguay|uruguay|cuba|estados unidos|ee\.? ?uu|nueva york|wall street|texas|california|espa[nñ]a|madrid|francia|par[ií]s|londres|reino unido|alemania|italia|jap[oó]n|tokio|corea|filipinas|indonesia|hong kong|sud[aá]frica|kenia|etiop[ií]a|congo|bangladesh|nepal|afganist[aá]n|australia|canad[aá]|lima|buenos aires|s[aã]o paulo|bogot[aá]|caracas|quito|mosc[uú]|kiev|teher[aá]n|nueva delhi|dubai|catar|kuwait|yemen|libia|sud[aá]n|gran breta[nñ]a|europa|asia|[aá]frica|benito ju[aá]rez)\b/i;
  /* topónimos bolivianos que en realidad son de otro país (México, Puerto Rico, España…): se descartan aunque el titular contenga «Potosí», «Santa Cruz» o «San Juan» */
  var RX_FALSO = /san luis potos[ií]|viejo san juan|puerto rico|\bcdmx\b|ciudad de m[eé]xico|alcald[ií]a benito|santa cruz atoyac|santa cruz de tenerife|santa cruz de la palma|la paz,? (baja california|b\.?c\.?s)|sucre,? (colombia|venezuela)/i;
  var RX_BOL = /bolivia|la paz|santa cruz|cochabamba|oruro|potos[ií]|sucre|tarija|\bbeni\b|pando|el alto|trinidad|cobija|montero|quillacollo|sacaba|viacha|huanuni|yacuiba|chuquisaca|villaz[oó]n|riberalta|guayaramer[ií]n|warnes|cotoca|achocalla|caranavi|yungas|chapare|ypfb|fancesa|\bcre\b|cifabol|\bifa\b|comibol|ajam|misicuni|cercado|aiquile|sak.a churu|\bende\b/i;
  var RX_ESTRUCT = /edificio|mercado|\bmall\b|tienda|vivienda|\bcasas?\b|f[aá]brica|galp[oó]n|dep[oó]sito|almac[eé]n|planta|surtidor|estaci[oó]n de servicio|gasolinera|hospital|colegio|unidad educativa|restaurante|discoteca|local comercial|importadora|taller|cl[ií]nica|hotel|oficina|bodega|inmueble|supermercado|\bcine\b|terminal|cisterna|tanque|refiner[ií]a|ypfb|\bminas?\b|cooperativa|aserradero|ingenio|garrafas/i;
  var RX_NO_INC = /forestal|chaqueo|\bquemas?\b|quema de|pastizal|bosque|\bmonte\b|\bchaco\b|focos? de calor|parque|reserva|selva|chiquitan/i;
  var RX_NO = /explosivos?\b(?!.*explosi[oó]n)|dinamita|marcha|bloqueo|detenid|aprehend|incaut|amenaza|supuesto explosivo|simulacro|colapso (energ|econ|del sistema|vial|sanitario|financ|pol[ií]tic|hospitalari|de la salud)|rumbo al colapso|qu[eé] es\b|c[oó]mo (evitar|prevenir|actuar)|consejos|ense[nñ]an|falencias|seguridad contra incendios|prevenci[oó]n|rese[nñ]a|pel[ií]cula|a (casi )?(dos|tres|cuatro|\d+) meses|resarcimiento|reconstruir|reparar|destinan|migratoria|encomienda|explotaci[oó]n (minera|ilegal|sexual|de oro)|precio del|government take|inseguridad|nadie frena|necesita una nueva oportunidad|lucha por salvar|decomis|ilegalmente|as[ií] puedes|puedes identificar|medidas de seguridad|interpelaci[oó]n|alerta de colapso|a m[aá]s de (dos|tres|cuatro|\d+) meses|visita (la )?zona|declara duelo|duelo nacional|nuevos estudios|para descartar|solicitan? informe/i;
  var RX_TRANS = /accidente de tr[aá]nsito|choque|colisi[oó]n|vuelco|volc[oó]|embarranc|atropell|minib[uú]s|\bbus\b|motociclista/i;
  var STOP = /^(para|desde|hasta|sobre|entre|tras|este|esta|estos|estas|como|donde|cuando|segun|deja|dejo|dejan|tiene|tienen|habia|hubo|haber|ante|contra|todo|toda|ayer|hoy|nueva|nuevo|santa|cruz|paz|bolivia|incendio|explosion|colapso|derrame|accidente|noticias|video|fotos|imagenes|ultimo|ultima)$/;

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

  /* ---------- clasificación y agrupación de notas ---------- */
  function clasifica(e) {
    var ti = e.titulo || "";
    if (RX_FALSO.test(ti + " " + (e.detalle || ""))) return {k: null, m: "otro país"};
    if (RX_NO.test(ti)) return {k: null, m: "explicativa o sin hecho"};
    if (RX_EXT.test(ti) && !RX_BOL.test(ti)) return {k: null, m: "otro país"};
    for (var i = 0; i < TIPOS.length; i++) if (TIPOS[i][2].test(ti)) {
      var k = TIPOS[i][0];
      if (k === "inc" && (RX_NO_INC.test(ti) || !RX_ESTRUCT.test(ti) || RX_TRANS.test(ti))) continue;
      if (k === "col" && /derrumbe|deslizamiento|carretera|camino|hundimiento/i.test(ti) && !/puente|edificio|muro|plataforma|losa|techo|vivienda|relleno|escenario/i.test(ti)) continue;
      if (k === "exp" && RX_TRANS.test(ti) && !/gas|cisterna|combust/i.test(ti)) continue;
      return {k: k};
    }
    return {k: null, m: "sin hecho"};
  }
  /* palabras sueltas muy comunes que no identifican un hecho (para no juntar hechos distintos) */
  var GEN = /^(personas?|trabajadores|trabajadoras|afectados|heridos|fallecidos?|vivienda|viviendas|edificio|edificios|explosion|explosiones|incendio|incendios|colapso|derrame|ciudad|departamento|municipio|cochabamba|potosi|oruro|tarija|sucre|chuquisaca|bolivia|reportan|bomberos|policia|momento|danos?|materiales|cuantiosos|graves|lesiones|quemaduras|hospital|dejan|causa|provoca|provocan|mercurio|petroleo|gasolina|combustible|cianuro|familias|vecinos|informe|accidente|accidentes|mineros|empresa|segun|luego|despues|primera|ultimo|ultima|segundo|incendia|explota|colapsa|derrumbe)$/;
  function largos(a, b) { var n = 0; Object.keys(a).forEach(function (k) { if (b[k] && k.length >= 8 && !GEN.test(k)) n++; }); return n; }
  /* topónimos ambiguos: el motor toma el nombre de un municipio pequeño cuando el titular habla de un lugar más conocido */
  function corr(e) {
    var t = (e.titulo || "") + " " + (e.detalle || "");
    if (/calacoto/i.test(t) && /edificio|obra|construcci|muro|grupo financiero|torre|zona sur|\bav\.|avenida|calle/i.test(t)) return {lat: -16.5395, lon: -68.0817, d: "La Paz"};
    if (/bol[ií]var/i.test(t) && /cuartel|regimiento|batall[oó]n/i.test(t)) return {lat: -16.6517, lon: -68.2967, d: "La Paz"};
    return null;
  }
  function tokens(t) { var o = {}; norm(t).replace(/[^a-z0-9ñ ]/g, " ").split(/\s+/).forEach(function (w) { if (w.length >= 4 && !STOP.test(w)) o[w] = 1; }); return o; }
  function compartidos(a, b) { var n = 0; Object.keys(a).forEach(function (k) { if (b[k]) n++; }); return n; }
  function prep() {
    var cand = (D.ev || []).filter(function (e) { return e.origen === "prensa" && (e.categoria === "tecnológica" || e.categoria === "antropogénica" || e.categoria === "otra" || e.categoria === "biológica" || e.categoria === "meteorológica" || e.categoria === "geológica"); });
    var C = [], dd = {"otro país": 0, "explicativa o sin hecho": 0, "sin vínculo con Bolivia": 0}; NREV = 0;
    cand.forEach(function (e) {
      var r = clasifica(e); if (e.categoria === "tecnológica") NREV++;
      if (!r.k) { if (e.categoria === "tecnológica") dd[r.m === "sin hecho" ? "explicativa o sin hecho" : r.m] = (dd[r.m === "sin hecho" ? "explicativa o sin hecho" : r.m] || 0) + 1; return; }
      var ti = e.titulo || "", txt = ti + " " + (e.detalle || ""), nm = /^nombre de/.test(e.metodo || "");
      C.push({e: e, k: r.k, t0: e.ts || 0, t1: Math.max(e.ts || 0, e.ts_ult || 0), tk: tokens(ti), loc: nm || RX_BOL.test(txt), tec: e.categoria === "tecnológica"});
    });
    C.sort(function (a, b) { return a.t0 - b.t0; });
    var CL = [];
    C.forEach(function (c) {
      var mejor = null, mj = 0;
      CL.forEach(function (h) {
        if (h.k !== c.k || c.t0 > h.t1 + 5 * DIA || c.t1 < h.t0 - 5 * DIA) return;
        var n = h.tk ? compartidos(h.tk, c.tk) : 0, dl = h.tk ? largos(h.tk, c.tk) : 0, dc = (c.e.departamentos || [])[0], cer = Math.abs(c.t0 - h.t1) <= 3 * DIA && (!h.dd || !dc || h.dd === dc), mismo = c.e.lat != null && h.lat != null && Math.abs(c.e.lat - h.lat) < .01 && Math.abs(c.e.lon - h.lon) < .01 && Math.abs(c.t0 - h.t1) <= 2 * DIA;
        if ((n >= 2 || mismo || (dl >= 1 && cer)) && n + dl + (mismo ? 2 : 0) > mj) { mj = n + dl + (mismo ? 2 : 0); mejor = h; }
      });
      if (!mejor) { mejor = {k: c.k, t0: c.t0, t1: c.t1, tk: {}, notas: [], loc: false, med: {}, fa: 0, he: 0, n: 0}; CL.push(mejor); }
      mejor.notas.push(c.e); mejor.t0 = Math.min(mejor.t0, c.t0); mejor.t1 = Math.max(mejor.t1, c.t1); Object.keys(c.tk).forEach(function (w) { mejor.tk[w] = 1; });
      mejor.loc = mejor.loc || c.loc; (c.e.medios || [c.e.fuente]).forEach(function (m) { if (m) mejor.med[m] = 1; });
      mejor.fa = Math.max(mejor.fa, (c.e.cifras || {}).fallecidos || 0); mejor.he = Math.max(mejor.he, (c.e.cifras || {}).heridos || 0); mejor.n += (c.e.cifras || {}).notas || 1;
      var co = corr(c.e);
      if (co) { mejor.lat = co.lat; mejor.lon = co.lon; mejor.d = co.d; mejor.m = true; }
      else if (/^nombre de municipio/.test(c.e.metodo || "") && c.e.lat != null && !mejor.m) { mejor.lat = +c.e.lat; mejor.lon = +c.e.lon; mejor.lug = c.e.lugar; mejor.m = true; }
      mejor.dd = mejor.dd || (c.e.departamentos || [])[0];
      var dp = (c.e.departamentos || [])[0]; if (dp && /^nombre de/.test(c.e.metodo || "")) mejor.d = mejor.d || dp;
    });
    HE = []; var sv = 0;
    CL.forEach(function (h) {
      if (!h.loc) { dd["sin vínculo con Bolivia"] += h.notas.length; return; }
      h.notas.sort(function (a, b) { return (b.cifras ? b.cifras.notas || 1 : 1) - (a.cifras ? a.cifras.notas || 1 : 1) || a.titulo.length - b.titulo.length; });
      h.titulo = h.notas[0].titulo.replace(/\s*https?:\/\/\S+/g, "").replace(/&nbsp;/g, " ").replace(/\s+/g, " ").trim(); h.url = h.notas[0].url; h.nm = Object.keys(h.med).length; h.id = "t" + (sv++);
      h.d = h.d || ((h.notas.map(function (e) { return (e.departamentos || [])[0]; }).filter(Boolean))[0]) || "";
      if (h.m && T.donde) { var mu = T.donde(h.lat, h.lon); if (mu) { h.mn = mu.n; h.d = mu.d || h.d; } }
      h.lug = h.mn ? h.mn + (h.d ? ", " + h.d : "") : (h.d ? h.d + " (departamento)" : "sin ubicar");
      h.vic = h.fa + h.he; h.s = h.fa > 0 || h.vic >= 5 ? (h.vic >= 5 ? 3 : 2) : h.he > 0 ? 1 : 0; h.enl = h.notas.slice(0, 6).map(function (e) { return {t: e.titulo.replace(/\s*https?:\/\/\S+/g, "").replace(/&nbsp;/g, " "), f: e.fuente, u: e.url}; });
      HE.push(h);
    });
    HE.sort(function (a, b) { return b.t1 - a.t1; }); DESC = dd;
  }
  function enLugar(h) { return (!LG.d || h.d === LG.d) && (!LG.m || h.mn === LG.m); }
  function enPer(h) { return st.per === 0 || h.t1 >= NOW - st.per * DIA; }
  function lista(todosTipos) { return HE.filter(function (h) { return enLugar(h) && enPer(h) && (todosTipos || !st.tipo || h.k === st.tipo); }); }

  /* ---------- tarjetas ---------- */
  function pulso() {
    var L = lista(true), cv = L.filter(function (h) { return h.vic > 0; }), fa = L.reduce(function (a, h) { return a + h.fa; }, 0), he = L.reduce(function (a, h) { return a + h.he; }, 0), ct = {}; L.forEach(function (h) { ct[h.k] = (ct[h.k] || 0) + 1; });
    var ul = L.slice().sort(function (a, b) { return b.t1 - a.t1; })[0], c2 = L.filter(function (h) { return h.nm >= 2; }).length, per = st.per ? st.per + " días" : "período disponible", h = "";
    h += tarjeta("#ff8a4c", "bolt", "Hechos detectados · " + per, fmt(L.length) + ' <small>hechos</small>', cv.length ? '<b>' + cv.length + ' con víctimas</b>: ' + fa + ' fallecido(s) y ' + he + ' herido(s) según la prensa.' : 'Ninguno con víctimas informadas.', '<div class="nota" style="margin-top:4px">Solo prensa: no hay fuente oficial abierta. Preliminar.</div>');
    h += tarjeta("#c2255c", "list", "Por tipo", top(ct, 1).length ? esc(TN[top(ct, 1)[0]].split(" o ")[0]) + ' <small>' + ct[top(ct, 1)[0]] + '</small>' : "—", top(ct, 5).length ? top(ct, 5).map(function (k) { return '<span style="display:inline-flex;align-items:center;gap:4px;margin:2px 10px 2px 0">' + M.ico(k, 16) + esc(TN[k]) + ' <b>' + ct[k] + '</b></span>'; }).join("") : 'Sin hechos en este período y lugar.', "");
    h += tarjeta("#0b7285", "clock", "Último hecho", ul ? ahora(ul.t1) : "—", ul ? '<b>' + esc(ul.titulo.slice(0, 110)) + '</b><br>' + esc(ul.lug) : 'Sin hechos.', "");
    h += tarjeta(c2 === L.length && L.length ? "#2e9e5b" : "#e08a00", "check", "Corroboración", fmt(c2) + ' <small>de ' + fmt(L.length) + ' con 2 o más medios</small>', L.length - c2 ? (L.length - c2) + ' hecho(s) con un solo medio: confianza baja hasta que otra fuente lo confirme.' : 'Todos con 2 o más medios.', '<div class="nota" style="margin-top:4px">Notas revisadas de la categoría: ' + NREV + '. Retenidas como hechos: ' + HE.reduce(function (a, x) { return a + (x.notas.filter(function (e) { return e.categoria === "tecnológica"; }).length); }, 0) + '.</div>');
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
      F.push({type: "Feature", geometry: {type: "Point", coordinates: [h.lon + r * Math.cos(a), h.lat + r * Math.sin(a)]}, properties: {id: h.id, k: h.k, s: h.s, h: Math.round((NOW - h.t1) / 36e5), t: h.titulo.slice(0, 120), l: h.lug, fa: h.fa, he: h.he, nm: h.nm, ago: ahora(h.t1), tn: TN[h.k]}});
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
      '<div class="cg"><b>Período</b>' + ch("7 días", "per", 7, st.per) + ch("30 días", "per", 30, st.per) + ch("Todo lo disponible", "per", 0, st.per) + '</div>';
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
      el.innerHTML = '<div class="xc gfi"><div class="gfi-h"><div style="display:flex;gap:10px;align-items:center">' + M.ico(h.k, 34) + '<div><h3>' + esc(TN[h.k]) + '</h3><div class="nota">' + esc(h.lug) + ' · ' + fch(h.t0) + ' · ' + ahora(h.t1) + '</div></div></div></div>' +
        '<p style="margin:8px 0"><b>' + esc(h.titulo) + '</b></p><div class="gpars">' + dato("Fallecidos", h.fa ? h.fa : "ninguno informado") + dato("Heridos", h.he ? h.he : "ninguno informado") + dato("Medios", h.nm) + dato("Notas agrupadas", h.n) + '</div>' +
        '<div class="gsec">Notas</div>' + h.enl.map(function (e) { return '<div class="nota" style="margin:4px 0"><a href="' + esc(S.urlOk(e.u)) + '" target="_blank" rel="noopener">' + esc(e.t.slice(0, 110)) + '</a> · ' + esc(e.f || "") + '</div>'; }).join("") +
        '<div class="nota" style="margin-top:8px">' + chip(h.nm >= 2 ? "Corroborado por " + h.nm + " medios" : "Un solo medio", h.nm >= 2 ? "#2e9e5b" : "#e08a00") + ' Cifras tomadas de los titulares; la prensa puede variar. <b>Ubicación = ' + (h.m ? 'centro del municipio mencionado' : 'departamento mencionado') + ', no el punto exacto:</b> por eso no se calcula población expuesta.</div></div>';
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
      (L.length ? '<table class="mlist"><tr><th title="Fecha de la primera nota detectada, no necesariamente del hecho">Fecha (1.ª nota)</th><th>Tipo</th><th>Hecho</th><th>Lugar</th><th>Víctimas</th><th>Medios</th></tr>' + L.map(function (h) {
        return '<tr data-id="' + h.id + '" style="cursor:pointer"' + (SEL && SEL.id === h.id ? ' class="sel"' : "") + '><td>' + fch(h.t0) + '</td><td>' + M.ico(h.k, 18) + ' ' + esc(TN[h.k]) + '</td><td>' + esc(h.titulo.slice(0, 120)) + '</td><td>' + esc(h.lug) + '</td><td>' + (h.vic ? '<b>' + h.fa + ' fall. / ' + h.he + ' her.</b>' : "—") + '</td><td>' + chip(h.nm + (h.nm === 1 ? " medio" : " medios"), h.nm >= 2 ? "#2e9e5b" : "#7b8794") + '</td></tr>'; }).join("") + '</table>' : '<p class="nota">Sin hechos en este período y lugar.</p>') +
      '<p class="nota" style="margin-top:8px"><b>Control de calidad del filtro:</b> de ' + NREV + ' notas clasificadas como tecnológicas se descartaron ' + (DESC["otro país"] || 0) + ' de otros países, ' + (DESC["explicativa o sin hecho"] || 0) + ' explicativas, de seguimiento o sin hecho (explosivos incautados, «colapso energético», etc.) y ' + (DESC["sin vínculo con Bolivia"] || 0) + ' sin vínculo claro con Bolivia. También se rescataron hechos de otras categorías (p. ej. incendios de edificios clasificados como antropogénicos).</p></div>';
    [].forEach.call($("tTab").querySelectorAll("tr[data-id]"), function (r) { r.onclick = function () { SEL = {id: r.dataset.id}; var h = HE.filter(function (x) { return x.id === r.dataset.id; })[0]; if (h && h.lat != null && map && map._ok) map.easeTo({center: [h.lon, h.lat], zoom: Math.max(map.getZoom(), 8), duration: 700}); detalle(); tabla(); }; });
  }
  function graficos() {
    var L = lista(), sem = 7 * DIA, nS = st.per === 7 ? 1 : 6, ks = TIPOS.map(function (t) { return t[0]; }), cat = [], dat = {}; ks.forEach(function (k) { dat[k] = []; });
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
    return '<nav class="tnav"><a href="index.html">Tablero</a><span class="tsep">›</span><b>Tipo de evento · Tecnológica</b></nav><h1 class="th">Tecnológica <small>explosiones, incendios de edificios, colapsos, derrames y accidentes industriales</small></h1>' +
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
      T = t; A = TERR.api; D = T.D; A.estilos(); X.header("modulo.html"); document.title = "Tecnológica — Sala de Situación Bolivia"; M.iniciar(T); prep();
      $("app").innerHTML = html(); if (window.EVI) EVI.panel("eviP", "tecnológica", D);
      LUGAR.init(T, $("lgBox"), LG, function () { SEL = null; dibuja(); LUGAR.ajusta(map, T, LG); });
      [].forEach.call(document.querySelectorAll(".cvw button"), function (b) { b.onclick = function () { vista(b.dataset.v); }; b.classList.toggle("on", b.dataset.v === st.v); });
      pulso(); ayuda(); controles(); detalle(); tabla(); graficos();
      map = M.crear({id: "tMap", av: "tAv", tool: "#tTool", bajo: bajo, alto: function () {}, listo: listo, refInfra: "del punto", evitar: ["td-f"]});
      PN = M.panelCapas($("tCapas"), GRUPOS, function () { capasVista(); leyenda(); }, {vista: st.v});
      leyenda();
    });
  }
  return {iniciar: iniciar, clasifica: clasifica, dbg: function () { return {HE: HE, D: D, DESC: DESC}; }};
})();
