/* Módulo por tipo de evento — indicadores, gráficos, mapa e informes propios de cada amenaza */
(function () {
  var S = SALA, X = S2, DIA = 864e5, D = {}, PER = (function () { var v = parseInt(new URLSearchParams(location.search).get("p"), 10); return v === 0 ? 36500 : (v > 0 ? v : ((new URLSearchParams(location.search).get("t") || "geológica") === "geológica" ? 30 : 1)); })(), ND = Math.max(14, Math.min(PER, 90)),
      PL = PER >= 36500 ? "todo el historial" : PER === 1 ? "24 horas" : PER === 365 ? "1 año" : PER + " días", PLU = PER >= 36500 ? "Todo el historial" : PER === 1 ? "Últimas 24 horas" : PER === 365 ? "Último año" : "Últimos " + PER + " días",
      act = function (e) { return Math.max(e.ts || 0, e.ts_ult || 0, e.ultima_nota || 0); }, T = (new URLSearchParams(location.search).get("t") || "geológica"), HOY = S.diaKey(Date.now());
  function $(i) { return document.getElementById(i); }
  function norm(t) { return String(t || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/[^a-z0-9]+/g, " ").trim(); }
  var COLN = ["#2e9e5b", "#f5b700", "#f26a1b", "#d7263d"], NIVT = ["Verde", "Amarilla", "Naranja", "Roja"];
  function nivN(t) { t = (t || "").toUpperCase(); return t === "ROJO" || t === "ROJA" ? 3 : t === "NARANJA" ? 2 : t.indexOf("AMARIL") === 0 ? 1 : t === "VERDE" ? 0 : -1; }
  var DEF = {
    "geológica": {n: "Amenazas geológicas", def: "Sismos, deslizamientos y actividad volcánica. En Bolivia la fuente oficial abierta es el Observatorio San Calixto; el sistema complementa con USGS y GDACS.", fu: ["Observatorio San Calixto", "EMSC", "USGS", "GDACS", "Prensa"]},
    "meteorológica": {n: "Amenazas meteorológicas", def: "Tormentas, granizo, heladas, vientos fuertes y temperaturas extremas. Los avisos oficiales los emite el SENAMHI; el modelo Open-Meteo solo orienta.", fu: ["SENAMHI (avisos oficiales)", "Open-Meteo (modelo)", "Prensa"]},
    "hidrológica": {n: "Amenazas hidrológicas", def: "Crecidas, desbordes e inundaciones. Avisos hidrológicos del SENAMHI y caudales previstos por el modelo GloFAS (Copernicus) en 9 puntos de grandes cuencas.", fu: ["SENAMHI (avisos hidrológicos)", "GloFAS / Copernicus (modelo)", "Prensa"]},
    "climatológica": {n: "Amenazas climatológicas", def: "Sequía, incendios forestales y variabilidad climática. Focos de calor por satélite (NASA FIRMS) y sequía con el índice SPI (método OMM).", fu: ["NASA FIRMS", "INPE (GOES, 10 min)", "SPI / ERA5", "SENAMHI (propensión)", "NASA EONET", "Prensa"]},
    "biológica": {n: "Amenazas biológicas (salud)", def: "Brotes, epidemias, zoonosis e intoxicaciones. Se separa la vigilancia oficial (OPS, OMS, Ministerio de Salud y Deportes) de las notas de prensa, que son preliminares.", fu: ["OPS / OMS", "ECDC (Europa)", "Ministerio de Salud y Deportes", "Prensa (aparte)"]},
    "tecnológica": {n: "Amenazas tecnológicas", def: "Derrames, explosiones, incendios de edificios, colapsos de infraestructura. No existe fuente oficial abierta: se detecta por prensa y requiere verificación.", fu: ["Prensa boliviana"]},
    "salud": {n: "Impacto en salud: víctimas de todos los tipos de evento", def: "Mortalidad, morbilidad y novedades de los hechos que comprometen la salud humana (accidentes de tránsito y otros hechos con víctimas). Son los mismos hechos de Antropogénica/Tecnológica, vistos desde la salud; no se duplican. Fuente: prensa boliviana triangulada; no sustituye el registro de Policía, SUMA 161 o el SNIS.", fu: ["Prensa boliviana (triangulada)", "Fotografías de los medios, con crédito"]},
    "antropogénica": {n: "Amenazas antropogénicas", def: "Hechos causados por la actividad humana: conflictos, bloqueos, violencia y accidentes. Los accidentes con víctimas tienen su propio módulo de Salud humana.", fu: ["Prensa boliviana", "GDELT"]}
  };
  var CDEF = DEF[T] || DEF["geológica"], COL = T === "salud" ? "#c62828" : (S.COLCAT[T] || "#1d6fb8");
  X.header("modulo.html");
  [].forEach.call(document.querySelectorAll(".tn"), function (a) { if (decodeURIComponent((a.getAttribute("href") || "").split("t=")[1] || "") === T) a.classList.add("on"); });

  /* ---------- utilidades ---------- */
  function dias(n) { var o = []; for (var i = n - 1; i >= 0; i--) o.push(S.diaKey(Date.now() - i * DIA)); return o; }
  function contar(arr, kf) { var o = {}; arr.forEach(function (x) { var ks = [].concat(kf(x)); ks.forEach(function (k) { if (k != null && k !== "") o[k] = (o[k] || 0) + 1; }); }); return o; }
  function topK(o, n, asc) { var k = Object.keys(o).sort(function (a, b) { return o[b] - o[a]; }).slice(0, n); return asc ? k.reverse() : k; }
  function barH(id, o, color, n) { var k = topK(o, n || 12, true); X.chart(id, {tooltip: {trigger: "axis", axisPointer: {type: "shadow"}}, grid: {left: 120, right: 30, top: 8, bottom: 18}, xAxis: {type: "value", minInterval: 1}, yAxis: {type: "category", data: k.length ? k : ["Sin datos"], axisLabel: {width: 110, overflow: "truncate"}}, series: [{type: "bar", data: k.map(function (x) { return o[x]; }), itemStyle: {color: color, borderRadius: [0, 5, 5, 0]}, label: {show: true, position: "right"}}]}); }
  function barDia(id, arr, tsf, n, color) { var ks = dias(n), c = contar(arr, function (x) { return S.diaKey(tsf(x)); }); X.chart(id, {tooltip: {trigger: "axis"}, grid: {left: 34, right: 10, top: 14, bottom: 28}, xAxis: {type: "category", data: ks.map(function (k) { return k.slice(5); })}, yAxis: {type: "value", minInterval: 1}, series: [{type: "bar", data: ks.map(function (k) { return c[k] || 0; }), itemStyle: {color: color, borderRadius: [4, 4, 0, 0]}}]}); }
  function pie(id, o, colors) { X.chart(id, {tooltip: {trigger: "item"}, legend: {bottom: 0}, series: [{type: "pie", radius: ["42%", "70%"], center: ["50%", "44%"], itemStyle: {borderRadius: 5, borderColor: X.css("--card"), borderWidth: 2}, label: {formatter: "{b}: {c}"}, data: Object.keys(o).map(function (k) { return {name: k, value: o[k], itemStyle: colors && colors[k] ? {color: colors[k]} : undefined}; })}]}); }
  function kpi(l, v, d, col, ic) { return '<div class="card kpi" style="--k:' + col + '"><div class="ic" style="color:' + col + '">' + X.ic(ic) + '</div><div class="l">' + l + '</div><div class="v">' + v + '</div><div class="d">' + d + '</div></div>'; }
  /* Antropogénica, Tecnológica y Salud leen los hechos del motor único (hechos.json: clasificador de aprendizaje automático + agrupación + triangulación);
     si ese archivo no está disponible se usa la clasificación anterior de eventos_unificados */
  function evBase() { return D.hx && (T === "antropogénica" || T === "tecnológica" || T === "salud") ? D.hx : D.ev; }
  var SUBM = {"tránsito": "Accidente de tránsito", "bloqueo": "Conflicto / bloqueo", "conflicto": "Conflicto / bloqueo"};
  function adaptarHechos(HD) {
    if (!HD || !HD.hechos) return null;
    return HD.hechos.map(function (h) {
      return {id: h.id, titulo: h.ti, ts: h.ts, ts_ult: h.tu, ultima_nota: h.tu, categoria: h.t, tipo: SUBM[h.s] || undefined, departamentos: h.d || [], lugar: h.lu, lus: h.lus, lat: h.la, lon: h.lo, url: h.u,
        cifras: {fallecidos: h.fal || 0, heridos: h.her || 0, familias: h.fam || 0, notas: h.n || 1}, medios: h.md || [], fuente: (h.md || [])[0] || "", origen: "prensa", oficial: !!h.of, nivel: h.nv, nivel_txt: h.nt,
        confianza: {nivel: h.nc || "Baja", fuentes_independientes: h.fi || 1, puntaje: h.pu}, nc: h.nc, co: h.co || [], pr: h.pr, imagen: h.im || "", imagen_medio: h.imc || "", enlaces: h.en || []};
    });
  }
  function evs(f) { return evBase().filter(function (e) { return e.categoria === T && f(e); }); }
  function card(t, cap, id, cls, extra) { return '<div class="card"><h2>' + t + '</h2>' + (cap ? '<div class="cap">' + cap + '</div>' : '') + (extra || '') + '<div class="ch ' + (cls || "s") + '" id="' + id + '"></div></div>'; }
  function lista(arr, max) {
    return arr.slice(0, max || 12).map(function (e) {
      var im = e.imagen ? '<img class="alth" loading="lazy" referrerpolicy="no-referrer" src="' + S.esc(e.imagen) + '" alt="" onerror="this.remove()">' : '', nm = (e.medios || []).length;
      return '<a class="alert" href="evento.html?id=' + encodeURIComponent(e.id) + '" style="--c:' + (e.nivel != null ? COLN[Math.min(3, e.nivel)] : COL) + ';color:inherit;text-decoration:none">' + im + '<div style="flex:1;min-width:0"><div class="t">' + S.esc(e.titulo) + '</div><div class="m">' + (S.viene(e.ts, act(e)) ? "desde el " + S.diaMes(e.ts) + " · última nota " : "") + S.fecha(act(e)) + ' · ' + S.esc(e.lugar || (e.departamentos || []).join(", ") || "Bolivia") + ' · ' + (nm > 1 ? nm + " medios" : S.esc(S.ORIGEN[e.origen] || e.origen)) + '</div></div>' + X.confBadge(e) + '</a>';
    }).join("") || '<p class="nota">Sin hechos en este período.</p>';
  }
  function avisosSen() { return (((D.senamhi_alertas || {}).alertas) || []).map(function (a) { a._t = a.tipo || (/HIDROL/i.test(a.titulo || "") ? "hidrológica" : "meteorológica"); a._n = nivN(a.nivel); a._v = (a.fin || "9999") >= HOY; return a; }); }
  /* un solo control plegable para todas las capas y herramientas: el mapa queda despejado */
  function dock(m) {
    var c = m.getContainer(), parts = [].slice.call(c.children).filter(function (el) { return el.classList && (el.classList.contains("mctrl") || (el.classList.contains("mtools") && !el.classList.contains("mtime"))); });
    if (!parts.length) return;
    var w = document.createElement("div"); w.className = "mdock", b = document.createElement("button"), body = document.createElement("div");
    b.type = "button"; b.className = "mdock-b"; b.setAttribute("aria-expanded", "false"); b.innerHTML = X.ic("list") + '<span>Capas y mapa base</span>'; body.className = "mdock-body";
    parts.forEach(function (p) { p.classList.add("in-dock"); body.appendChild(p); });
    b.onclick = function () { var o = w.classList.toggle("open"); b.setAttribute("aria-expanded", o ? "true" : "false"); b.lastChild.textContent = o ? "Ocultar capas" : "Capas y mapa base"; };
    w.appendChild(b); w.appendChild(body); c.appendChild(w);
  }
  function mapa(id, fn, alto) {
    var osc = document.documentElement.getAttribute("data-theme") === "dark", sat = T === "climatológica";
    var src = sat ? {type: "raster", tiles: ["https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"], tileSize: 256, maxzoom: 17, attribution: "Imagen satelital © Esri, Maxar, Earthstar Geographics"} : {type: "raster", tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"], tileSize: 256, maxzoom: 19, attribution: "© OpenStreetMap"};
    var calles = (T === "antropogénica" || T === "tecnológica" || T === "salud"), op = sat ? 1 : calles ? (osc ? .75 : 1) : (osc ? .5 : .75);
    var VEC = typeof BASEVEC !== "undefined", srcs = {base: src}, caps = [{id: "bg", type: "background", paint: {"background-color": X.css("--soft")}}, {id: "base", type: "raster", source: "base", paint: {"raster-opacity": op, "raster-brightness-max": (osc && !sat) ? (calles ? .7 : .42) : 1, "raster-saturation": (osc && !sat && !calles) ? -.4 : 0}}];
    /* «Calles» = base vectorial (ríos, caminos y nombres nítidos, sin los límites propios de OSM que se superponían a los de la Sala) */
    if (VEC) { srcs.ofm = BASEVEC.fuente; BASEVEC.capas(osc).forEach(function (l) { if (l.type === "background") return; l.layout = l.layout || {}; l.layout.visibility = calles ? "visible" : "none"; caps.push(l); }); caps[1].layout = {visibility: calles ? "none" : "visible"}; }
    var m = new maplibregl.Map({container: id, style: {version: 8, glyphs: VEC ? BASEVEC.glyphs : undefined, sources: srcs, layers: caps}, bounds: [[-69.9, -23.1], [-57.2, -9.4]], fitBoundsOptions: {padding: 8}, attributionControl: {compact: true}});
    m.addControl(new maplibregl.NavigationControl({showCompass: false}), "top-right");
    /* arranca con el estilo cargado (no espera las teselas del mapa base: si el servidor de mapas falla, los límites y capas del módulo se dibujan igual) */
    (function (go) { var u = 0, f = function () { if (!u) { u = 1; go(); } }; m.on("load", f); m.once("style.load", f); })(function () {
      m.addSource("dep", {type: "geojson", data: D.geoDep || {type: "FeatureCollection", features: []}});
      m.addSource("mun", {type: "geojson", data: D.geoMun || {type: "FeatureCollection", features: []}});
      fn(m);
      /* límites con la jerarquía común del sistema (ver base_vec.js): departamento = sólida media, municipio = sólida fina; ambos desde el zoom inicial */
      var KL = VEC ? BASEVEC.colores(osc) : {limDep: osc ? "#efeaff" : "#1d1440", limMun: osc ? "#c4b8f0" : "#3b2d6b"}, zz = function (a, b, c) { return ["interpolate", ["linear"], ["zoom"], 3, a, 7, b, 11, c]; };
      m.addLayer({id: "dep-line", type: "line", source: "dep", layout: {"line-join": "round"}, paint: {"line-color": sat ? "#ffffff" : KL.limDep, "line-width": zz(1.3, 1.9, 2.6), "line-opacity": 1}});
      m.addLayer({id: "m-l", type: "line", source: "mun", paint: {"line-color": sat ? "#ffffff" : KL.limMun, "line-width": zz(.55, .8, 1.2), "line-opacity": zz(.5, .75, .9)}}, "dep-line");
      /* contorno del país: una sola línea, de los mismos datos que los límites (ya no sale además del mapa base) */
      if (D.geoPais) {
        m.addSource("pais", {type: "geojson", data: D.geoPais}); var lyP = {"line-cap": "round", "line-join": "round"};
        m.addLayer({id: "p-h", type: "line", source: "pais", layout: lyP, paint: {"line-color": sat ? "rgba(0,0,0,.45)" : osc ? "rgba(5,10,20,.7)" : "rgba(255,255,255,.75)", "line-width": zz(3.4, 5.6, 9)}});
        m.addLayer({id: "p-l", type: "line", source: "pais", layout: lyP, paint: {"line-color": sat ? "#ffffff" : osc ? "#f3efff" : "#241a47", "line-width": zz(1.5, 2.8, 4.8)}});
      }
      try { m.addLayer({id: "mun-hit", type: "fill", source: "mun", paint: {"fill-color": "#000", "fill-opacity": 0}}); var hp = new maplibregl.Popup({closeButton: false, closeOnClick: false, className: "hovpop", offset: 6}); m.on("mousemove", "mun-hit", function (e) { var q = e.features[0].properties; hp.setLngLat(e.lngLat).setHTML("<b>" + S.esc(q.n) + "</b> · " + S.esc(q.d) + (VEC && cur === "calles" ? BASEVEC.htmlLineas(m, e.point, osc) : "")).addTo(m); }); m.on("mouseleave", "mun-hit", function () { hp.remove(); }); } catch (x) { console.error("hover", x); }
      if (VEC) { try { BASEVEC.control(m, osc); } catch (x) { console.error("leyenda de líneas", x); } }
      try { herramientas(m, id); } catch (x) { console.error("herramientas", x); }
      try { dock(m); } catch (x) { console.error("dock", x); }
    });
    function pop(capa, f) { m.on("click", capa, function (e) { new maplibregl.Popup().setLngLat(e.lngLat).setHTML('<div class="pop">' + f(e.features[0].properties) + '</div>').addTo(m); }); m.on("mouseenter", capa, function () { m.getCanvas().style.cursor = "pointer"; }); m.on("mouseleave", capa, function () { m.getCanvas().style.cursor = ""; }); }
    m.pop = pop; (window.__mapas = window.__mapas || {})[id] = m; return m;
  }

  /* ---------- herramientas de mapa: mapa base, desglose municipal y vista 3D ---------- */
  var ESRI = function (n) { return "https://server.arcgisonline.com/ArcGIS/rest/services/" + n + "/MapServer/tile/{z}/{y}/{x}"; };
  var BASES = {calles: {n: "Calles, ríos y caminos", t: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"], o: 1, b: 1, s: 0}, claro: {n: "Claro (contexto)", t: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"], o: .6, b: 1, s: -.2},
    sat: {n: "Satélite (Esri)", t: [ESRI("World_Imagery")], o: 1, b: 1, s: 0}, topo: {n: "Topográfico (Esri)", t: [ESRI("World_Topo_Map")], o: 1, b: 1, s: 0}, relieve: {n: "Relieve sombreado", t: [ESRI("Elevation/World_Hillshade")], o: 1, b: 1, s: 0}, oscuro: {n: "Oscuro", t: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"], o: .5, b: .42, s: -.4}};
  var BASE_DEF = {"geológica": "topo", "meteorológica": "claro", "hidrológica": "topo", "climatológica": "sat", "biológica": "claro", "tecnológica": "calles", "antropogénica": "calles", "salud": "calles"};
  function puntosTipo() {
    var P = [];
    try {
      if (T === "geológica") ((D.sismos_oficiales || {}).sismos || []).forEach(function (s) { if (s.ts > Date.now() - PER * DIA) P.push([s.lon, s.lat, 1]); });
      if (T === "climatológica") { var fp = D.focos_puntos || {}; (fp.puntos || []).forEach(function (p) { P.push([p[1], p[0], 1]); }); }
      evBase().forEach(function (e) { if (e.lat != null && e.lon != null && (e.categoria === T || (T === "salud" && e.cifras && (e.cifras.fallecidos || e.cifras.heridos))) && act(e) > Date.now() - PER * DIA && e.origen !== "modelo" && T !== "geológica" && T !== "climatológica") P.push([e.lon, e.lat, 1]); });
    } catch (x) {}
    return P;
  }
  function herramientas(m, id) {
    var cont = m.getContainer(), q = new URLSearchParams(location.search), osc = document.documentElement.getAttribute("data-theme") === "dark";
    var cur = q.get("b") && BASES[q.get("b")] ? q.get("b") : (BASE_DEF[T] || "calles");
    function base(k) {
      var b = BASES[k]; cur = k; m.getSource("base").setTiles(b.t);
      m.setPaintProperty("base", "raster-opacity", b.o); m.setPaintProperty("base", "raster-brightness-max", b.b); m.setPaintProperty("base", "raster-saturation", b.s);
      var sat = (k === "sat" || k === "oscuro"), vec = typeof BASEVEC !== "undefined" && k === "calles";
      if (typeof BASEVEC !== "undefined") { m.getStyle().layers.forEach(function (l) { if (l.id.indexOf(BASEVEC.pre) === 0) m.setLayoutProperty(l.id, "visibility", vec ? "visible" : "none"); }); m.setLayoutProperty("base", "visibility", vec ? "none" : "visible"); }
      var cd = sat ? "#ffffff" : osc ? "#efeaff" : "#1d1440", cm = sat ? "#ffffff" : osc ? "#c4b8f0" : "#3b2d6b";
      if (m.getLayer("dep-line")) m.setPaintProperty("dep-line", "line-color", cd); if (m.getLayer("m-l")) m.setPaintProperty("m-l", "line-color", cm); if (m.getLayer("p-l")) { m.setPaintProperty("p-l", "line-color", sat ? "#ffffff" : osc ? "#f3efff" : "#241a47"); m.setPaintProperty("p-h", "line-color", sat ? "rgba(0,0,0,.45)" : osc ? "rgba(5,10,20,.7)" : "rgba(255,255,255,.75)"); }
      capasRef(); [].forEach.call(cont.querySelectorAll("input[data-l=rio],input[data-l=via]"), function (x) { x.disabled = !vec; x.parentNode.title = vec ? "" : "Disponible con el mapa base «Calles, ríos y caminos»"; });
    }
    /* capas de referencia opcionales (departamentos, municipios, ríos y carreteras); el estado lo guarda la propia casilla */
    var GR = typeof BASEVEC !== "undefined" ? {rio: BASEVEC.grupos.rios, via: BASEVEC.grupos.vias} : {rio: [], via: []};
    function capasRef() {
      var q = function (k) { var x = cont.querySelector("input[data-l=" + k + "]"); return !x || x.checked; }, vec = typeof BASEVEC !== "undefined" && cur === "calles";
      if (m.getLayer("dep-line")) m.setLayoutProperty("dep-line", "visibility", q("dep") ? "visible" : "none");
      if (m.getLayer("m-l")) m.setLayoutProperty("m-l", "visibility", q("mun") ? "visible" : "none");
      if (typeof BASEVEC === "undefined") return;
      ["rio", "via"].forEach(function (k) { GR[k].forEach(function (i) { var id = BASEVEC.pre + i; if (m.getLayer(id)) m.setLayoutProperty(id, "visibility", vec && q(k) ? "visible" : "none"); }); });
    }
    var cnt = null;
    function conteo() {
      if (cnt) return cnt; var c = {}; puntosTipo().forEach(function (p) { var k = munDe(p[0], p[1]); if (k) c[k] = (c[k] || 0) + 1; });
      var g = geoCopia(D.geoMun), mx = 1; g.features.forEach(function (f) { var v = c[f.properties.n + " (" + f.properties.d + ")"] || 0; f.properties.v = v; mx = Math.max(mx, v); });
      return cnt = {g: g, mx: mx, n: Object.keys(c).length};
    }
    function desglose(on) {
      ["mt-f", "mt-l"].forEach(function (i) { if (m.getLayer(i)) m.removeLayer(i); }); if (m.getSource("mt")) m.removeSource("mt"); ((m.__labs || {}).mt || []).forEach(function (mk) { mk.remove(); }); if (m.__labs) m.__labs.mt = [];
      if (!on) return;
      var c = conteo(); m.addSource("mt", {type: "geojson", data: c.g});
      m.addLayer({id: "mt-f", type: "fill", source: "mt", paint: {"fill-color": ["interpolate", ["linear"], ["get", "v"], 0, "rgba(0,0,0,0)", 1, "#ffe9b0", 1 + c.mx * .5, COL, 1 + c.mx, "#3a0a1e"], "fill-opacity": ["case", [">", ["get", "v"], 0], .7, 0]}}, "dep-line");
      m.addLayer({id: "mt-l", type: "line", source: "mt", paint: {"line-color": "#5b6b82", "line-width": .8, "line-opacity": .8}}, "dep-line");
      etiquetas(m, "mt", c.g, "");
      m.on("click", "mt-f", function (e) { var p = e.features[0].properties; new maplibregl.Popup().setLngLat(e.lngLat).setHTML('<div class="pop"><b>' + S.esc(p.n) + '</b>' + S.esc(p.d) + '<br>' + p.v + ' registro(s) en ' + PL + '</div>').addTo(m); });
    }
    var d = document.createElement("div"); d.className = "mtools";
    d.innerHTML = '<label>Mapa base <select data-r="b">' + Object.keys(BASES).map(function (k) { return '<option value="' + k + '"' + (k === cur ? " selected" : "") + '>' + BASES[k].n + '</option>'; }).join("") + '</select></label>';
    d.innerHTML += '<div class="mck"><b>Capas</b>' + [["dep", "Departamentos"], ["mun", "Municipios"], ["rio", "Ríos"], ["via", "Carreteras"]].map(function (x) { return '<label class="ck"><input type="checkbox" data-l="' + x[0] + '" checked> ' + x[1] + '</label>'; }).join("") + '</div>';
    cont.appendChild(d); d.addEventListener("change", function (e) { var r = e.target.dataset.r; if (r === "b") base(e.target.value); else if (e.target.dataset.l) capasRef(); });
    setTimeout(function () { base(cur); }, 0);

    if (T === "geológica") {
      var G = document.createElement("div"); G.className = "mtools mctx";
      G.innerHTML = '<b>Contexto</b><label class="ck"><input type="checkbox" data-c="lab"> Nombres de lugares</label><label class="ck"><input type="checkbox" data-c="pla"> Placas tectónicas</label><label class="ck"><input type="checkbox" data-c="pob"> Densidad de población</label><label class="ck"><input type="checkbox" data-c="usgs"> Alertas USGS (PAGER / sentido)</label>';
      cont.appendChild(G);
      var ant = function () { return m.getLayer("mt-f") ? "mt-f" : "dep-line"; };
      var on = {
        lab: function (v) { if (v) { m.addSource("c-lab", {type: "raster", tiles: [ESRI("Reference/World_Boundaries_and_Places")], tileSize: 256, maxzoom: 17}); m.addLayer({id: "c-lab", type: "raster", source: "c-lab"}); } else { if (m.getLayer("c-lab")) m.removeLayer("c-lab"); if (m.getSource("c-lab")) m.removeSource("c-lab"); } },
        pob: function (v) { if (v) { m.addSource("c-pob", {type: "raster", tiles: ["https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/GPW_Population_Density_2020/default/GoogleMapsCompatible_Level7/{z}/{y}/{x}.png"], tileSize: 256, maxzoom: 7, attribution: "SEDAC/CIESIN GPW v4 vía NASA GIBS"}); m.addLayer({id: "c-pob", type: "raster", source: "c-pob", paint: {"raster-opacity": .62}}, "dep-line"); } else { if (m.getLayer("c-pob")) m.removeLayer("c-pob"); if (m.getSource("c-pob")) m.removeSource("c-pob"); } },
        pla: function (v) {
          if (!v) { if (m.getLayer("c-pla")) m.removeLayer("c-pla"); if (m.getSource("c-pla")) m.removeSource("c-pla"); return; }
          fetch("https://raw.githubusercontent.com/fraxen/tectonicplates/master/GeoJSON/PB2002_boundaries.json").then(function (r) { return r.json(); }).then(function (g) {
            if (m.getSource("c-pla")) return; m.addSource("c-pla", {type: "geojson", data: g});
            m.addLayer({id: "c-pla", type: "line", source: "c-pla", paint: {"line-color": "#e11d48", "line-width": 2.4, "line-dasharray": [2, 1.2]}}, "dep-line");
            m.on("click", "c-pla", function (e) { new maplibregl.Popup().setLngLat(e.lngLat).setHTML('<div class="pop"><b>Límite de placas</b>' + S.esc(String(e.features[0].properties.Name || "").replace(/-/g, " – ")) + '<br><span class="nota">Bird (2003), PB2002</span></div>').addTo(m); });
          }).catch(function () { G.querySelector('[data-c="pla"]').checked = false; });
        },
        usgs: function (v) {
          if (!v) { ["c-us"].forEach(function (i) { if (m.getLayer(i)) m.removeLayer(i); }); if (m.getSource("c-us")) m.removeSource("c-us"); return; }
          var ini = new Date(Date.now() - Math.max(PER, 7) * DIA).toISOString().slice(0, 10);
          fetch("https://earthquake.usgs.gov/fdsnws/event/1/query?format=geojson&minlatitude=-27&maxlatitude=-5&minlongitude=-74&maxlongitude=-52&minmagnitude=3.5&orderby=time&limit=400&starttime=" + ini).then(function (r) { return r.json(); }).then(function (g) {
            if (m.getSource("c-us")) return; m.addSource("c-us", {type: "geojson", data: g});
            m.addLayer({id: "c-us", type: "circle", source: "c-us", paint: {"circle-radius": ["interpolate", ["linear"], ["get", "mag"], 3, 5, 7, 22], "circle-color": ["match", ["get", "alert"], "green", "#2e9e5b", "yellow", "#f5b700", "orange", "#f26a1b", "red", "#d7263d", "#8b95a5"], "circle-opacity": .78, "circle-stroke-color": ["case", [">", ["coalesce", ["get", "felt"], 0], 0], "#111", "#fff"], "circle-stroke-width": ["case", [">", ["coalesce", ["get", "felt"], 0], 0], 2.4, 1]}}, "dep-line");
            m.on("click", "c-us", function (e) { var p = e.features[0].properties; new maplibregl.Popup().setLngLat(e.lngLat).setHTML('<div class="pop"><b>USGS M ' + p.mag + '</b>' + S.esc(p.place || "") + '<br>' + new Date(p.time).toLocaleString("es-BO", {timeZone: "America/La_Paz"}) + '<br>Alerta PAGER: ' + (p.alert || "sin alerta") + ' · reportes «lo sentí»: ' + (p.felt || 0) + '<br><a href="' + p.url + '" target="_blank" rel="noopener">Ver en USGS</a></div>').addTo(m); });
          }).catch(function () { G.querySelector('[data-c="usgs"]').checked = false; });
        }
      };
      G.addEventListener("change", function (e) { var c = e.target.dataset.c; if (c && on[c]) on[c](e.target.checked); });
    }

    if (T === "meteorológica") {
      var W = document.createElement("div"); W.className = "mtools mctx";
      W.innerHTML = '<b>Capas del tiempo</b><label class="ck"><input type="checkbox" data-w="viento"> Viento animado</label><label class="ck"><input type="checkbox" data-w="nubes"> Nubes (GOES-East)</label><label class="ck"><input type="checkbox" data-w="lluvia"> Lluvia (IMERG, NASA)</label><label class="ck"><input type="checkbox" data-w="pron"> Pronóstico al tocar el mapa</label><a class="nota" target="_blank" rel="noopener" href="https://www.windy.com/-16.5/-64.6?-16.5,-64.6,5">Abrir en Windy ↗</a>';
      cont.appendChild(W);
      /* viento animado: partículas sobre una grilla Open-Meteo (modelo; no es observación) */
      var VT = {raf: 0, cv: null, grid: null};
      var NIVV = {"": ["Superficie (10 m)", "10m", "wind_speed_10m", "wind_direction_10m"], "850": ["850 hPa (~1,5 km)", "850", "wind_speed_850hPa", "wind_direction_850hPa"], "700": ["700 hPa (~3 km)", "700", "wind_speed_700hPa", "wind_direction_700hPa"], "500": ["500 hPa (~5,5 km)", "500", "wind_speed_500hPa", "wind_direction_500hPa"]};
      function gridViento() {
        if (VT.data) return Promise.resolve(VT.data);
        var la = [], lo = [], NL = 8, NO = 8; for (var i = 0; i < NL; i++) la.push(-23 + i * (13.6 / (NL - 1))); for (var j = 0; j < NO; j++) lo.push(-70 + j * (13.4 / (NO - 1)));
        var LA = [], LO = []; la.forEach(function (a) { lo.forEach(function (o) { LA.push(a.toFixed(2)); LO.push(o.toFixed(2)); }); });
        var ck = "viento_v2_" + new Date().toISOString().slice(0, 13);
        try { var c = sessionStorage.getItem(ck); if (c) { VT.data = JSON.parse(c); return Promise.resolve(VT.data); } } catch (x) {}
        var vars = []; Object.keys(NIVV).forEach(function (k) { vars.push(NIVV[k][2], NIVV[k][3]); });
        return fetch("https://api.open-meteo.com/v1/forecast?latitude=" + LA.join(",") + "&longitude=" + LO.join(",") + "&hourly=" + vars.join(",") + "&forecast_days=3&timezone=America%2FLa_Paz&wind_speed_unit=kmh").then(function (r) { return r.json(); }).then(function (a) {
          a = [].concat(a); var D_ = {la: la, lo: lo, t: a[0].hourly.time, sp: {}, dr: {}};
          Object.keys(NIVV).forEach(function (k) { D_.sp[k] = a.map(function (p) { return p.hourly[NIVV[k][2]]; }); D_.dr[k] = a.map(function (p) { return p.hourly[NIVV[k][3]]; }); });
          try { sessionStorage.setItem(ck, JSON.stringify(D_)); } catch (x) {}
          return VT.data = D_;
        });
      }
      function campoViento(D_, h, k) {
        var u = [], v = []; D_.sp[k].forEach(function (arr, i) { var sp = arr[h] == null ? 0 : arr[h], d = (D_.dr[k][i][h] || 0) * Math.PI / 180; u.push(-sp * Math.sin(d)); v.push(-sp * Math.cos(d)); });
        return {la: D_.la, lo: D_.lo, u: u, v: v};
      }
      function muestra(g, lon, lat) {
        var fy = (lat - g.la[0]) / (g.la[g.la.length - 1] - g.la[0]) * (g.la.length - 1), fx = (lon - g.lo[0]) / (g.lo[g.lo.length - 1] - g.lo[0]) * (g.lo.length - 1);
        if (fy < 0 || fx < 0 || fy > g.la.length - 1 || fx > g.lo.length - 1) return null;
        var y0 = Math.floor(fy), x0 = Math.floor(fx), y1 = Math.min(y0 + 1, g.la.length - 1), x1 = Math.min(x0 + 1, g.lo.length - 1), ty = fy - y0, tx = fx - x0, N = g.lo.length;
        function bi(A) { return (A[y0 * N + x0] * (1 - tx) + A[y0 * N + x1] * tx) * (1 - ty) + (A[y1 * N + x0] * (1 - tx) + A[y1 * N + x1] * tx) * ty; }
        return [bi(g.u), bi(g.v)];
      }
      function viento(on) {
        if (!on) { cancelAnimationFrame(VT.raf); clearInterval(VT.pl); if (VT.cv) { VT.cv.remove(); VT.cv = null; } if (VT.bar) { VT.bar.remove(); VT.bar = null; } return; }
        gridViento().then(function (D_) {
          var ahora = new Date(Date.now() - 4 * 36e5).toISOString().slice(0, 13), h0 = Math.max(0, D_.t.findIndex(function (t) { return t.slice(0, 13) >= ahora; }));
          var hh = h0, kk = "";
          VT.g = campoViento(D_, hh, kk);
          var cv = document.createElement("canvas"); cv.style.cssText = "position:absolute;inset:0;pointer-events:none;z-index:3"; cont.appendChild(cv); VT.cv = cv;
          var DIAS_ = ["dom", "lun", "mar", "mié", "jue", "vie", "sáb"];
          var bar = document.createElement("div"); bar.className = "mtools mtime"; VT.bar = bar;
          bar.innerHTML = '<button type="button" class="btn s" data-t="play">▶</button><input type="range" min="0" max="' + (D_.t.length - 1) + '" value="' + hh + '" data-t="r"><b data-t="lb"></b><select data-t="niv">' + Object.keys(NIVV).map(function (k) { return '<option value="' + k + '">' + NIVV[k][0] + '</option>'; }).join("") + '</select><span class="mleg"><i></i> 0 · 8 · 18 · 30+ km/h</span>';
          cont.appendChild(bar);
          function etiqueta() { var t = D_.t[hh], d = new Date(t + ":00"); bar.querySelector('[data-t="lb"]').textContent = DIAS_[d.getDay()] + " " + t.slice(8, 10) + "/" + t.slice(5, 7) + " " + t.slice(11, 16) + " (hora Bolivia)" + (hh === h0 ? " · ahora" : ""); }
          function pon(h) { hh = h; VT.g = campoViento(D_, hh, kk); bar.querySelector('[data-t="r"]').value = hh; etiqueta(); }
          bar.addEventListener("input", function (e) { if (e.target.dataset.t === "r") pon(+e.target.value); });
          bar.addEventListener("change", function (e) { if (e.target.dataset.t === "niv") { kk = e.target.value; pon(hh); } });
          bar.querySelector('[data-t="play"]').onclick = function () { var b = this; if (VT.pl) { clearInterval(VT.pl); VT.pl = 0; b.textContent = "▶"; return; } b.textContent = "⏸"; VT.pl = setInterval(function () { pon(hh + 1 >= D_.t.length ? 0 : hh + 1); }, 700); };
          etiqueta();
          var ctx, w, h, P = [];
          function dim() { var r = cont.getBoundingClientRect(); w = cv.width = r.width; h = cv.height = r.height; ctx = cv.getContext("2d"); ctx.clearRect(0, 0, w, h); }
          function nace(p) { p.x = Math.random() * w; p.y = Math.random() * h; p.vida = 40 + Math.random() * 60; return p; }
          dim(); for (var i = 0; i < 1100; i++) P.push(nace({}));
          m.on("move", function () { if (VT.cv) ctx.clearRect(0, 0, w, h); }); window.addEventListener("resize", dim);
          function paso() {
            if (!VT.cv) return;
            ctx.globalCompositeOperation = "destination-out"; ctx.fillStyle = "rgba(0,0,0,.07)"; ctx.fillRect(0, 0, w, h); ctx.globalCompositeOperation = "source-over"; ctx.lineWidth = 1.3;
            P.forEach(function (p) {
              var ll = m.unproject([p.x, p.y]), uv = muestra(VT.g, ll.lng, ll.lat); if (!uv || --p.vida < 0) { nace(p); return; }
              var sp = Math.hypot(uv[0], uv[1]), nx = p.x + uv[0] * .055, ny = p.y - uv[1] * .055;
              ctx.strokeStyle = sp < 8 ? "rgba(70,130,200,.85)" : sp < 18 ? "rgba(40,160,120,.9)" : sp < 30 ? "rgba(235,170,20,.95)" : "rgba(215,38,61,.95)";
              ctx.beginPath(); ctx.moveTo(p.x, p.y); ctx.lineTo(nx, ny); ctx.stroke(); p.x = nx; p.y = ny;
            });
            VT.raf = requestAnimationFrame(paso);
          }
          paso();
        }).catch(function () { W.querySelector('[data-w="viento"]').checked = false; });
      }
      /* capas raster de la NASA (GIBS) */
      function gibsCapa(id, capa, ext, nivel, op, sub) {
        return function (v) {
          if (!v) { if (m.getLayer(id)) m.removeLayer(id); if (m.getSource(id)) m.removeSource(id); return; }
          var t = sub ? new Date(Math.floor((Date.now() - 50 * 60e3) / 6e5) * 6e5).toISOString().slice(0, 19) + "Z" : new Date(Date.now() - 36e5 * 30).toISOString().slice(0, 10);
          m.addSource(id, {type: "raster", tiles: ["https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/" + capa + "/default/" + t + "/GoogleMapsCompatible_Level" + nivel + "/{z}/{y}/{x}." + ext], tileSize: 256, maxzoom: nivel, attribution: "NASA GIBS / EOSDIS"});
          m.addLayer({id: id, type: "raster", source: id, paint: {"raster-opacity": op}}, "dep-line");
        };
      }
      /* pronóstico del punto (modelo Open-Meteo) */
      var PF = {on: false, mk: null, box: null, ll: null};
      function pronostico(ll) {
        PF.ll = ll; if (PF.mk) PF.mk.remove(); PF.mk = new maplibregl.Marker({color: "#1d6fb8"}).setLngLat(ll).addTo(m);
        if (!PF.box) { PF.box = document.createElement("div"); PF.box.className = "mfor"; cont.appendChild(PF.box); }
        var mod = (PF.box.querySelector("select") || {}).value || "";
        PF.box.innerHTML = '<div class="mfh"><b>Pronóstico del punto</b><button type="button" class="mfx">×</button></div><div class="nota">Cargando…</div>';
        PF.box.querySelector(".mfx").onclick = function () { PF.box.remove(); PF.box = null; if (PF.mk) PF.mk.remove(); };
        fetch("https://api.open-meteo.com/v1/forecast?latitude=" + ll.lat.toFixed(3) + "&longitude=" + ll.lng.toFixed(3) + "&current=temperature_2m,relative_humidity_2m,wind_speed_10m,wind_gusts_10m&hourly=temperature_2m,precipitation,wind_gusts_10m&forecast_days=3&timezone=America%2FLa_Paz&wind_speed_unit=kmh" + (mod ? "&models=" + mod : "")).then(function (r) { return r.json(); }).then(function (d) {
          var c = d.current, hrs = d.hourly.time.slice(0, 48), sfx = mod ? "_" + mod : "";
          var T2 = d.hourly["temperature_2m" + sfx] || d.hourly.temperature_2m, PR = d.hourly["precipitation" + sfx] || d.hourly.precipitation, G = d.hourly["wind_gusts_10m" + sfx] || d.hourly.wind_gusts_10m;
          PF.box.innerHTML = '<div class="mfh"><b>Pronóstico del punto</b><button type="button" class="mfx">×</button></div><div class="mfs"><span><b>' + (c ? Math.round(c.temperature_2m) : "–") + ' °C</b> ahora</span><span>Humedad ' + (c ? c.relative_humidity_2m : "–") + ' %</span><span>Viento ' + (c ? Math.round(c.wind_speed_10m) : "–") + ' km/h (ráf. ' + (c ? Math.round(c.wind_gusts_10m) : "–") + ')</span></div><label class="nota">Modelo <select><option value="">Automático</option><option value="ecmwf_ifs025">ECMWF</option><option value="gfs_seamless">GFS</option><option value="icon_seamless">ICON</option></select></label><div id="pfChart" style="height:150px"></div><div class="nota">' + ll.lat.toFixed(2) + ', ' + ll.lng.toFixed(2) + ' · próximas 48 h · modelo Open-Meteo, no es un pronóstico oficial</div>';
          PF.box.querySelector("select").value = mod; PF.box.querySelector("select").onchange = function () { pronostico(PF.ll); };
          PF.box.querySelector(".mfx").onclick = function () { PF.box.remove(); PF.box = null; if (PF.mk) PF.mk.remove(); };
          X.chart("pfChart", {tooltip: {trigger: "axis"}, legend: {top: 0, textStyle: {fontSize: 10}}, grid: {left: 30, right: 30, top: 24, bottom: 20}, xAxis: {type: "category", data: hrs.map(function (t) { return t.slice(8, 10) + "/" + t.slice(11, 13) + "h"; }), axisLabel: {interval: 7, fontSize: 9}}, yAxis: [{type: "value", name: "°C"}, {type: "value", name: "mm", splitLine: {show: false}}], series: [{name: "Temp.", type: "line", smooth: true, data: T2.slice(0, 48), itemStyle: {color: "#d7263d"}, showSymbol: false}, {name: "Lluvia", type: "bar", yAxisIndex: 1, data: PR.slice(0, 48), itemStyle: {color: "#1e88e5"}}, {name: "Ráfaga km/h", type: "line", data: G.slice(0, 48), itemStyle: {color: "#8e24aa"}, lineStyle: {type: "dashed", width: 1}, showSymbol: false, yAxisIndex: 0}]});
        }).catch(function () { PF.box.querySelector(".nota").textContent = "No se pudo cargar el pronóstico (sin conexión al servicio)."; });
      }
      m.on("click", function (e) { if (PF.on) pronostico(e.lngLat); });
      var ow = {viento: viento, nubes: gibsCapa("w-nub", "GOES-East_ABI_GeoColor", "png", 7, .8, true), lluvia: gibsCapa("w-llu", "IMERG_Precipitation_Rate", "png", 6, .7, false), pron: function (v) { PF.on = v; m.getCanvas().style.cursor = v ? "crosshair" : ""; if (!v && PF.box) { PF.box.remove(); PF.box = null; if (PF.mk) PF.mk.remove(); } }};
      W.addEventListener("change", function (e) { var c = e.target.dataset.w; if (c && ow[c]) ow[c](e.target.checked); });
    }
    base(cur); 
  }

  /* ---------- filtros propios de cada módulo (actualizan KPIs, gráficas, mapa y lista) ---------- */
  function ventana(h) { return h.replace(/Últimos 30 días/g, PLU).replace(/\(30 días\)/g, "(" + PL + ")").replace(/30 días/g, PL); }
  function filtrosHtml(B) {
    if (!B.filtros) return "";
    return '<div class="card fmod"><h2>' + X.ic("list") + 'Filtros de análisis</h2><div class="sx-ctl">' + B.filtros.ctl.map(function (c) { return '<label>' + c.l + ' <select data-f="' + c.id + '">' + c.o.map(function (o) { return '<option value="' + o[0] + '">' + o[1] + '</option>'; }).join("") + '</select></label>'; }).join("") + '<button class="btn s" id="fReset" type="button">Quitar filtros</button></div><div class="nota" id="fRes"></div></div>' + (B.wb ? '<div class="card"><h2>' + X.ic("info") + 'Contexto de Bolivia · Banco Mundial y línea base SNIS-VE</h2><div class="grid g4" id="wbCtx"></div></div>' : "");
  }
  function filtrosInit(B) {
    if (!B.filtros) return;
    var box = document.querySelector(".fmod");
    function vals() { var v = {}; [].forEach.call(box.querySelectorAll("select[data-f]"), function (e) { v[e.dataset.f] = e.value; }); return v; }
    function aplica() {
      var r = B.filtros.aplica(vals()); $("fRes").innerHTML = r || "";
      var gk = document.querySelector(".grid.g4"); if (gk && B.kpiF) gk.innerHTML = ventana(B.kpiF());
      B.charts.forEach(function (c) { try { c.f(); } catch (x) { console.error(x); } });
      var m = (window.__mapas || {}).mmap; if (m && B.filtros.mapa) { try { B.filtros.mapa(m); } catch (x) { console.error(x); } }
      var l = $("aLista"); if (l && B.filtros.lista) l.innerHTML = B.filtros.lista();
    }
    box.addEventListener("change", aplica);
    $("fReset").onclick = function () { [].forEach.call(box.querySelectorAll("select[data-f]"), function (e) { e.selectedIndex = 0; }); aplica(); };
    aplica(); if (B.wb) contextoWB();
  }
  var ITEM_AV = function (a) { return '<a class="alert" href="' + S.esc(S.urlOk(a.pdf || a.url)) + '" target="_blank" rel="noopener" style="--c:' + COLN[Math.max(0, a._n)] + ';color:inherit;text-decoration:none"><div style="flex:1"><div class="t">' + S.esc(a.titulo) + '</div><div class="m">Vigente ' + S.esc(a.inicio || "") + ' → ' + S.esc(a.fin || "") + ' · ' + S.esc((a.departamentos || []).join(", ")) + (a.n_municipios ? ' · ' + a.n_municipios + ' municipios' : '') + '</div></div><span class="badge b' + Math.max(0, a._n) + '">' + NIVT[Math.max(0, a._n)] + '</span></a>'; };
  function filtrosAvisos(ALL, AV, vig, extra) {
    var deps = {}; ALL.forEach(function (a) { (a.departamentos || []).forEach(function (d) { deps[d] = 1; }); });
    var fen = {}; ALL.forEach(function (a) { if (a.fenomeno) fen[a.fenomeno.trim()] = 1; });
    var ctl = [{id: "niv", l: "Nivel", o: [["", "Todos"], ["1", "Amarilla"], ["2", "Naranja"], ["3", "Roja"]]}, {id: "dep", l: "Departamento", o: [["", "Todos"]].concat(Object.keys(deps).sort().map(function (d) { return [d, d]; }))}, {id: "vig", l: "Estado", o: [["", "Últimos 60 días"], ["1", "Solo vigentes"]]}];
    if (extra && Object.keys(fen).length) ctl.push({id: "fen", l: "Fenómeno", o: [["", "Todos"]].concat(Object.keys(fen).sort().map(function (d) { return [d, d]; }))});
    function lista() { return vig.length ? vig.map(ITEM_AV).join("") : '<p class="nota">Sin avisos vigentes con esos filtros.</p>'; }
    return {ctl: ctl, lista: lista, aplica: function (v) {
      var L = ALL.filter(function (a) { return (!v.niv || a._n === +v.niv) && (!v.dep || (a.departamentos || []).indexOf(v.dep) >= 0) && (!v.fen || (a.fenomeno || "").trim() === v.fen) && (!v.vig || a._v); });
      AV.length = 0; L.forEach(function (a) { AV.push(a); }); vig.length = 0; AV.filter(function (a) { return a._v; }).forEach(function (a) { vig.push(a); });
      return "Mostrando " + AV.length + " de " + ALL.length + " avisos de los últimos 60 días · " + vig.length + " vigentes";
    }, mapa: function (m) { var niv = {}; vig.forEach(function (a) { (a.municipios || []).forEach(function (t) { if (niv[t] == null || a._n > niv[t]) niv[t] = a._n; }); }); var g = geoCopia(D.geoMun); g.features.forEach(function (f) { var q = niv[f.properties.n + " (" + f.properties.d + ")"]; f.properties.niv = q == null ? -1 : q; }); if (m.getSource("mun")) m.getSource("mun").setData(g); }};
  }

  var HECHO_RX = /muri|muert|fallec|herid|accident|choque|colisi|vuelc|embarranc|atropell|bloque|marcha|paro |protesta|enfrentamient|conflict|asesin|feminicid|homicid|incendi|explosi|robo|atraco|secuestr|detenid|aprehend|rescat|derrumb|intoxic|ahog|derrame|fuga|colaps/i, RUIDO_RX = /econom|\bINE\b|unesco|whatsapp|seguro|artistas|m[uú]sica|pacto global|https?:\/\/|campa[nñ]a|premio|libro|festival|aniversario|impunidad|informe/i;
  function esHecho(e) { if (e.nc) return true; /* hecho del motor único: ya decidido por el clasificador */ var t = e.titulo || ""; return HECHO_RX.test(t) && !RUIDO_RX.test(t); }
  function embudo(rev, sen, conf, desc) {
    if (D.hx) return '<span class="emb"><b>' + rev + '</b> hechos únicos (motor de aprendizaje)</span><span class="emb">→ <b>' + conf + '</b> con confianza alta o media</span><span class="emb">→ <b>' + sen + '</b> con confianza baja (1 sola fuente)</span>';
    return '<span class="emb"><b>' + rev + '</b> notas revisadas</span><span class="emb">→ <b>' + sen + '</b> señales (1 medio)</span><span class="emb">→ <b>' + conf + '</b> hechos triangulados (2+ medios)</span><span class="emb dsc"><b>' + desc + '</b> descartadas (no son un hecho)</span>'; }
  function filtrosPrensa(ORIG, L, L30, SUB) {
    var deps = {}; ORIG.forEach(function (e) { (e.departamentos || []).forEach(function (d) { deps[d] = 1; }); });
    return {ctl: [].concat(D.hx ? [] : [{id: "per", l: "Pertinencia", o: [["h", "Solo hechos concretos"], ["", "Todas las notas"]]}], [{id: "sub", l: "Tipo de hecho", o: [["", "Todos"]].concat(SUB.map(function (x) { return [x[0], x[0]]; }))}, {id: "dep", l: "Departamento", o: [["", "Todos"]].concat(Object.keys(deps).sort().map(function (d) { return [d, d]; }))}, {id: "cf", l: "Confianza", o: [["", "Todas"], ["m", "Alta o media (2 o más fuentes)"], ["b", "Baja (1 sola fuente)"]]}, {id: "vi", l: "Víctimas", o: [["", "Todos"], ["v", "Con víctimas"], ["f", "Con fallecidos"]]}]),
      lista: function () { return lista(L30.slice().sort(function (a, b) { return act(b) - act(a); }), 10); },
      aplica: function (v) {
        var base = ORIG.filter(function (e) { return v.per ? esHecho(e) : true; }), now = Date.now();
        var f = base.filter(function (e) { var c = e.cifras || {}, n = e.confianza ? e.confianza.nivel : "Baja"; return (!v.sub || subtipo(e) === v.sub) && (!v.dep || (e.departamentos || []).indexOf(v.dep) >= 0) && (!v.cf || (v.cf === "m" ? n !== "Baja" : n === "Baja")) && (!v.vi || (v.vi === "f" ? (c.fallecidos || 0) > 0 : ((c.fallecidos || 0) + (c.heridos || 0)) > 0)); });
        L.length = 0; f.forEach(function (e) { L.push(e); }); L30.length = 0; f.filter(function (e) { return act(e) > now - PER * DIA; }).forEach(function (e) { L30.push(e); });
        var p = ORIG.filter(function (e) { return act(e) > now - PER * DIA; }), hs = p.filter(esHecho), tri = hs.filter(function (e) { return e.confianza && e.confianza.nivel !== "Baja"; }).length;
        return embudo(p.length, hs.length - tri, tri, p.length - hs.length) + '<span class="emb ok">Mostrando <b>' + L30.length + '</b> en ' + PL + '</span>';
      },
      mapa: function (m) {
        var pts = L30.filter(function (e) { return e.lat != null; });
        if (m.getSource("e")) m.getSource("e").setData({type: "FeatureCollection", features: pts.map(function (e) { return {type: "Feature", properties: {t: e.titulo, c: e.confianza ? e.confianza.nivel : "Baja", id: e.id}, geometry: {type: "Point", coordinates: [e.lon, e.lat]}}; })});
        if (m.getSource("me")) { var c = {}; pts.forEach(function (e) { var k = munDe(e.lon, e.lat); if (k) c[k] = (c[k] || 0) + 1; }); var g = geoCopia(D.geoMun); g.features.forEach(function (q) { q.properties.v = c[q.properties.n + " (" + q.properties.d + ")"] || 0; }); m.getSource("me").setData(g); }
      }};
  }
  function filtrosBio(ALL, intl, vig, alta) {
    var enf = {}, fu = {}; ALL.forEach(function (x) { enf[x._c.enf] = 1; fu[x.fuente] = 1; });
    function item(x) { return '<a class="alert" href="' + S.esc(S.urlOk(x.url)) + '" target="_blank" rel="noopener" style="--c:' + PRIOC[x._c.prio] + ';color:inherit;text-decoration:none"><div style="flex:1"><div class="t">' + S.esc(x.titulo) + '</div><div class="m">' + S.esc(x.fuente) + ' · ' + S.esc(x.fecha) + ' · ' + x._c.enf + '</div></div></a>'; }
    return {ctl: [{id: "enf", l: "Enfermedad", o: [["", "Todas"]].concat(Object.keys(enf).sort().map(function (d) { return [d, d]; }))}, {id: "pr", l: "Prioridad", o: [["", "Todas"], ["Alta", "Alta"], ["Media", "Media"], ["Baja", "Baja"]]}, {id: "fu", l: "Fuente", o: [["", "Todas"]].concat(Object.keys(fu).sort().map(function (d) { return [d, d]; }))}, {id: "vg", l: "Estado", o: [["", "Todas (60 días)"], ["1", "Solo vigentes"]]}],
      lista: function () { var L = (alta.length ? alta : vig).slice(0, 8); return L.map(item).join("") || '<p class="nota">Sin alertas con esos filtros.</p>'; },
      aplica: function (v) {
        var f = ALL.filter(function (x) { return (!v.enf || x._c.enf === v.enf) && (!v.pr || x._c.prio === v.pr) && (!v.fu || x.fuente === v.fu) && (!v.vg || x._c.vig); });
        intl.length = 0; f.forEach(function (x) { intl.push(x); }); vig.length = 0; intl.filter(function (x) { return x._c.vig; }).forEach(function (x) { vig.push(x); }); alta.length = 0; vig.filter(function (x) { return x._c.prio === "Alta"; }).forEach(function (x) { alta.push(x); });
        return '<span class="emb ok">Mostrando <b>' + intl.length + '</b> de ' + ALL.length + ' publicaciones oficiales · ' + vig.length + ' vigentes · ' + alta.length + ' de prioridad alta</span>';
      }};
  }
  /* contexto de Bolivia (Banco Mundial, API abierta): tendencia de indicadores de salud y población */
  /* línea base histórica SNIS-VE (2015–2021, datos abiertos de mauforonda/vigilancia-epidemiologica): canal endémico por enfermedad y departamento */
  function canalEndemico(box) {
    var NOM = {dengue: "Dengue", malaria: "Malaria", ira: "Infecciones respiratorias agudas (sin neumonía)", leishmaniasis: "Leishmaniasis", varicela: "Varicela"}, MES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
    var c = document.createElement("div"); c.className = "card"; c.style.gridColumn = "1/-1";
    c.innerHTML = '<h2>' + X.ic("pulse") + 'Canal endémico histórico (SNIS-VE)</h2><div class="cap">Casos notificados por mes: franja = rango intercuartil de 2015–2019 (años previos a la pandemia); línea blanca = mediana; línea de color = último año con notificación comparable (se omiten años con subregistro, p. ej. 2020 en dengue). Fuente: SNIS-VE vía datos abiertos (mauforonda/vigilancia-epidemiologica), hasta 2021; es línea base histórica, no vigilancia actual.</div><div class="sx-ctl"><label>Enfermedad <select id="ceD"></select></label><label>Departamento <select id="ceP"></select></label></div><div id="ceC" style="height:300px"></div>';
    box.appendChild(c);
    fetch("linea_base_snis.json").then(function (r) { return r.json(); }).then(function (J) {
      var D2 = J.d, sd = $("ceD"), sp = $("ceP");
      sd.innerHTML = Object.keys(D2).map(function (k) { return '<option value="' + k + '">' + (NOM[k] || k) + '</option>'; }).join("");
      sp.innerHTML = '<option value="nac">Bolivia</option>' + Object.keys(J.deps).map(function (k) { return '<option value="' + k + '">' + J.deps[k] + '</option>'; }).join("");
      function q(a, p) { a = a.slice().sort(function (x, y) { return x - y; }); var i = (a.length - 1) * p, lo = Math.floor(i); return a[lo] + (a[Math.ceil(i)] - a[lo]) * (i - lo); }
      function dibuja() {
        var d = D2[sd.value], z = sp.value, ys = Object.keys(d).sort(), base = ys.filter(function (y) { return +y >= 2015 && +y <= 2019 && d[y][z]; }), sm = function (y) { return d[y][z].reduce(function (u, v) { return u + v; }, 0); }, med = base.length ? base.map(sm).reduce(function (u, v) { return u + v; }, 0) / base.length : 0, ult = ys.filter(function (y) { return d[y][z] && sm(y) >= .2 * med; }).pop() || ys[ys.length - 1];
        var q1 = [], md = [], q3 = [];
        for (var m = 0; m < 12; m++) { var v = base.map(function (y) { return d[y][z][m]; }); q1.push(v.length ? q(v, .25) : 0); md.push(v.length ? q(v, .5) : 0); q3.push(v.length ? q(v, .75) : 0); }
        X.chart("ceC", {tooltip: {trigger: "axis"}, legend: {top: 0, data: ["Rango intercuartil 2015–2019", "Mediana 2015–2019", "Año " + ult], textStyle: {color: "#9aa6b6"}}, grid: {left: 46, right: 12, top: 34, bottom: 26}, xAxis: {type: "category", data: MES, boundaryGap: false}, yAxis: {type: "value"}, series: [
          {name: "Base", type: "line", data: q1, stack: "b", showSymbol: false, lineStyle: {opacity: 0}, silent: true, tooltip: {show: false}}, {name: "Rango intercuartil 2015–2019", type: "line", data: q3.map(function (v, i) { return v - q1[i]; }), stack: "b", showSymbol: false, lineStyle: {opacity: 0}, areaStyle: {color: "#5aa9f0", opacity: .28}},
          {name: "Mediana 2015–2019", type: "line", data: md, showSymbol: false, smooth: true, lineStyle: {color: "#e8eef7", width: 2, type: "dashed"}},
          {name: "Año " + ult, type: "line", data: d[ult][z], smooth: true, symbol: "circle", symbolSize: 6, lineStyle: {color: "#f26a1b", width: 3}, itemStyle: {color: "#f26a1b"}}]});
      }
      sd.onchange = sp.onchange = dibuja; dibuja();
    }).catch(function () { $("ceC").innerHTML = '<p class="nota">No se pudo cargar la línea base histórica.</p>'; });
  }
  function contextoWB() {
    var box = $("wbCtx"); if (!box) return;
    var IND = [["SH.DYN.MORT", "Mortalidad en menores de 5 años", "por 1.000 nacidos vivos", "#c62828"], ["SP.DYN.LE00.IN", "Esperanza de vida al nacer", "años", "#1d6fb8"], ["SH.IMM.MEAS", "Vacunación contra sarampión (12–23 m)", "% de niños", "#2e9e5b"], ["SP.POP.TOTL", "Población total", "personas", "#6a1b9a"]];
    box.innerHTML = IND.map(function (i, k) { return '<div class="card kpi" style="--k:' + i[3] + '"><div class="l">' + i[1] + '</div><div class="v" id="wb' + k + 'v">…</div><div class="d" id="wb' + k + 'd">' + i[2] + '</div><div id="wb' + k + 'c" style="height:70px;margin-top:6px"></div></div>'; }).join("");
    canalEndemico(box);
    IND.forEach(function (i, k) {
      fetch("https://api.worldbank.org/v2/country/BOL/indicator/" + i[0] + "?format=json&per_page=40&mrv=30").then(function (r) { return r.json(); }).then(function (a) {
        var d = (a[1] || []).filter(function (x) { return x.value != null; }).reverse(); if (!d.length) throw 0; var u = d[d.length - 1];
        $("wb" + k + "v").textContent = u.value >= 1e6 ? (u.value / 1e6).toFixed(2).replace(".", ",") + " M" : u.value.toFixed(1).replace(".", ","); $("wb" + k + "d").textContent = i[2] + " · " + u.date + " · Banco Mundial";
        X.chart("wb" + k + "c", {grid: {left: 4, right: 4, top: 6, bottom: 4}, tooltip: {trigger: "axis"}, xAxis: {type: "category", data: d.map(function (x) { return x.date; }), show: false}, yAxis: {type: "value", show: false, scale: true}, series: [{type: "line", smooth: true, showSymbol: false, data: d.map(function (x) { return x.value; }), lineStyle: {color: i[3], width: 2}, areaStyle: {color: i[3], opacity: .12}}]});
      }).catch(function () { $("wb" + k + "v").textContent = "—"; $("wb" + k + "d").textContent = "sin conexión al Banco Mundial"; });
    });
  }
  function nuevo(pref) { var o = D.nuevas || {}, k = Object.keys(o).filter(function (x) { return x.indexOf(pref) === 0; }); return k.length ? o[k[0]] : []; }
  function geoCopia(g) { return JSON.parse(JSON.stringify(g || {type: "FeatureCollection", features: []})); }

  /* ---------- mapas: capas conmutables, municipios y NASA GIBS ---------- */

  /* ---- municipios con nombre: centroides, entorno de un sismo y etiquetas en el mapa ---- */
  var CEN = null;
  function cenGeom(g) { var P = g.type === "Polygon" ? [g.coordinates] : g.coordinates, best = null, ba = -1; P.forEach(function (p) { var b = bb({type: "Polygon", coordinates: p}), a = (b[2] - b[0]) * (b[3] - b[1]); if (a > ba) { ba = a; best = b; } }); return [(best[0] + best[2]) / 2, (best[1] + best[3]) / 2]; }
  function centros() { if (!CEN) CEN = ((D.geoMun || {}).features || []).map(function (f) { var c = cenGeom(f.geometry); return {n: f.properties.n, d: f.properties.d, lon: c[0], lat: c[1]}; }); return CEN; }
  function km(a, b, c, d) { var r = Math.PI / 180, x = (c - a) * r * Math.cos((b + d) * r / 2), y = (d - b) * r; return 6371 * Math.sqrt(x * x + y * y); }
  function muniDe(lon, lat) { var k = munDe(lon, lat); if (!k) return null; var i = k.lastIndexOf(" ("); return {n: k.slice(0, i), d: k.slice(i + 2, -1)}; }
  function radioKm(mag, prof) { var r = mag >= 6 ? 300 : mag >= 5 ? 150 : mag >= 4 ? 60 : 30; return prof > 100 ? Math.round(r / 2) : r; }
  function entorno(s) { var R = radioKm(s.mag, s.prof_km); return {R: R, L: centros().map(function (c) { return {n: c.n, d: c.d, km: km(s.lon, s.lat, c.lon, c.lat)}; }).filter(function (c) { return c.km <= R; }).sort(function (a, b) { return a.km - b.km; })}; }
  function etiquetas(m, key, g, clase) {
    return; /* sin nombres sobre el mapa: tapaban los municipios; el nombre sale al pasar el cursor y en el explorador municipal */
    m.__labs = m.__labs || {}; (m.__labs[key] || []).forEach(function (mk) { mk.remove(); }); m.__labs[key] = [];
    if (!m.__zh) { m.__zh = 1; var zf = function () { m.getContainer().classList.toggle("zlow", m.getZoom() < 6.2); }; m.on("zoom", zf); zf(); }
    g.features.filter(function (f) { return f.properties.v > 0; }).sort(function (a, b) { return b.properties.v - a.properties.v; }).slice(0, 40).forEach(function (f, i) {
      var c = cenGeom(f.geometry), el = document.createElement("div"); el.className = "mlab " + (clase || "") + (i >= 8 ? " minor" : ""); el.innerHTML = '<b>' + S.esc(f.properties.n) + '</b>' + (f.properties.v > 1 || !clase ? '<i>' + f.properties.v + '</i>' : "");
      m.__labs[key].push(new maplibregl.Marker({element: el, anchor: "center"}).setLngLat(c).addTo(m));
    });
  }
  function ctrl(m, items, extra) {
    var d = document.createElement("div"); d.className = "mctrl";
    d.innerHTML = '<b>Capas</b>' + items.map(function (i) { return '<label><input type="checkbox" data-l="' + i.id + '"' + (i.on === false ? "" : " checked") + '> ' + i.label + '</label>'; }).join("") + (extra || "");
    m.getContainer().appendChild(d);
    function aplica(i, v) { i.layers.forEach(function (l) { if (m.getLayer(l)) m.setLayoutProperty(l, "visibility", v ? "visible" : "none"); }); [].concat(i.lab || []).forEach(function (k) { ((m.__labs || {})[k] || []).forEach(function (mk) { mk.getElement().style.display = v ? "" : "none"; }); }); }
    d.addEventListener("change", function (e) { var l = e.target.dataset && e.target.dataset.l; items.forEach(function (i) { if (i.id === l) aplica(i, e.target.checked); }); });
    items.forEach(function (i) { if (i.on === false) aplica(i, false); });
    return d;
  }
  function ringIn(x, y, r) { var c = false; for (var i = 0, j = r.length - 1; i < r.length; j = i++) { if ((r[i][1] > y) !== (r[j][1] > y) && x < (r[j][0] - r[i][0]) * (y - r[i][1]) / (r[j][1] - r[i][1]) + r[i][0]) c = !c; } return c; }
  function enGeom(x, y, g) { var P = g.type === "Polygon" ? [g.coordinates] : g.coordinates; for (var k = 0; k < P.length; k++) { if (ringIn(x, y, P[k][0])) { var hole = false; for (var h = 1; h < P[k].length; h++) if (ringIn(x, y, P[k][h])) hole = true; if (!hole) return true; } } return false; }
  function bb(g) { var P = g.type === "Polygon" ? [g.coordinates] : g.coordinates, a = [1e9, 1e9, -1e9, -1e9]; P.forEach(function (p) { p[0].forEach(function (c) { a[0] = Math.min(a[0], c[0]); a[1] = Math.min(a[1], c[1]); a[2] = Math.max(a[2], c[0]); a[3] = Math.max(a[3], c[1]); }); }); return a; }
  var MB = null;
  function munDe(lon, lat) { if (!D.geoMun) return null; if (!MB) MB = D.geoMun.features.map(function (f) { return bb(f.geometry); }); for (var i = 0; i < MB.length; i++) { var b = MB[i]; if (lon >= b[0] && lon <= b[2] && lat >= b[1] && lat <= b[3] && enGeom(lon, lat, D.geoMun.features[i].geometry)) { var p = D.geoMun.features[i].properties; return p.n + " (" + p.d + ")"; } } return null; }
  /* choropleth municipal: pts = [[lon,lat,peso?]]; devuelve {capa, n municipios} */
  function capaMun(m, id, pts, color, antes) {
    var c = {}; pts.forEach(function (p) { var k = munDe(p[0], p[1]); if (k) c[k] = (c[k] || 0) + (p[2] || 1); });
    var g = geoCopia(D.geoMun), mx = 1; g.features.forEach(function (f) { var v = c[f.properties.n + " (" + f.properties.d + ")"] || 0; f.properties.v = v; mx = Math.max(mx, v); });
    m.addSource(id, {type: "geojson", data: g});
    m.addLayer({id: id + "f", type: "fill", source: id, paint: {"fill-color": ["interpolate", ["linear"], ["get", "v"], 0, "rgba(0,0,0,0)", 1, "#ffe9b0", 1 + mx * .5, color, 1 + mx, "#3a0a1e"], "fill-opacity": ["case", [">", ["get", "v"], 0], .72, 0]}}, antes || undefined);
    m.addLayer({id: id + "l", type: "line", source: id, paint: {"line-color": "#7b8aa3", "line-width": .35, "line-opacity": .5}}, antes || undefined);
    m.pop(id + "f", function (p) { return "<b>" + S.esc(p.n) + "</b>" + S.esc(p.d) + "<br>" + p.v + " registro(s) en el período"; });
    etiquetas(m, id, g, "");
    return Object.keys(c).length;
  }
  function gibs(m, fecha, capa, ext, nivel, op) { var id = "g_" + capa; return {id: id, src: {type: "raster", tiles: ["https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/" + capa + "/default/" + fecha + "/GoogleMapsCompatible_Level" + nivel + "/{z}/{y}/{x}." + ext], tileSize: 256, maxzoom: nivel, attribution: "Imágenes NASA GIBS / EOSDIS"}, op: op}; }

  /* ---------- subtipos (Ley 602 art. 36 → subtipo → nivel) ---------- */
  var SUBX = {"tecnológica": [["Explosión / incendio", /explosi|incendio|fuego|llamas/], ["Derrame / contaminación", /derrame|contamin|fuga|gas/], ["Colapso / estructura", /colaps|derrumb|puente|edificio/], ["Intoxicación", /intoxic/], ["Otro", /./]], "antropogénica": [["Accidente de tránsito", /accident|choque|colisi|vuelc|atropell|embarranc/], ["Conflicto / bloqueo", /bloqueo|conflicto|marcha|protesta|paro/], ["Violencia / delito", /asesin|homicid|robo|asalto|detenid|aprehend|secuestr|feminicid/], ["Incendio", /incendio|quema/], ["Otro", /./]]};
  var SUBR = {"geológica": [["Sismo", /sismo|temblor|terremoto/], ["Volcánico", /volc|ceniza/], ["Deslizamiento / derrumbe", /deslizam|derrumb|mazamorra|socav/], ["Otro", /./]], "meteorológica": [["Helada", /helada/], ["Granizada", /granizo/], ["Vientos fuertes", /viento|rafaga/], ["Nevada", /nevada|nieve/], ["Lluvias y tormentas", /tormenta|lluvia|precipit|electric/], ["Temperaturas extremas", /calor|temperatur|frio/], ["Otro", /./]], "hidrológica": [["Inundación", /inundaci|anegam/], ["Crecida / desborde / riada", /desborde|riada|crecida|caudal|rio /], ["Otro", /./]], "climatológica": [["Incendio forestal", /incendio|quema|foco/], ["Sequía", /sequi|spi|deficit/], ["Otro", /./]]};
  function subtipo(e) {
    if (e.tipo) return e.tipo;
    if (T === "biológica") return enfermedad(e.titulo);
    if (e.origen === "sismo" || e.origen === "usgs") return "Sismo";
    if (e.origen === "foco" || e.origen === "complejo") return "Incendio forestal";
    if (e.origen === "sequia") return "Sequía";
    if (e.origen === "caudal") return "Crecida / desborde / riada";
    var L = SUBX[T] || SUBR[T] || [["Otro", /./]], t = norm(e.titulo + " " + (e.detalle || ""));
    for (var i = 0; i < L.length; i++) if (L[i][1].test(t)) return L[i][0];
    return "Otro";
  }
  var NIVSUB = ["Verde / informativo", "Amarillo", "Naranja", "Rojo", "Sin nivel"];
  function subNivel(id, arr) {
    var m = {}, ks = [];
    arr.forEach(function (e) { var k = subtipo(e), n = (e.nivel == null || e.nivel < 0) ? 4 : Math.min(3, e.nivel); if (!m[k]) { m[k] = [0, 0, 0, 0, 0]; ks.push(k); } m[k][n]++; });
    ks.sort(function (a, b) { var f = function (k) { return m[k].reduce(function (x, y) { return x + y; }, 0); }; return f(a) - f(b); });
    var COLS = [COLN[0], COLN[1], COLN[2], COLN[3], "#8896ab"];
    X.chart(id, {tooltip: {trigger: "axis", axisPointer: {type: "shadow"}}, legend: {top: 0}, grid: {left: 150, right: 20, top: 36, bottom: 16}, xAxis: {type: "value", minInterval: 1}, yAxis: {type: "category", data: ks.length ? ks : ["Sin datos"], axisLabel: {width: 140, overflow: "truncate"}}, series: NIVSUB.map(function (n, i) { return {name: n, type: "bar", stack: "n", data: ks.map(function (k) { return m[k][i]; }), itemStyle: {color: COLS[i]}}; })});
  }

  /* ---------- constructores por tipo ---------- */
  function bGeo() {
    var now = Date.now(), sis = (((D.sismos_oficiales || {}).sismos) || []).map(function (s) { s.ts = new Date(s.fecha_local.replace(" ", "T") + "-04:00").getTime(); return s; }), s7 = sis.filter(function (s) { return s.ts > now - 7 * DIA; }), s30 = sis.filter(function (s) { return s.ts > now - PER * DIA; });
    var mx = s30.reduce(function (a, s) { return Math.max(a, s.mag); }, 0), sen = s30.filter(function (s) { return s.probable_sentido; }), pm = s30.length ? s30.reduce(function (a, s) { return a + s.prof_km; }, 0) / s30.length : 0;
    return {
      kpiF: function () {
        var now = Date.now(), s7 = s30.filter(function (s) { return s.ts > now - 7 * DIA; }), mxs = s30.slice().sort(function (a, b) { return b.mag - a.mag; })[0], sen = s30.filter(function (s) { return s.probable_sentido; }), md = mxs ? muniDe(mxs.lon, mxs.lat) : null, g4 = sis.filter(function (s) { return s.mag >= 4; }).sort(function (a, b) { return b.ts - a.ts; })[0];
        return kpi("Sismos en 7 días", s7.length, "Observatorio San Calixto", COL, "pulse") + kpi("Sismos en 30 días", s30.length, "registro oficial", "#a1887f", "list") +
          kpi("Magnitud máxima (30 d)", mxs ? "M " + mxs.mag.toFixed(1) : "—", mxs ? S.esc(md ? md.n + " · " + md.d : mxs.provincia + ", " + mxs.departamento) + " · " + mxs.fecha_local.slice(5, 10).split("-").reverse().join("/") : "sin sismos", "#d7263d", "mount") +
          kpi("Probablemente sentidos", sen.length, g4 ? "último M ≥ 4,0: hace " + Math.max(1, Math.round((now - g4.ts) / DIA)) + " días" : "ninguno M ≥ 4,0 en el registro", "#f26a1b", "shield");
      },
      charts: [
        {t: "Magnitud en el tiempo", c: "Cada círculo es un sismo: tamaño = magnitud, color = profundidad. La línea marca M 4,0 (desde ahí puede sentirse).", id: "g1", f: function () { var mxm = s30.reduce(function (a, s) { return Math.max(a, s.mag); }, 0); X.chart("g1", {tooltip: {formatter: function (p) { if (!p.data[3]) return ""; var s = p.data[3], md = muniDe(s.lon, s.lat); return "<b>M " + s.mag + "</b><br>" + s.fecha_local + "<br>" + (md ? md.n + " · " : "") + s.provincia + ", " + s.departamento + "<br>prof. " + s.prof_km + " km"; }}, grid: {left: 40, right: 56, top: 14, bottom: 30}, xAxis: {type: "time"}, yAxis: {type: "value", name: "Magnitud", min: 1, max: Math.max(5, Math.ceil(mxm + .5))}, visualMap: {dimension: 2, min: 0, max: 300, orient: "vertical", right: 0, top: "center", itemWidth: 10, itemHeight: 110, text: ["profundo", "superficial"], inRange: {color: ["#d7263d", "#f5b700", "#2a7fd1"]}, textStyle: {color: X.css("--mut")}}, series: [{type: "scatter", symbolSize: function (v) { return 6 + Math.pow(v[1], 2) * 1.1; }, data: s30.map(function (s) { return [s.ts, s.mag, s.prof_km, s]; }), itemStyle: {opacity: .85, borderColor: "#fff", borderWidth: 1}, markLine: {silent: true, symbol: "none", lineStyle: {color: "#f26a1b", type: "dashed"}, label: {formatter: "M 4,0", color: X.css("--mut"), position: "insideStartTop"}, data: [{yAxis: 4}]}}]}); }},
        {t: "Distribución por magnitud", c: "Pocos sismos grandes y muchos pequeños (relación de Gutenberg-Richter). Rangos de 0,5.", id: "g2", f: function () { var ks = [], b = {}, x; for (x = 1.5; x < 5.5; x += .5) { ks.push(x); b[x] = 0; } s30.forEach(function (s) { var k = Math.min(5, Math.max(1.5, Math.floor(s.mag * 2) / 2)); b[k]++; }); X.chart("g2", {tooltip: {trigger: "axis"}, grid: {left: 34, right: 10, top: 18, bottom: 40}, xAxis: {type: "category", data: ks.map(function (k) { return k >= 5 ? "≥5" : k.toFixed(1).replace(".", ","); }), axisLabel: {interval: 0}, name: "M desde", nameLocation: "middle", nameGap: 22}, yAxis: {type: "value", minInterval: 1}, series: [{type: "bar", data: ks.map(function (k) { return b[k]; }), itemStyle: {color: COL, borderRadius: [4, 4, 0, 0]}, label: {show: true, position: "top", formatter: function (p) { return p.value ? p.value : ""; }}}]}); }},
        {t: "Profundidad según magnitud", c: "Los sismos profundos (> 100 km) casi nunca se sienten en superficie.", id: "g3", f: function () { X.chart("g3", {tooltip: {formatter: function (p) { return "M " + p.data[0] + " · " + p.data[1] + " km"; }}, grid: {left: 56, right: 14, top: 12, bottom: 36}, xAxis: {type: "value", name: "Magnitud", nameLocation: "middle", nameGap: 24, min: 1.5}, yAxis: {type: "value", name: "Profundidad (km)", nameLocation: "middle", nameGap: 40, inverse: true}, series: [{type: "scatter", symbolSize: 9, data: s30.map(function (s) { return [s.mag, s.prof_km]; }), itemStyle: {color: "#8d6e63", opacity: .8}, markArea: {silent: true, label: {color: X.css("--mut"), fontSize: 10, position: "insideTopRight"}, data: [[{yAxis: 0, name: "superficial (< 70 km)", itemStyle: {color: "rgba(215,38,61,.10)"}}, {yAxis: 70}], [{yAxis: 70, name: "intermedia (70–300)", itemStyle: {color: "rgba(245,183,0,.08)"}}, {yAxis: 300}]]}, markLine: {silent: true, symbol: "none", lineStyle: {color: "#d7263d", type: "dashed"}, data: [{yAxis: 100}], label: {formatter: "100 km", position: "insideEndTop"}}}]}); }},
        {t: "Municipios con más sismos", c: "Municipio donde cae el epicentro, con su departamento (" + PL + ").", id: "g4", f: function () { barH("g4", contar(s30, function (s) { return munDe(s.lon, s.lat) || (s.provincia + " (" + s.departamento + ")"); }), "#8d6e63", 10); }},
        {t: "Sismos por día", c: PLU + ".", id: "g5", f: function () { barDia("g5", s30, function (s) { return s.ts; }, ND, "#a1887f"); }},
        {t: "Actividad semanal", c: "Sismos por semana (barras) y magnitud máxima (línea): ¿esta semana es distinta de las anteriores?", id: "g6", f: function () { var now = Date.now(), n = [0, 0, 0, 0, 0], mg = [0, 0, 0, 0, 0], lab = ["hace 4 sem.", "hace 3 sem.", "hace 2 sem.", "sem. pasada", "últ. 7 días"]; sis.forEach(function (s) { var w = 4 - Math.floor((now - s.ts) / (7 * DIA)); if (w >= 0 && w <= 4) { n[w]++; mg[w] = Math.max(mg[w], s.mag); } }); X.chart("g6", {tooltip: {trigger: "axis"}, legend: {top: 0, data: ["Sismos", "M máx."]}, grid: {left: 34, right: 40, top: 34, bottom: 28}, xAxis: {type: "category", data: lab, axisLabel: {interval: 0, fontSize: 10}}, yAxis: [{type: "value", minInterval: 1}, {type: "value", min: 0, splitLine: {show: false}}], series: [{name: "Sismos", type: "bar", data: n, itemStyle: {color: COL, borderRadius: [4, 4, 0, 0]}, label: {show: true, position: "top"}}, {name: "M máx.", type: "line", yAxisIndex: 1, data: mg, itemStyle: {color: "#f5b700"}, lineStyle: {width: 2}, symbolSize: 7}]}); }}],
      map: {t: "Mapa de sismos", c: "Círculos de color = Observatorio San Calixto (oficial); blancos huecos = EMSC (complementaria, incluye países vecinos). Color marrón = municipios con sismos (el nombre aparece al pasar el cursor; para el detalle de uno, use «Ir a un departamento o municipio» más abajo). Borde amarillo = municipios en el entorno del sismo mayor (estimación del sistema).", f: function (m) { m.addSource("s", {type: "geojson", data: {type: "FeatureCollection", features: s30.map(function (s) { return {type: "Feature", properties: {mag: s.mag, p: s.prof_km, t: s.fecha_local, l: s.provincia + ", " + s.departamento}, geometry: {type: "Point", coordinates: [s.lon, s.lat]}}; })}}); m.addLayer({id: "s", type: "circle", source: "s", paint: {"circle-radius": ["interpolate", ["linear"], ["get", "mag"], 2, 4, 6, 18], "circle-color": ["interpolate", ["linear"], ["get", "p"], 0, "#d7263d", 100, "#f5b700", 300, "#2a7fd1"], "circle-stroke-color": "#fff", "circle-stroke-width": 1, "circle-opacity": .8}}); var em = nuevo("EMSC").filter(function (x) { return x.lat != null && x.lon != null; }); m.addSource("em", {type: "geojson", data: {type: "FeatureCollection", features: em.map(function (x) { return {type: "Feature", properties: {m: x.mag, r: x.region, t: x.fecha_utc, p: x.prof_km}, geometry: {type: "Point", coordinates: [x.lon, x.lat]}}; })}}); m.addLayer({id: "em", type: "circle", source: "em", paint: {"circle-radius": ["interpolate", ["linear"], ["get", "m"], 2, 3, 6, 14], "circle-color": "rgba(0,0,0,0)", "circle-stroke-color": "#ffffff", "circle-stroke-width": 1.6, "circle-opacity": .9}}); m.pop("em", function (p) { return "<b>EMSC M " + p.m + "</b>" + S.esc(p.r) + "<br>" + p.t + " · " + p.p + " km (fuente complementaria)"; });
      capaMun(m, "ms", s30.map(function (s) { return [s.lon, s.lat, 1]; }), "#8d6e63", "s");
      var mxs = s30.slice().sort(function (a, b) { return b.mag - a.mag || b.ts - a.ts; })[0], ent = mxs ? entorno(mxs) : null;
      if (ent && ent.L.length) { var nm = {}; ent.L.forEach(function (c) { nm[c.n + "|" + c.d] = c.km; }); var gE = {type: "FeatureCollection", features: D.geoMun.features.filter(function (f) { return nm[f.properties.n + "|" + f.properties.d] != null; }).map(function (f) { return {type: "Feature", properties: {n: f.properties.n, d: f.properties.d, v: 1, km: Math.round(nm[f.properties.n + "|" + f.properties.d])}, geometry: f.geometry}; })}; m.addSource("rk", {type: "geojson", data: gE}); m.addLayer({id: "rkf", type: "fill", source: "rk", paint: {"fill-color": "#f5b700", "fill-opacity": .14}}, "s"); m.addLayer({id: "rkl", type: "line", source: "rk", paint: {"line-color": "#f5b700", "line-width": 2, "line-dasharray": [2, 1.5]}}, "s"); etiquetas(m, "rk", gE, "rk"); m.pop("rkf", function (p) { return "<b>" + S.esc(p.n) + "</b>" + S.esc(p.d) + "<br>a " + p.km + " km del epicentro del sismo mayor"; }); }
      if (s30.length) { var bx = [180, 90, -180, -90]; s30.forEach(function (x) { bx = [Math.min(bx[0], x.lon), Math.min(bx[1], x.lat), Math.max(bx[2], x.lon), Math.max(bx[3], x.lat)]; }); try { m.fitBounds([[bx[0], bx[1]], [bx[2], bx[3]]], {padding: 60, maxZoom: 7, duration: 0}); } catch (x) {} }
      ctrl(m, [{id: "mm", label: "Sismos por municipio (" + PL + ")", layers: ["msf", "msl"], lab: "ms"}, {id: "rk", label: "Municipios en el entorno del sismo mayor", layers: ["rkf", "rkl"], lab: "rk"}, {id: "sc", label: "Sismos San Calixto", layers: ["s"]}, {id: "se", label: "Sismos EMSC", layers: ["em"]}]);
      m.pop("s", function (p) { return "<b>Sismo M " + p.mag + "</b>" + S.esc(p.l) + "<br>" + p.t + " · " + p.p + " km"; }); }},
      vig: {t: "Sismos del período · " + PL, h: '<div class="seg" id="sSeg"><button type="button" class="on" data-v="l">Lista de sismos</button><button type="button" data-v="m">Municipios</button><button type="button" data-v="u">Sentidos (USGS)</button><button type="button" data-v="d">Deslizamientos</button><button type="button" data-v="v">Volcanes</button></div><div id="sVL"><div class="sx-ctl"><label>Ordenar <select id="sSort"><option value="t">Más recientes</option><option value="m">Mayor magnitud</option><option value="p">Más superficiales</option></select></label><label>Magnitud <select id="sMin"><option value="0">Todas</option><option value="3">≥ 3</option><option value="4">≥ 4</option></select></label><label>Profundidad <select id="sProf"><option value="">Todas</option><option value="s">Superficial (&lt; 70 km)</option><option value="i">Intermedia (70–300)</option><option value="p">Profunda (&gt; 300)</option></select></label><label>Departamento <select id="sDep"><option value="">Todos</option>' + S.DEPS.map(function (d) { return '<option>' + d + '</option>'; }).join("") + '</select></label><label class="ck"><input type="checkbox" id="sSen"> Solo probablemente sentidos</label></div><div class="nota" id="sRes"></div><div id="sLista" class="sx-lista"></div></div><div id="sVM" style="display:none"></div><div id="sVU" style="display:none"></div><div id="sVD" style="display:none"></div><div id="sVV" style="display:none"></div>', hook: function (B) {
        var ALL = s30.slice(), F = [];
        function filtra() { var mn = +$("sMin").value, pf = $("sProf").value, dp = $("sDep").value, sn = $("sSen").checked; return ALL.filter(function (x) { return x.mag >= mn && (!dp || x.departamento === dp) && (!sn || x.probable_sentido) && (!pf || (pf === "s" ? x.prof_km < 70 : pf === "i" ? (x.prof_km >= 70 && x.prof_km <= 300) : x.prof_km > 300)); }); }
        function pinta(redibuja) {
          F = filtra(); var o = $("sSort").value, L = F.slice().sort(function (a, b) { return o === "m" ? b.mag - a.mag : o === "p" ? a.prof_km - b.prof_km : b.ts - a.ts; });
          $("sRes").textContent = "Mostrando " + F.length + " de " + ALL.length + " sismos del período" + (F.length ? " · M máx. " + Math.max.apply(null, F.map(function (x) { return x.mag; })).toFixed(1) : "");
          $("sLista").innerHTML = L.length ? L.slice(0, 40).map(function (x) { var sen = x.probable_sentido; return '<a class="alert sx" data-i="' + ALL.indexOf(x) + '" style="--c:' + (sen ? "#f26a1b" : "#8d6e63") + ';color:inherit;text-decoration:none;cursor:pointer"><div style="flex:1"><div class="t"><b>M ' + x.mag.toFixed(1) + '</b> · ' + (function () { var md = muniDe(x.lon, x.lat); return md ? '<b>' + S.esc(md.n) + '</b> (' + S.esc(md.d) + ') · prov. ' + S.esc(x.provincia || "—") : S.esc(x.provincia || "") + ', ' + S.esc(x.departamento); })() + (sen ? ' <span class="badge" style="background:#f26a1b">probablemente sentido</span>' : '') + '</div><div class="m">' + x.fecha_local + ' · prof. ' + x.prof_km + ' km</div></div></a>'; }).join("") : '<p class="nota">Sin sismos con ese filtro en el período.</p>';
          munPanel(F);
          if (redibuja) { s30.length = 0; F.forEach(function (x) { s30.push(x); }); B.charts.forEach(function (c) { c.f(); }); var gk = document.querySelector(".grid.g4"); if (gk && B.kpiF) gk.innerHTML = ventana(B.kpiF()); var m = (window.__mapas || {}).mmap; if (m && m.getSource("s")) m.getSource("s").setData({type: "FeatureCollection", features: F.map(function (s) { return {type: "Feature", properties: {mag: s.mag, p: s.prof_km, t: s.fecha_local, l: s.provincia + ", " + s.departamento}, geometry: {type: "Point", coordinates: [s.lon, s.lat]}}; })}); }
        }
        function munPanel(F) {
          var A = {}; F.forEach(function (x) { var md = muniDe(x.lon, x.lat), k = md ? md.n + " (" + md.d + ")" : x.provincia + " (" + x.departamento + ")"; var a = A[k] = A[k] || {k: k, n: 0, mx: 0, ult: 0, fuera: !md}; a.n++; a.mx = Math.max(a.mx, x.mag); a.ult = Math.max(a.ult, x.ts); });
          var R = Object.keys(A).map(function (k) { return A[k]; }).sort(function (a, b) { return b.n - a.n || b.mx - a.mx; }), mxs = F.slice().sort(function (a, b) { return b.mag - a.mag || b.ts - a.ts; })[0], h = "";
          h += '<h3 class="sub-t">Municipios con sismos (epicentro)</h3>' + (R.length ? '<table class="t-mun"><tr><th>Municipio</th><th>Sismos</th><th>M máx.</th><th>Último</th></tr>' + R.slice(0, 15).map(function (a) { return '<tr><td>' + S.esc(a.k) + (a.fuera ? ' <span class="nota">(provincia)</span>' : '') + '</td><td>' + a.n + '</td><td>M ' + a.mx.toFixed(1) + '</td><td>' + S.fecha(a.ult, true) + '</td></tr>'; }).join("") + '</table>' : '<p class="nota">Sin sismos con ese filtro.</p>');
          if (mxs) { var en = entorno(mxs), md = muniDe(mxs.lon, mxs.lat); h += '<h3 class="sub-t">Entorno del sismo mayor</h3><div class="nota">M ' + mxs.mag.toFixed(1) + ' · ' + mxs.fecha_local + ' · prof. ' + mxs.prof_km + ' km · epicentro en <b>' + S.esc(md ? md.n + " (" + md.d + ")" : mxs.provincia + ", " + mxs.departamento) + '</b>.<br>Municipios con centro a ≤ ' + en.R + ' km (' + en.L.length + '): ' + (en.L.length ? en.L.slice(0, 14).map(function (c) { return S.esc(c.n) + ' <span class="nota">' + Math.round(c.km) + ' km</span>'; }).join(" · ") + (en.L.length > 14 ? " · …" : "") : "ninguno") + '.<br><span class="nota">Radio estimado por el sistema según magnitud y profundidad; no es un mapa de intensidad ni una declaración oficial. ' + (mxs.mag < 4 || mxs.prof_km > 100 ? "Este sismo es poco probable que se haya sentido." : "Posiblemente sentido en esa zona.") + '</span></div>'; }
          $("sVM").innerHTML = h;
        }
        $("sSeg").onclick = function (e) { var b = e.target.closest("[data-v]"); if (!b) return; [].forEach.call($("sSeg").children, function (c) { c.classList.toggle("on", c === b); }); var M = {l: "sVL", m: "sVM", u: "sVU", d: "sVD", v: "sVV"}; for (var k in M) $(M[k]).style.display = b.dataset.v === k ? "" : "none"; if (b.dataset.v === "u") usgsPanel(); };
        var _uOk = false;
        function usgsPanel() {
          if (_uOk) return; _uOk = true; var box = $("sVU"), ini = new Date(Date.now() - PER * DIA).toISOString().slice(0, 10);
          box.innerHTML = '<div class="nota">Consultando el catálogo USGS (reportes “¿Lo sintió?” y alerta PAGER)…</div>';
          fetch("https://earthquake.usgs.gov/fdsnws/event/1/query?format=geojson&minlatitude=-23&maxlatitude=-9&minlongitude=-70&maxlongitude=-57&minmagnitude=2.5&orderby=time&starttime=" + ini).then(function (r) { if (!r.ok) throw 0; return r.json(); }).then(function (j) {
            var L = (j.features || []).map(function (f) { var p = f.properties, c = f.geometry.coordinates, md = muniDe(c[0], c[1]); return {t: p.time, mag: p.mag, place: p.place, felt: p.felt || 0, cdi: p.cdi, mmi: p.mmi, alert: p.alert, url: p.url, prof: c[2], md: md}; }).filter(function (x) { return x.md; });
            var N = L.filter(function (x) { return x.felt > 0 || x.alert; }), AL = {green: "#2e7d32", yellow: "#f9a825", orange: "#ef6c00", red: "#c62828"};
            box.innerHTML = '<div class="nota"><b>Qué es:</b> USGS recibe reportes de personas (“¿Lo sintió?”). Aquí se listan los sismos dentro de Bolivia del período (M ≥ 2,5) y se marca cuáles fueron <b>sentidos</b> y a qué municipio corresponden. La alerta PAGER (verde/amarilla/naranja/roja) la emite USGS solo para sismos grandes. Fuente complementaria, no oficial de Bolivia.</div><div class="nota"><b>' + N.length + '</b> sentidos o con alerta de ' + L.length + ' sismos en Bolivia (' + PL + ').</div>' +
              (L.length ? '<table class="t-mun"><tr><th>M</th><th>Municipio</th><th>Prof.</th><th>Sentido</th><th>Intens. (CDI)</th><th>PAGER</th></tr>' + L.sort(function (a, b) { return (b.felt - a.felt) || (b.mag - a.mag); }).slice(0, 30).map(function (x) { return '<tr><td><a href="' + S.esc(S.urlOk(x.url)) + '" target="_blank" rel="noopener">' + x.mag.toFixed(1) + '</a></td><td>' + S.esc(x.md.n + " (" + x.md.d + ")") + '<br><span class="nota">' + new Date(x.t).toLocaleString("es-BO", {timeZone: "America/La_Paz", day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit"}) + '</span></td><td>' + Math.round(x.prof) + ' km</td><td>' + (x.felt ? x.felt + ' pers.' : "—") + '</td><td>' + (x.cdi ? x.cdi.toFixed(1) : "—") + '</td><td>' + (x.alert ? '<b style="color:' + AL[x.alert] + '">' + x.alert + '</b>' : "—") + '</td></tr>'; }).join("") + '</table>' : '<p class="nota">Sin sismos USGS dentro de Bolivia en el período.</p>');
          }).catch(function () { _uOk = false; box.innerHTML = '<div class="nota">No se pudo consultar USGS ahora (sin conexión o servicio caído). Se reintenta al volver a abrir esta pestaña. Mientras tanto, la columna “Probablemente sentidos” sigue usando la regla del sistema (M ≥ 4,0 y profundidad moderada).</div>'; });
        }
        var RXD = /deslizam|derrumb|mazamorra|socav|hundimiento|huayco|grietas/i, RXV = /volc[aá]n|ceniza|erupci|fumarola/i;
        function prensaGeo(rx) { var lim = Date.now() - PER * DIA; return evs(function (e) { return e.origen === "prensa" && e.ts > lim && rx.test(e.titulo); }).sort(function (a, b) { return b.ts - a.ts; }); }
        function ubic(e) { var md = e.lat != null ? muniDe(e.lon, e.lat) : null; return md ? md.n + " (" + md.d + ")" : (e.lugar || (e.departamentos || []).join(", ") || "sin ubicación precisa"); }
        function filas(L) { return '<table class="t-mun"><tr><th>Dónde</th><th>Hecho</th><th>Cuándo · medio</th></tr>' + L.slice(0, 40).map(function (e) { return '<tr><td>' + S.esc(ubic(e)) + '</td><td><a href="' + S.esc(S.urlOk(e.url)) + '" target="_blank" rel="noopener">' + S.esc(e.titulo) + '</a></td><td>' + X.ago(e.ts) + ' · ' + S.esc(e.fuente || "") + '</td></tr>'; }).join("") + '</table>'; }
        var LD = prensaGeo(RXD), LV = prensaGeo(RXV), xm = {}; LD.forEach(function (e) { var u = ubic(e); xm[u] = (xm[u] || 0) + 1; });
        $("sVD").innerHTML = '<div class="nota"><b>Movimientos en masa</b> (deslizamientos, derrumbes, mazamorras, socavones): detectados en prensa y fuentes abiertas, ' + PL + '. Es una detección periodística, <b>no un registro oficial</b>; el municipio sale de la nota cuando lo menciona.</div>' + (LD.length ? '<div class="nota"><b>' + LD.length + '</b> reportes en <b>' + Object.keys(xm).length + '</b> lugares: ' + Object.keys(xm).sort(function (a, b) { return xm[b] - xm[a]; }).slice(0, 6).map(function (k) { return S.esc(k) + ' (' + xm[k] + ')'; }).join(" · ") + '</div>' + filas(LD) : '<p class="nota">Sin reportes de movimientos en masa en el período.</p>');
        $("sVV").innerHTML = '<div class="nota"><b>Actividad volcánica.</b> Esta sección no recibe monitoreo en tiempo real: en Bolivia lo hace el SERGEOMIN y no publica un servicio abierto. Aquí solo aparecen notas de prensa y se deja la referencia de volcanes potencialmente activos (Uturuncu, Irruputuncu, Olca-Paruma, Ollagüe, Tata Sabaya, Sajama), todos en el occidente andino.</div>' + (LV.length ? filas(LV) : '<p class="nota">Sin notas sobre actividad volcánica en el período. No significa ausencia de actividad: indica que el sistema no recibió reportes.</p>');
        ["sMin", "sProf", "sDep", "sSen"].forEach(function (i) { $(i).onchange = function () { pinta(true); }; }); $("sSort").onchange = function () { pinta(false); }; pinta(false);
        $("sLista").onclick = function (e) { var a = e.target.closest(".sx"); if (!a) return; var x = ALL[+a.dataset.i], m = (window.__mapas || {}).mmap; if (m) { m.flyTo({center: [x.lon, x.lat], zoom: 8, duration: 900}); new maplibregl.Popup().setLngLat([x.lon, x.lat]).setHTML('<div class="pop"><b>M ' + x.mag + '</b>' + S.esc(x.provincia + ", " + x.departamento) + '<br>' + x.fecha_local + ' · ' + x.prof_km + ' km</div>').addTo(m); } };
      }},      reg: evs(function (e) { return e.origen !== "sismo"; })
    };
  }
  function bMeteo() {
    var AV = avisosSen().filter(function (a) { return a._t === "meteorológica"; }), vig = AV.filter(function (a) { return a._v; }), now = Date.now();
    var raf = {}; evs(function (e) { return e.origen === "modelo"; }).forEach(function (e) { var m = /(\d+(?:\.\d+)?) km\/h/.exec(e.titulo); if (m && e.lugar) raf[e.lugar] = Math.max(raf[e.lugar] || 0, +m[1]); });
    var nivMax = vig.reduce(function (a, x) { return Math.max(a, x._n); }, -1), nmun = {}; vig.forEach(function (a) { (a.municipios || []).forEach(function (m) { nmun[m] = 1; }); });
    var ALLAV = AV.slice();
    return {
      filtros: filtrosAvisos(ALLAV, AV, vig, true),
      kpiF: function () { var nivMax = vig.reduce(function (a, x) { return Math.max(a, x._n); }, -1), nmun = {}; vig.forEach(function (a) { (a.municipios || []).forEach(function (m) { nmun[m] = 1; }); }); return kpi("Avisos vigentes", vig.length, "SENAMHI meteorológicos", COL, "shield") + kpi("Nivel más alto vigente", nivMax >= 0 ? NIVT[nivMax] : "Sin aviso", "escala del aviso SENAMHI", nivMax >= 0 ? COLN[nivMax] : "#2e9e5b", "sun") + kpi("Municipios con aviso", Object.keys(nmun).length, "en avisos vigentes", "#1d6fb8", "map") + kpi("Avisos en 30 días", AV.filter(function (a) { return Date.parse((a.publicada || "").replace(" ", "T")) > now - PER * DIA; }).length, "emitidos", "#5c6bc0", "list"); },
      charts: [
        {t: "Fenómenos × nivel de aviso", c: "Avisos de los últimos 60 días.", id: "m1", f: function () { var fen = {}; AV.forEach(function (a) { var f = (a.fenomeno || "Otro").trim(); fen[f] = fen[f] || [0, 0, 0, 0]; if (a._n >= 0) fen[f][a._n]++; }); var ks = Object.keys(fen); X.chart("m1", {tooltip: {trigger: "axis", axisPointer: {type: "shadow"}}, legend: {top: 0}, grid: {left: 150, right: 14, top: 36, bottom: 14}, xAxis: {type: "value", minInterval: 1}, yAxis: {type: "category", data: ks, axisLabel: {width: 140, overflow: "truncate"}}, series: [1, 2, 3].map(function (n) { return {name: NIVT[n], type: "bar", stack: "n", data: ks.map(function (k) { return fen[k][n]; }), itemStyle: {color: COLN[n]}}; })}); }},
        {t: "Línea de tiempo de avisos", c: "Cada barra es un aviso, de su inicio a su fin (color = nivel).", id: "m2", f: function () { var L = AV.filter(function (a) { return a.inicio && a.fin; }).sort(function (a, b) { return a.inicio < b.inicio ? 1 : -1; }).slice(0, 14).reverse(); X.chart("m2", {tooltip: {formatter: function (p) { var a = L[p.dataIndex]; return "<b>" + S.esc(a.titulo || "") + "</b><br>" + a.inicio + " → " + a.fin + "<br>Nivel " + (a.nivel || ""); }}, grid: {left: 70, right: 14, top: 10, bottom: 30}, xAxis: {type: "time"}, yAxis: {type: "category", data: L.map(function (a) { return "N° " + (a.numero || ""); })}, series: [{type: "custom", renderItem: function (p, api) { var y = api.value(0), s = api.coord([api.value(1), y]), e = api.coord([api.value(2), y]), h = api.size([0, 1])[1] * .62; return {type: "rect", shape: {x: s[0], y: s[1] - h / 2, width: Math.max(4, e[0] - s[0]), height: h, r: 4}, style: api.style()}; }, encode: {x: [1, 2], y: 0}, data: L.map(function (a, i) { return {value: [i, new Date(a.inicio + "T00:00:00-04:00").getTime(), new Date(a.fin + "T23:59:00-04:00").getTime()], itemStyle: {color: COLN[Math.max(0, a._n)]}}; })}]}); }},
        {t: "Departamentos con avisos", c: "Número de avisos (60 días) que incluyen cada departamento.", id: "m3", f: function () { barH("m3", contar(AV, function (a) { return a.departamentos || []; }), "#1e88e5"); }},
        {t: "Alcance de cada aviso (municipios)", c: "Cuántos municipios abarca cada aviso reciente.", id: "m4", f: function () { var L = AV.slice().sort(function (a, b) { return (b.n_municipios || 0) - (a.n_municipios || 0); }).slice(0, 10).reverse(); X.chart("m4", {tooltip: {trigger: "axis", axisPointer: {type: "shadow"}}, grid: {left: 150, right: 30, top: 8, bottom: 18}, xAxis: {type: "value"}, yAxis: {type: "category", data: L.map(function (a) { return (a.fenomeno || "Aviso").trim().slice(0, 24) + " N° " + (a.numero || ""); }), axisLabel: {width: 140, overflow: "truncate"}}, series: [{type: "bar", data: L.map(function (a) { return {value: +a.n_municipios || 0, itemStyle: {color: COLN[Math.max(0, a._n)]}}; }), label: {show: true, position: "right"}}]}); }},
        {t: "Ráfagas pronosticadas por departamento", c: "Modelo Open-Meteo (km/h, próximos días). No es un aviso oficial.", id: "m5", f: function () { barH("m5", raf, "#5c6bc0"); }},
        {t: "Avisos por semana", c: "Emitidos por el SENAMHI (12 semanas).", id: "m6", f: function () { var w = {}; AV.forEach(function (a) { var t = Date.parse((a.publicada || "").replace(" ", "T")); if (isNaN(t)) return; var k = S.diaKey(t - ((new Date(t).getDay() + 6) % 7) * DIA).slice(5); w[k] = (w[k] || 0) + 1; }); var ks = Object.keys(w).sort(); X.chart("m6", {tooltip: {trigger: "axis"}, grid: {left: 30, right: 10, top: 14, bottom: 28}, xAxis: {type: "category", data: ks}, yAxis: {type: "value", minInterval: 1}, series: [{type: "line", smooth: true, areaStyle: {opacity: .35}, data: ks.map(function (k) { return w[k]; }), itemStyle: {color: COL}}]}); }}],
      map: {t: "Municipios con aviso SENAMHI vigente", c: "Color = nivel del aviso. Gris = sin aviso.", f: function (m) { var niv = {}; vig.forEach(function (a) { (a.municipios || []).forEach(function (t) { if (niv[t] == null || a._n > niv[t]) niv[t] = a._n; }); }); var g = geoCopia(D.geoMun); g.features.forEach(function (f) { var v = niv[f.properties.n + " (" + f.properties.d + ")"]; f.properties.niv = v == null ? -1 : v; }); m.getSource("mun").setData(g); m.addLayer({id: "mf", type: "fill", source: "mun", paint: {"fill-color": ["match", ["get", "niv"], 0, "#bfe5c9", 1, "#f9dc6b", 2, "#f7a15e", 3, "#e5576a", "rgba(0,0,0,0)"], "fill-opacity": .72}}); m.addLayer({id: "ml", type: "line", source: "mun", paint: {"line-color": "#7b8aa3", "line-width": .4, "line-opacity": .5}}); m.pop("mf", function (p) { return "<b>" + S.esc(p.n) + "</b>" + S.esc(p.d) + "<br>" + (p.niv >= 0 ? "Aviso " + NIVT[p.niv].toLowerCase() : "Sin aviso vigente"); }); }},
      vig: {t: "Avisos meteorológicos vigentes", h: '<div id="aLista">' + (vig.length ? vig.map(function (a) { return '<a class="alert" href="' + S.esc(S.urlOk(a.pdf || a.url)) + '" target="_blank" rel="noopener" style="--c:' + COLN[Math.max(0, a._n)] + ';color:inherit;text-decoration:none"><div style="flex:1"><div class="t">' + S.esc(a.titulo) + '</div><div class="m">Vigente ' + S.esc(a.inicio || "") + ' → ' + S.esc(a.fin || "") + ' · ' + S.esc((a.departamentos || []).join(", ")) + ' · ' + (a.n_municipios || 0) + ' municipios</div></div><span class="badge b' + Math.max(0, a._n) + '">' + (NIVT[Math.max(0, a._n)]) + '</span></a>'; }).join("") : '<p class="nota">No hay avisos meteorológicos vigentes del SENAMHI.</p>') + '</div>'},
      reg: evs(function (e) { return e.origen !== "senamhi"; })
    };
  }
  function bHidro() {
    var AV = avisosSen().filter(function (a) { return a._t === "hidrológica"; }), vig = AV.filter(function (a) { return a._v; }), R = ((D.caudales || {}).puntos) || [];
    R.forEach(function (r) { var i = r.fechas ? r.fechas.indexOf(r.hoy) : -1; r._i = i >= 0 ? i : (r.fechas ? r.fechas.length - 1 : 0); });
    var sobre = R.filter(function (r) { return (r.nivel || 0) >= 1; }), p90 = R.filter(function (r) { return (r.ratio_p90_max_10d || 0) >= 1; });
    var ALLAV = AV.slice();
    return {
      filtros: filtrosAvisos(ALLAV, AV, vig, false),
      kpiF: function () {  return kpi("Avisos hidrológicos vigentes", vig.length, "SENAMHI", COL, "water") + kpi("Ríos monitoreados", R.length, "modelo GloFAS (9 puntos)", "#1d6fb8", "wave") + kpi("Ríos sobre la mediana", sobre.length, "caudal por encima de lo normal", "#f5b700", "pulse") + kpi("Ríos sobre el umbral P90", p90.length, "posible crecida", p90.length ? "#d7263d" : "#2e9e5b", "shield"); },
      charts: [
        {t: "Caudal máximo (10 días) respecto al umbral alto", c: "1,0 = umbral P90 (1993–2022). Sobre 1,0 = caudal excepcionalmente alto.", id: "h1", f: function () { var L = R.slice().sort(function (a, b) { return (a.ratio_p90_max_10d || 0) - (b.ratio_p90_max_10d || 0); }); X.chart("h1", {tooltip: {trigger: "axis", axisPointer: {type: "shadow"}}, grid: {left: 130, right: 30, top: 8, bottom: 18}, xAxis: {type: "value", min: 0}, yAxis: {type: "category", data: L.map(function (r) { return r.nombre; })}, series: [{type: "bar", data: L.map(function (r) { return {value: r.ratio_p90_max_10d || 0, itemStyle: {color: (r.ratio_p90_max_10d || 0) >= 1 ? "#d7263d" : (r.ratio_p90_max_10d || 0) >= .75 ? "#f5b700" : "#2a9d8f"}}; }), label: {show: true, position: "right", formatter: function (p) { return p.value.toFixed(2); }}, markLine: {silent: true, symbol: "none", lineStyle: {color: "#d7263d", type: "dashed"}, data: [{xAxis: 1}], label: {formatter: "P90"}}}]}); }},
        {t: "Caudal del río seleccionado", c: "", extra: '<select id="selRio" style="margin-bottom:6px"></select>', id: "h2", f: function () { var s = $("selRio"); R.forEach(function (r, i) { var o = document.createElement("option"); o.value = i; o.textContent = r.rio + " — " + r.nombre; s.appendChild(o); }); function draw() { var r = R[+s.value || 0]; if (!r) return; X.chart("h2", {tooltip: {trigger: "axis"}, legend: {top: 0}, grid: {left: 52, right: 14, top: 34, bottom: 28}, xAxis: {type: "category", data: r.fechas.map(function (f) { return f.slice(5); })}, yAxis: {type: "value", name: "m³/s"}, series: [{name: "Caudal", type: "line", smooth: true, data: r.caudal_m3s, itemStyle: {color: "#1d6fb8"}, areaStyle: {opacity: .25}}, {name: "Mediana (P50)", type: "line", data: r.p50, symbol: "none", lineStyle: {type: "dashed", color: "#2a9d8f"}}, {name: "Umbral alto (P90)", type: "line", data: r.p90, symbol: "none", lineStyle: {type: "dashed", color: "#d7263d"}}]}); } s.onchange = draw; draw(); }},
        {t: "Caudal de hoy frente a lo normal", c: "Barras agrupadas por río (m³/s).", id: "h3", f: function () { X.chart("h3", {tooltip: {trigger: "axis"}, legend: {top: 0}, grid: {left: 46, right: 10, top: 34, bottom: 56}, xAxis: {type: "category", data: R.map(function (r) { return r.nombre; }), axisLabel: {rotate: 35, interval: 0}}, yAxis: {type: "value"}, series: [{name: "Hoy", type: "bar", data: R.map(function (r) { return r.caudal_m3s ? r.caudal_m3s[r._i] : 0; }), itemStyle: {color: "#1d6fb8"}}, {name: "Mediana", type: "bar", data: R.map(function (r) { return r.p50 ? r.p50[r._i] : 0; }), itemStyle: {color: "#2a9d8f"}}, {name: "P90", type: "bar", data: R.map(function (r) { return r.p90 ? r.p90[r._i] : 0; }), itemStyle: {color: "#d7263d"}}]}); }},
        {t: "Avisos hidrológicos por nivel", c: "Últimos 60 días.", id: "h4", f: function () { var o = contar(AV, function (a) { return a._n >= 0 ? NIVT[a._n] : "Sin nivel"; }); pie("h4", o, {"Amarilla": COLN[1], "Naranja": COLN[2], "Roja": COLN[3], "Verde": COLN[0]}); }},
        {t: "Departamentos con avisos hidrológicos", c: "Número de avisos que los incluyen.", id: "h5", f: function () { barH("h5", contar(AV, function (a) { return a.departamentos || []; }), "#00897b"); }},
        {t: "Notas de prensa sobre crecidas e inundaciones", c: "Por día (30 días). Preliminar: no verificadas.", id: "h6", f: function () { barDia("h6", evs(function (e) { return e.origen === "prensa"; }), function (e) { return e.ts; }, ND, "#26a69a"); }}],
      map: {t: "Ríos monitoreados y municipios con aviso", c: "Círculo = punto de río (color = estado). Fondo = aviso hidrológico vigente.", f: function (m) { var niv = {}; vig.forEach(function (a) { (a.municipios || []).forEach(function (t) { if (niv[t] == null || a._n > niv[t]) niv[t] = a._n; }); }); var g = geoCopia(D.geoMun); g.features.forEach(function (f) { var v = niv[f.properties.n + " (" + f.properties.d + ")"]; f.properties.niv = v == null ? -1 : v; }); m.getSource("mun").setData(g); m.addLayer({id: "mf", type: "fill", source: "mun", paint: {"fill-color": ["match", ["get", "niv"], 0, "#bfe5c9", 1, "#f9dc6b", 2, "#f7a15e", 3, "#e5576a", "rgba(0,0,0,0)"], "fill-opacity": .6}}); m.addSource("r", {type: "geojson", data: {type: "FeatureCollection", features: R.map(function (r) { return {type: "Feature", properties: {n: r.nombre, r: r.rio, e: r.estado, v: r.nivel || 0}, geometry: {type: "Point", coordinates: [r.lon, r.lat]}}; })}}); m.addLayer({id: "r", type: "circle", source: "r", paint: {"circle-radius": 9, "circle-color": ["match", ["get", "v"], 0, "#2a9d8f", 1, "#f5b700", 2, "#f26a1b", "#d7263d"], "circle-stroke-color": "#fff", "circle-stroke-width": 2}}); m.pop("r", function (p) { return "<b>" + S.esc(p.r) + " — " + S.esc(p.n) + "</b>" + S.esc(p.e); }); }},
      vig: {t: "Avisos hidrológicos vigentes y ríos en observación", h: '<div id="aLista">' + (vig.length ? vig.map(function (a) { return '<a class="alert" href="' + S.esc(S.urlOk(a.pdf || a.url)) + '" target="_blank" rel="noopener" style="--c:' + COLN[Math.max(0, a._n)] + ';color:inherit;text-decoration:none"><div style="flex:1"><div class="t">' + S.esc(a.titulo) + '</div><div class="m">Vigente ' + S.esc(a.inicio || "") + ' → ' + S.esc(a.fin || "") + ' · ' + S.esc((a.departamentos || []).join(", ")) + '</div></div><span class="badge b' + Math.max(0, a._n) + '">' + NIVT[Math.max(0, a._n)] + '</span></a>'; }).join("") : '<p class="nota">No hay avisos hidrológicos vigentes del SENAMHI.</p>') + '</div>' + sobre.map(function (r) { return '<div class="alert" style="--c:#f5b700"><div style="flex:1"><div class="t">' + S.esc(r.rio) + ' — ' + S.esc(r.nombre) + '</div><div class="m">' + S.esc(r.estado) + ' (modelo GloFAS)</div></div></div>'; }).join("")},
      reg: evs(function (e) { return e.origen !== "senamhi" && e.origen !== "caudal"; })
    };
  }
  function bClima() {
    var P = (D.focos_puntos && D.focos_puntos.puntos) || [], dd = (D.focos_puntos && D.focos_puntos.dias) || [], u = dd[dd.length - 1], ult3 = dd.slice(-3), SQ = (D.sequia && D.sequia.departamentos) || {};
    var hoy = P.filter(function (p) { return p[3] === u; }), cp = (D.focos_complejos && D.focos_complejos.complejos) || [], seq = Object.keys(SQ).filter(function (k) { return SQ[k].spi3 != null && SQ[k].spi3 <= -1; });
    var frp = hoy.reduce(function (a, p) { return a + p[2]; }, 0);
    function spiCol(v) { return v == null ? "#9aa7ba" : v <= -2 ? "#c0392b" : v <= -1.5 ? "#ef8a3b" : v <= -1 ? "#f7c873" : v < 1 ? "#9fb3cc" : v < 1.5 ? "#8fc0e8" : "#3b82c4"; }
    var ALLP = P.slice(), ALLCP = cp.slice(), UL = ult3.slice();
    var depsC = {}; ALLP.forEach(function (p) { depsC[p[4]] = 1; });
    return {
      filtros: {ctl: [{id: "per", l: "Período de focos", o: [["3", "Últimos 3 días"], ["1", "Último día"], ["7", "Todo el período disponible"]]}, {id: "dep", l: "Departamento", o: [["", "Todos"]].concat(Object.keys(depsC).sort().map(function (d) { return [d, d]; }))}, {id: "frp", l: "Potencia mínima", o: [["0", "Todos los focos"], ["10", "≥ 10 MW"], ["30", "≥ 30 MW"], ["100", "≥ 100 MW"]]}],
        aplica: function (v) { ult3 = v.per === "7" ? dd.slice() : dd.slice(-(+v.per || 3)); var mn = +v.frp || 0; P.length = 0; ALLP.forEach(function (p) { if ((!v.dep || p[4] === v.dep) && p[2] >= mn) P.push(p); }); cp.length = 0; ALLCP.forEach(function (c) { if (!v.dep || c.departamento === v.dep) cp.push(c); });
          var n = P.filter(function (p) { return ult3.indexOf(p[3]) >= 0; }); return "Mostrando " + n.length.toLocaleString("es-BO") + " focos en " + ult3.length + " día(s)" + (v.dep ? " · " + v.dep : "") + (mn ? " · potencia ≥ " + mn + " MW" : "") + " · " + cp.length + " complejos"; },
        mapa: function (m) { if (m.getSource("f")) m.getSource("f").setData({type: "FeatureCollection", features: P.filter(function (p) { return ult3.indexOf(p[3]) >= 0; }).map(function (p) { return {type: "Feature", properties: {frp: p[2]}, geometry: {type: "Point", coordinates: [p[1], p[0]]}}; })}); if (m.getSource("c")) m.getSource("c").setData({type: "FeatureCollection", features: cp.map(function (c) { return {type: "Feature", properties: {n: c.n, l: c.municipio + ", " + c.departamento, frp: c.frp_mw}, geometry: {type: "Point", coordinates: [c.lon, c.lat]}}; })}); }},
      kpiF: function () { var hoy = P.filter(function (p) { return p[3] === u; }), frp = hoy.reduce(function (a, p) { return a + p[2]; }, 0); return kpi("Focos de calor (último día)", hoy.length.toLocaleString("es-BO"), "NASA FIRMS · " + (u || ""), COL, "fire") + kpi("Potencia radiativa (último día)", Math.round(frp).toLocaleString("es-BO") + " MW", "suma de focos", "#d7263d", "pulse") + kpi("Complejos de incendio", cp.length, "grupos de focos vecinos", "#f26a1b", "map") + kpi("Departamentos con sequía (SPI-3 ≤ −1)", seq.length, seq.join(", ") || "Sin déficit relevante", seq.length ? "#ef8a3b" : "#2e9e5b", "sun"); },
      charts: [
        {t: "Focos de calor por día", c: "Barras = número de focos; línea = potencia radiativa (MW).", id: "k1", f: function () { var n = {}, w = {}; P.forEach(function (p) { n[p[3]] = (n[p[3]] || 0) + 1; w[p[3]] = (w[p[3]] || 0) + p[2]; }); X.chart("k1", {tooltip: {trigger: "axis"}, legend: {top: 0}, grid: {left: 44, right: 44, top: 34, bottom: 28}, xAxis: {type: "category", data: dd.map(function (d) { return d.slice(5); })}, yAxis: [{type: "value"}, {type: "value"}], series: [{name: "Focos", type: "bar", data: dd.map(function (d) { return n[d] || 0; }), itemStyle: {color: "#f03b20", borderRadius: [4, 4, 0, 0]}}, {name: "MW", type: "line", yAxisIndex: 1, smooth: true, data: dd.map(function (d) { return Math.round(w[d] || 0); }), itemStyle: {color: "#6a1b9a"}}]}); }},
        {t: "Focos por departamento (3 días)", c: "Detecciones de los últimos tres días.", id: "k2", f: function () { barH("k2", contar(P.filter(function (p) { return ult3.indexOf(p[3]) >= 0; }), function (p) { return p[4]; }), "#ef6c00"); }},
        {t: "Municipios con más focos (3 días)", c: "Los diez con más detecciones.", id: "k3", f: function () { barH("k3", contar(P.filter(function (p) { return ult3.indexOf(p[3]) >= 0; }), function (p) { return p[5] + " (" + p[4].slice(0, 3) + ")"; }), "#d7263d", 10); }},
        {t: "Sequía por departamento (SPI-3)", c: "Rojo/naranja = déficit de lluvia; azul = húmedo (método OMM).", id: "k4", f: function () { var ks = Object.keys(SQ).sort(function (a, b) { return (SQ[a].spi3 || 0) - (SQ[b].spi3 || 0); }); X.chart("k4", {tooltip: {trigger: "axis", axisPointer: {type: "shadow"}, formatter: function (p) { var d = SQ[p[0].name]; return "<b>" + p[0].name + "</b><br>SPI-3: " + p[0].value + " (" + (d.clase3 || "") + ")<br>Lluvia del mes: " + d.pct_normal + " % de lo normal"; }}, grid: {left: 90, right: 24, top: 8, bottom: 18}, xAxis: {type: "value", min: -3, max: 3}, yAxis: {type: "category", data: ks}, series: [{type: "bar", data: ks.map(function (k) { return {value: SQ[k].spi3, itemStyle: {color: spiCol(SQ[k].spi3)}}; }), label: {show: true, position: "right", formatter: function (p) { return (+p.value).toFixed(1); }}}]}); }},
        {t: "Historia del SPI-3 del departamento", c: "", extra: '<select id="selDep" style="margin-bottom:6px"></select>', id: "k5", f: function () { var s = $("selDep"); Object.keys(SQ).forEach(function (k) { var o = document.createElement("option"); o.textContent = k; s.appendChild(o); }); function draw() { var d = SQ[s.value]; if (!d || !d.serie_spi3) return; X.chart("k5", {tooltip: {trigger: "axis"}, grid: {left: 36, right: 12, top: 12, bottom: 28}, xAxis: {type: "category", data: d.serie_spi3.map(function (x) { return x[0]; })}, yAxis: {type: "value", min: -3, max: 3}, visualMap: {show: false, pieces: [{lte: -2, color: "#c0392b"}, {gt: -2, lte: -1, color: "#ef8a3b"}, {gt: -1, lt: 1, color: "#9fb3cc"}, {gte: 1, color: "#3b82c4"}], seriesIndex: 0}, series: [{type: "bar", data: d.serie_spi3.map(function (x) { return x[1]; })}]}); } s.onchange = draw; draw(); }},
        {t: "Departamento × día (focos)", c: "Mapa de calor de detecciones.", id: "k6", f: function () { var deps = S.DEPS, c = {}; P.forEach(function (p) { var k = p[4] + "|" + p[3]; c[k] = (c[k] || 0) + 1; }); var data = [], mx = 1; deps.forEach(function (d, y) { dd.forEach(function (f, x) { var v = c[d + "|" + f] || 0; mx = Math.max(mx, v); data.push([x, y, v || null]); }); }); X.chart("k6", {tooltip: {formatter: function (p) { return deps[p.value[1]] + " · " + dd[p.value[0]] + ": <b>" + (p.value[2] || 0) + "</b>"; }}, grid: {left: 84, right: 10, top: 6, bottom: 50}, xAxis: {type: "category", data: dd.map(function (d) { return d.slice(5); })}, yAxis: {type: "category", data: deps}, visualMap: {min: 0, max: mx, orient: "horizontal", left: "center", bottom: 0, itemWidth: 10, itemHeight: 100, inRange: {color: ["#fff3cd", "#fd8d3c", "#bd0026", "#4a0014"]}, textStyle: {color: X.css("--mut")}}, series: [{type: "heatmap", data: data, itemStyle: {borderColor: X.css("--card"), borderWidth: 2, borderRadius: 3}}]}); }}],
      map: {t: "Focos de calor, complejos y sequía", c: "Mapa de calor (3 días, NASA) · círculos rojos = complejos · puntos celestes = focos GOES (INPE, cada 10 min). Use el panel «Capas» para ver focos por municipio, imagen NASA con fecha y sequía.", f: function (m) { var g = geoCopia(D.geoDep); g.features.forEach(function (f) { var d = SQ[f.properties.n]; f.properties.c = spiCol(d ? d.spi3 : null); }); m.getSource("dep").setData(g); m.addLayer({id: "df", type: "fill", source: "dep", paint: {"fill-color": ["get", "c"], "fill-opacity": .45}}); m.addSource("f", {type: "geojson", data: {type: "FeatureCollection", features: P.filter(function (p) { return ult3.indexOf(p[3]) >= 0; }).map(function (p) { return {type: "Feature", properties: {frp: p[2]}, geometry: {type: "Point", coordinates: [p[1], p[0]]}}; })}}); m.addLayer({id: "heat", type: "heatmap", source: "f", maxzoom: 11, paint: {"heatmap-weight": ["interpolate", ["linear"], ["get", "frp"], 0, .25, 30, 1], "heatmap-radius": 14, "heatmap-color": ["interpolate", ["linear"], ["heatmap-density"], 0, "rgba(255,255,178,0)", .2, "rgba(254,217,118,.6)", .5, "#fd8d3c", .8, "#e31a1c", 1, "#7a0026"]}}); m.addSource("c", {type: "geojson", data: {type: "FeatureCollection", features: cp.map(function (c) { return {type: "Feature", properties: {n: c.n, l: c.municipio + ", " + c.departamento, frp: c.frp_mw}, geometry: {type: "Point", coordinates: [c.lon, c.lat]}}; })}}); m.addLayer({id: "c", type: "circle", source: "c", paint: {"circle-radius": ["interpolate", ["linear"], ["get", "n"], 8, 7, 120, 20], "circle-color": "rgba(215,38,61,.15)", "circle-stroke-color": "#d7263d", "circle-stroke-width": 2.5}}); var gs = {}; nuevo("INPE").forEach(function (g) { var k = g.lat.toFixed(3) + "," + g.lon.toFixed(3); if (!gs[k] || g.hora_gmt > gs[k].hora_gmt) gs[k] = g; }); var goes = Object.keys(gs).map(function (k) { return gs[k]; }); m.addSource("go", {type: "geojson", data: {type: "FeatureCollection", features: goes.map(function (g) { return {type: "Feature", properties: {h: g.hora_gmt, s: g.satelite}, geometry: {type: "Point", coordinates: [g.lon, g.lat]}}; })}}); m.addLayer({id: "go", type: "circle", source: "go", paint: {"circle-radius": 5, "circle-color": "#00e5ff", "circle-stroke-color": "#003c47", "circle-stroke-width": 1.5, "circle-opacity": .9}}); m.pop("go", function (p) { return "<b>Foco GOES (cada 10 min)</b>" + p.s + "<br>" + p.h + " GMT · INPE"; });
      m.pop("c", function (p) { return "<b>Complejo de focos</b>" + S.esc(p.l) + "<br>" + p.n + " detecciones · " + p.frp + " MW"; });
      var pm = P.filter(function (p) { return ult3.indexOf(p[3]) >= 0; }).map(function (p) { return [p[1], p[0], 1]; }); capaMun(m, "mc", pm, "#e65100", "heat");
      var hoyUTC = new Date(Date.now() - 864e5), f0 = hoyUTC.toISOString().slice(0, 10), ctl = ctrl(m, [{id: "sp", label: "Sequía SPI-3 (departamentos)", layers: ["df"], on: false}, {id: "mc", label: "Focos por municipio (3 días)", layers: ["mcf", "mcl"]}, {id: "hm", label: "Mapa de calor NASA (3 días)", layers: ["heat"]}, {id: "cp", label: "Complejos de incendio", layers: ["c"]}, {id: "go", label: "Focos GOES (cada 10 min)", layers: ["go"]}], '<hr><b>Imagen NASA (VIIRS)</b><label><input type="checkbox" id="gTc"> Color verdadero</label><label><input type="checkbox" id="gTa"> Anomalías térmicas NASA</label><label>Fecha <input type="range" id="gF" min="0" max="7" value="1" style="width:110px"> <span id="gFt">' + f0 + '</span></label>');
      function aplicaG() { var d = new Date(Date.now() - (+ctl.querySelector("#gF").value) * 864e5).toISOString().slice(0, 10); ctl.querySelector("#gFt").textContent = d;
        [["gTc", gibs(m, d, "VIIRS_SNPP_CorrectedReflectance_TrueColor", "jpg", 9, 1), "heat"], ["gTa", gibs(m, d, "VIIRS_NOAA20_Thermal_Anomalies_375m_All", "png", 9, .9), "c"]].forEach(function (x) { var id = x[1].id; if (m.getLayer(id)) m.removeLayer(id); if (m.getSource(id)) m.removeSource(id); if (ctl.querySelector("#" + x[0]).checked) { m.addSource(id, x[1].src); m.addLayer({id: id, type: "raster", source: id, paint: {"raster-opacity": x[1].op}}, x[2] === "heat" ? "mcf" : "heat"); } }); }
      ["gTc", "gTa", "gF"].forEach(function (i) { ctl.querySelector("#" + i).addEventListener("input", aplicaG); }); }},
      vig: {t: "Complejos de incendio mayores y sequía", h: cp.slice(0, 8).map(function (c) { return '<a class="alert" href="evento.html?id=' + encodeURIComponent("complejo:" + c.id + ":" + c.departamento) + '" style="--c:#d7263d;color:inherit;text-decoration:none"><div style="flex:1"><div class="t">' + S.esc(c.municipio) + ', ' + S.esc(c.departamento) + '</div><div class="m">' + c.n + ' detecciones · ' + c.frp_mw + ' MW</div></div></a>'; }).join("") + (seq.length ? '<div class="alert" style="--c:#ef8a3b"><div style="flex:1"><div class="t">Déficit de lluvia (SPI-3 ≤ −1)</div><div class="m">' + S.esc(seq.join(", ")) + '</div></div></div>' : ''), },
      reg: evs(function (e) { return e.origen !== "foco" && e.origen !== "sequia"; })
    };
  }
  /* ---- biológica: vigilancia oficial separada de la prensa ---- */
  var ENF = [["Dengue", /dengue/], ["Chikungunya", /chikungunya/], ["Ébola", /ebola/], ["Sarampión", /sarampi|measles/], ["Influenza", /influenza|gripe|h5n1|ah5/], ["Coxsackie", /coxsackie/], ["Rabia", /rabia/], ["Fiebre amarilla", /fiebre amarilla/], ["Tosferina", /tosferina|coqueluche|pertussis/], ["Difteria", /difteria/], ["Mpox", /mpox/], ["Miasis", /miasis|cochliomyia/], ["MERS-CoV", /mers|middle east respiratory/], ["Neumonía", /pneumonia|neumonia/], ["Dermatofilosis", /dermatofilosis/], ["Intoxicación", /intoxicaci/]];
  function enfermedad(t) { t = norm(t); for (var i = 0; i < ENF.length; i++) if (ENF[i][1].test(t)) return ENF[i][0]; return "Otra / sin especificar"; }
  function claseOps(x) {
    var t = norm((x.titulo || "") + " " + (x.resumen || "")), f = norm(x.fuente || "");
    var tipo = /alerta epidemiologica/.test(t) ? "Alerta epidemiológica" : /actualizacion epidemiologica/.test(t) ? "Actualización epidemiológica" : /nota informativa/.test(t) ? "Nota informativa" : /oms|disease outbreak/.test(f) ? "Brote (OMS)" : "Publicación";
    var dias = (Date.now() - Date.parse(x.fecha)) / DIA, vig = dias <= 60, bol = /bolivia/.test(t), reg = /americas|brasil|peru|argentina|chile|paraguay/.test(t);
    return {tipo: tipo, enf: enfermedad(x.titulo + " " + (x.resumen || "")), vig: vig, bol: bol, reg: reg, dias: Math.round(dias), prio: (bol && vig) || (tipo === "Alerta epidemiológica" && vig && reg) ? "Alta" : (vig && (reg || tipo === "Alerta epidemiológica")) ? "Media" : "Baja"};
  }
  var PRIOC = {Alta: "#d7263d", Media: "#f5a000", Baja: "#7a8aa3"};
  function bBio() {
    var O = D.epidemio_oficial || {}, ecdc = nuevo("ECDC").concat([]).concat(((D.nuevas || {})[Object.keys(D.nuevas || {}).filter(function (x) { return x.indexOf("ECDC") === 0; })[1]]) || []).filter(function (x) { return x.titulo && !isNaN(Date.parse(x.fecha)); }).map(function (x) { return {fuente: "ECDC", titulo: x.titulo, fecha: new Date(Date.parse(x.fecha)).toISOString().slice(0, 10), url: x.url, resumen: x.resumen || ""}; }), vistos = {}, intl = (O.internacional || []).concat(ecdc).filter(function (x) { if (vistos[x.url]) return false; vistos[x.url] = 1; return true; }).map(function (x) { x._c = claseOps(x); return x; }), bol = (O.boletines || []).slice().sort(function (a, b) { return b.semana - a.semana; }), now = Date.now();
    var vig = intl.filter(function (x) { return x._c.vig; }), alta = vig.filter(function (x) { return x._c.prio === "Alta"; }), dec = ((D.declaratorias || {}).declaratorias) || [];
    var pr = evs(function (e) { return e.origen === "prensa" && !e.internacional; }).sort(function (a, b) { return b.ts - a.ts; }), pr30 = pr.filter(function (e) { return act(e) > now - PER * DIA; });
    var ALLI = intl.slice(), alta2 = alta;
    return {
      wb: true, filtros: filtrosBio(ALLI, intl, vig, alta),
      kpiF: function () {  return kpi("Publicaciones oficiales vigentes", vig.length, "OPS, OMS y ECDC · últimos 60 días", COL, "virus") + kpi("Prioridad alta para Bolivia", alta.length, "menciona a Bolivia o alerta regional vigente", alta.length ? "#d7263d" : "#2e9e5b", "shield") + kpi("Último boletín MSyD", bol[0] ? "SE " + bol[0].semana : "—", bol[0] ? S.esc(bol[0].periodo) : "sin boletín", "#0aa3a3", "doc") + kpi("Declaratorias registradas", dec.length, "internacional · nacional · local", "#1d6fb8", "info"); },
      bio: {intl: intl, vig: vig, bol: bol, dec: dec, pr: pr, pr30: pr30},
      charts: [
        {t: "Prioridad de vigilancia → enfermedad", c: "Anillo interior = prioridad (criterio del sistema, no oficial: Alta menciona Bolivia o alerta regional vigente; Media vigente y regional; Baja el resto). Anillo exterior = enfermedad. Solo publicaciones vigentes (60 días).", id: "b1", f: function () {
          var v = intl.filter(function (x) { return x._c.vig; }), ch = [];
          if (!v.length) { $("b1").innerHTML = '<div class="vacio">Sin publicaciones vigentes.</div>'; return; }
          ["Alta", "Media", "Baja"].forEach(function (p) { var o = contar(v.filter(function (x) { return x._c.prio === p; }), function (x) { return x._c.enf; }), ks = Object.keys(o); if (ks.length) ch.push({name: "Prioridad " + p.toLowerCase(), itemStyle: {color: PRIOC[p]}, children: ks.map(function (k) { return {name: k, value: o[k], itemStyle: {color: PRIOC[p], opacity: .72}}; })}); });
          X.chart("b1", {tooltip: {formatter: function (q) { return S.esc(q.name) + ": " + q.value + " publicación(es)"; }}, series: [{type: "sunburst", data: ch, radius: [0, "92%"], sort: null, nodeClick: false, itemStyle: {borderColor: X.css("--card"), borderWidth: 2}, label: {rotate: "radial", fontSize: 10.5, minAngle: 8}, levels: [{}, {r0: "10%", r: "40%", label: {rotate: 0, fontSize: 12, fontWeight: 700, color: "#fff", minAngle: 40}}, {r0: "42%", r: "92%", label: {color: "#fff"}}]}]});
        }},
        {t: "Mapa de calor: enfermedad por semana", c: "Cada celda es una enfermedad en una semana (publicaciones de OPS, OMS y ECDC). Más oscuro = más publicaciones. Revela qué enfermedad se sostiene en el tiempo y cuál es un pico aislado.", id: "b2", f: function () {
          var W = 7 * DIA, NW = 12, t0 = now - NW * W, o = contar(intl.filter(function (x) { return Date.parse(x.fecha) >= t0; }), function (x) { return x._c.enf; }), ks = topK(o, 12, true);
          if (!ks.length) { $("b2").innerHTML = '<div class="vacio">Sin publicaciones en las últimas 12 semanas.</div>'; return; }
          var cols = [], dt = {}, mx = 1; for (var w = 0; w < NW; w++) { var d = new Date(t0 + w * W); cols.push(("0" + d.getDate()).slice(-2) + "/" + ("0" + (d.getMonth() + 1)).slice(-2)); }
          intl.forEach(function (x) { var tt = Date.parse(x.fecha); if (tt < t0 || ks.indexOf(x._c.enf) < 0) return; var w = Math.min(NW - 1, Math.floor((tt - t0) / W)), k = w + "|" + x._c.enf; dt[k] = (dt[k] || 0) + 1; mx = Math.max(mx, dt[k]); });
          var arr = []; ks.forEach(function (e, yi) { for (var w = 0; w < NW; w++) arr.push([w, yi, dt[w + "|" + e] || 0]); });
          X.chart("b2", {tooltip: {formatter: function (q) { return "<b>" + S.esc(ks[q.data[1]]) + "</b><br>Semana del " + cols[q.data[0]] + ": " + q.data[2] + " publicación(es)"; }}, grid: {left: 130, right: 14, top: 8, bottom: 52}, xAxis: {type: "category", data: cols, splitArea: {show: false}, axisLabel: {fontSize: 10}, name: "Inicio de semana", nameLocation: "middle", nameGap: 30, nameTextStyle: {fontSize: 10}}, yAxis: {type: "category", data: ks, axisLabel: {fontSize: 11}}, visualMap: {min: 0, max: mx, show: false, inRange: {color: [X.css("--soft") || "#eef2f7", "#d9b3e6", "#8e24aa", "#4a148c"]}}, series: [{type: "heatmap", data: arr, itemStyle: {borderColor: X.css("--card"), borderWidth: 2, borderRadius: 4}, label: {show: true, fontSize: 10, formatter: function (q) { return q.data[2] ? q.data[2] : ""; }, color: "#fff"}}]});
        }},
        {t: "Línea de tiempo de publicaciones", c: "Cada punto es una publicación de OPS/OMS (tamaño = prioridad).", id: "b3", f: function () { var ks = topK(contar(intl, function (x) { return x._c.enf; }), 10, true); X.chart("b3", {tooltip: {formatter: function (p) { var x = p.data[3]; return "<b>" + S.esc(x.titulo) + "</b><br>" + S.esc(x.fuente) + " · " + x.fecha + "<br>Prioridad " + x._c.prio; }}, grid: {left: 150, right: 14, top: 10, bottom: 28}, xAxis: {type: "time"}, yAxis: {type: "category", data: ks}, series: [{type: "scatter", symbolSize: function (v) { return v[2] * 7 + 6; }, data: intl.filter(function (x) { return ks.indexOf(x._c.enf) >= 0; }).map(function (x) { return {value: [Date.parse(x.fecha), x._c.enf, {Alta: 3, Media: 2, Baja: 1}[x._c.prio], x], itemStyle: {color: PRIOC[x._c.prio]}}; })}]}); }},
        {t: "Flujo: fuente → tipo → prioridad", c: "Cada cinta une las publicaciones de una fuente con su tipo (alerta, actualización, nota, brote) y con la prioridad de vigilancia asignada por el sistema.", id: "b4", f: function () {
          var lk = {}, nd = {}; function add(a, b) { var k = a + "\u0001" + b; lk[k] = (lk[k] || 0) + 1; }
          intl.forEach(function (x) { var f = "Fuente: " + x.fuente, t = "Tipo: " + x._c.tipo, p = "Prioridad " + x._c.prio.toLowerCase(); add(f, t); add(t, p); nd[f] = "#4c8dff"; nd[t] = "#8d98ab"; nd[p] = PRIOC[x._c.prio]; });
          var ks = Object.keys(lk); if (!ks.length) { $("b4").innerHTML = '<div class="vacio">Sin publicaciones.</div>'; return; }
          X.chart("b4", {tooltip: {formatter: function (q) { return q.dataType === "edge" ? S.esc(q.data.source) + " → " + S.esc(q.data.target) + ": " + q.data.value : S.esc(q.name); }}, series: [{type: "sankey", left: 6, right: 90, top: 8, bottom: 8, nodeGap: 10, nodeWidth: 14, emphasis: {focus: "adjacency"}, lineStyle: {color: "gradient", curveness: .5, opacity: .45}, label: {fontSize: 10.5, color: X.css("--ink"), textBorderWidth: 0}, data: Object.keys(nd).map(function (n) { return {name: n, itemStyle: {color: nd[n]}}; }), links: ks.map(function (k) { var a = k.split("\u0001"); return {source: a[0], target: a[1], value: lk[k]}; })}]});
        }}],
      map: {t: "Notas de prensa sobre salud por departamento (30 días)", c: "Solo prensa, preliminar: no es confirmación del Ministerio de Salud.", f: function (m) { var c = contar(pr30, function (e) { return e.departamentos || []; }), mx = 1; Object.keys(c).forEach(function (k) { mx = Math.max(mx, c[k]); }); var g = geoCopia(D.geoDep); g.features.forEach(function (f) { f.properties.v = c[f.properties.n] || 0; }); m.getSource("dep").setData(g); m.addLayer({id: "df", type: "fill", source: "dep", paint: {"fill-color": ["interpolate", ["linear"], ["get", "v"], 0, "#e9d7f2", mx, "#6a1b9a"], "fill-opacity": .75}}); m.pop("df", function (p) { return "<b>" + S.esc(p.n) + "</b>" + p.v + " nota(s) de prensa"; }); var pts = pr30.filter(function (e) { return e.lat != null; }); m.addSource("bp", {type: "geojson", data: {type: "FeatureCollection", features: pts.map(function (e) { return {type: "Feature", properties: {t: e.titulo, id: e.id}, geometry: {type: "Point", coordinates: [e.lon, e.lat]}}; })}}); m.addLayer({id: "bp", type: "circle", source: "bp", paint: {"circle-radius": 7, "circle-color": "#8e24aa", "circle-stroke-color": "#fff", "circle-stroke-width": 2}}); m.pop("bp", function (p) { return "<b>" + S.esc(p.t) + "</b><a href='evento.html?id=" + encodeURIComponent(p.id) + "'>Abrir ficha →</a>"; }); }},
      vig: {t: "Alertas oficiales de mayor prioridad", h: '<div id="aLista">' + ((alta.length ? alta : vig).slice(0, 8).map(function (x) { return '<a class="alert" href="' + S.esc(S.urlOk(x.url)) + '" target="_blank" rel="noopener" style="--c:' + PRIOC[x._c.prio] + ';color:inherit;text-decoration:none"><div style="flex:1"><div class="t">' + S.esc(x.titulo) + '</div><div class="m">' + S.esc(x.fuente) + ' · ' + S.esc(x.fecha) + ' · ' + x._c.enf + '</div></div></a>'; }).join("") || '<p class="nota">Sin alertas oficiales vigentes.</p>') + '</div>'},
      reg: []
    };
  }
  function bPrensa() {
    var now = Date.now(), L = evs(function (e) { return e.origen === "prensa"; }), L30 = L.filter(function (e) { return act(e) > now - PER * DIA; });
    var SUB = {"tecnológica": [["Explosión / incendio", /explosi|incendio|fuego|llamas/], ["Derrame / contaminación", /derrame|contamin|fuga|gas/], ["Colapso / estructura", /colaps|derrumb|puente|edificio/], ["Intoxicación", /intoxic/], ["Otro", /./]], "antropogénica": [["Accidente de tránsito", /accident|choque|colisi|vuelc|atropell/], ["Conflicto / bloqueo", /bloqueo|conflicto|marcha|protesta|paro/], ["Violencia / delito", /asesin|homicid|robo|asalto|detenid|aprehend|secuestr|feminicid/], ["Incendio", /incendio|quema/], ["Otro", /./]]}[T] || [["Otro", /./]];
    function sub(e) { return subtipo(e); }
    var vic = L30.filter(function (e) { return ((e.cifras || {}).fallecidos || 0) + ((e.cifras || {}).heridos || 0) > 0; });
    var ORIGL = L.slice();
    return {
      filtros: filtrosPrensa(ORIGL, L, L30, SUB),
      kpiF: function () { var vic = L30.filter(function (e) { return ((e.cifras || {}).fallecidos || 0) + ((e.cifras || {}).heridos || 0) > 0; }); return kpi("Hechos en " + PL, L30.length, "únicos: notas del mismo hecho ya unidas", COL, "list") + kpi("En 24 horas", L.filter(function (e) { return e.ts > now - DIA; }).length, "prensa boliviana", "#f26a1b", "pulse") + kpi("Con víctimas", vic.length, "fallecidos o heridos reportados", "#d7263d", "heart") + kpi("Con confianza alta o media", L30.filter(function (e) { return e.confianza && e.confianza.nivel !== "Baja"; }).length, "respaldados por 2 o más fuentes independientes", "#2e9e5b", "shield"); },
      charts: [
        {t: "Hechos por día y tipo", c: "Cada franja es un tipo de hecho; el grosor es cuántos hubo cada día. Se ve cuándo sube un tipo y cuál lo acompaña.", id: "p1", f: function () {
          var ks = dias(Math.min(ND, 90)), tp = Object.keys(contar(L30, sub)), dt = []; if (!tp.length) { $("p1").innerHTML = '<div class="vacio">Sin hechos en el período.</div>'; return; }
          var c = {}; L30.forEach(function (e) { var k = S.diaKey(e.ts) + "|" + sub(e); c[k] = (c[k] || 0) + 1; });
          tp.forEach(function (t) { ks.forEach(function (k) { dt.push([k, c[k + "|" + t] || 0, t]); }); });
          X.chart("p1", {tooltip: {trigger: "axis", axisPointer: {type: "line"}}, legend: {top: 0}, singleAxis: {type: "time", top: 44, bottom: 24, left: 8, right: 8}, series: [{type: "themeRiver", data: dt, label: {show: false}, emphasis: {focus: "self"}}]});
        }},
        {t: "Dónde y qué: tipo de hecho por departamento", c: "Cada bloque es un tipo; sus recuadros son departamentos. Tamaño = hechos; el número entre paréntesis = víctimas reportadas (fallecidos + heridos).", id: "p2", f: function () {
          function vic(e) { return ((e.cifras || {}).fallecidos || 0) + ((e.cifras || {}).heridos || 0); }
          var tr = {}; L30.forEach(function (e) { var t = sub(e), d = (e.departamentos && e.departamentos[0]) || "Sin ubicar"; tr[t] = tr[t] || {}; tr[t][d] = tr[t][d] || {n: 0, v: 0}; tr[t][d].n++; tr[t][d].v += vic(e); });
          var dt = Object.keys(tr).map(function (t) { return {name: t, children: Object.keys(tr[t]).map(function (d) { return {name: d + " (" + tr[t][d].v + ")", value: tr[t][d].n}; })}; });
          X.chart("p2", {tooltip: {formatter: function (p) { return S.esc(p.name) + ": " + p.value + " hechos"; }}, series: [{type: "treemap", data: dt, roam: false, nodeClick: false, breadcrumb: {show: false}, top: 4, bottom: 4, left: 4, right: 4, label: {show: true, formatter: "{b}", fontSize: 11}, upperLabel: {show: true, height: 22, color: "#fff", fontWeight: 700}, levels: [{itemStyle: {borderColor: "rgba(0,0,0,0)", borderWidth: 0, gapWidth: 4}}, {itemStyle: {borderColor: "#0003", borderWidth: 1, gapWidth: 1}}]}]});
        }},
        {t: "Gravedad de cada hecho", c: "Cada punto es un hecho. Altura = víctimas reportadas (fallecidos + heridos); tamaño = cuántos medios lo reportan. Los puntos en 0 son hechos sin víctimas reportadas.", id: "p3", f: function () {
          function vic(e) { return ((e.cifras || {}).fallecidos || 0) + ((e.cifras || {}).heridos || 0); }
          var tp = Object.keys(contar(L30, sub)); if (!tp.length) { $("p3").innerHTML = '<div class="vacio">Sin hechos en el período.</div>'; return; }
          function hz(s) { var h = 0; for (var i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) % 997; return h / 997; }
          var dt = L30.map(function (e) { var xi = tp.indexOf(sub(e)); return {value: [xi + (hz(e.id) - .5) * .7, vic(e)], name: e.titulo, sz: 6 + 3 * Math.sqrt((e.medios && e.medios.length) || 1), c: COL}; });
          X.chart("p3", {tooltip: {formatter: function (p) { return S.esc(p.name) + "<br>" + p.value[1] + " víctimas reportadas"; }}, grid: {left: 40, right: 14, top: 14, bottom: 52}, xAxis: {type: "value", min: -.5, max: tp.length - .5, interval: 1, axisLabel: {interval: 0, formatter: function (v) { return tp[Math.round(v)] && Math.abs(v - Math.round(v)) < .01 ? tp[Math.round(v)].replace(/^Tránsito: /, "").slice(0, 18) : ""; }, rotate: tp.length > 4 ? 20 : 0, fontSize: 11}, splitLine: {show: false}}, yAxis: {type: "value", name: "víctimas", minInterval: 1}, series: [{type: "scatter", data: dt, symbolSize: function (v, p) { return p.data.sz; }, itemStyle: {color: COL, opacity: .6, borderColor: "#fff", borderWidth: .6}, emphasis: {focus: "self"}}]});
        }},
        {t: "Medios que reportan", c: "Notas por medio.", id: "p4", f: function () { barH("p4", contar(L30, function (e) { return (e.medios && e.medios.length ? e.medios : [e.fuente]).map(function (m) { return (m || "").replace(/ - .*/, ""); }); }), "#0aa3a3", 10); }},
        {t: "Confianza (triangulación)", c: SALA.TRI.regla, id: "p5", f: function () { pie("p5", contar(L30, function (e) { return e.confianza ? e.confianza.nivel : "Baja"; }), SALA.TRI.color); }},
        {t: "Víctimas reportadas por día", c: "Fallecidos y heridos por día con su promedio móvil de 7 días (línea punteada). Máximo reportado por hecho.", id: "p6", f: function () {
          var ks = dias(ND), f = {}, h = {}; L30.forEach(function (e) { var k = S.diaKey(e.ts); f[k] = (f[k] || 0) + ((e.cifras || {}).fallecidos || 0); h[k] = (h[k] || 0) + ((e.cifras || {}).heridos || 0); });
          var F = ks.map(function (k) { return f[k] || 0; }), H = ks.map(function (k) { return h[k] || 0; });
          function pm(A) { return A.map(function (_, i) { var a = A.slice(Math.max(0, i - 6), i + 1); return +(a.reduce(function (x, y) { return x + y; }, 0) / a.length).toFixed(1); }); }
          X.chart("p6", {tooltip: {trigger: "axis"}, legend: {top: 0}, grid: {left: 34, right: 10, top: 34, bottom: 28}, xAxis: {type: "category", data: ks.map(function (k) { return k.slice(8) + "/" + k.slice(5, 7); }), boundaryGap: false}, yAxis: {type: "value", minInterval: 1},
            series: [{name: "Fallecidos", type: "line", smooth: true, symbol: "none", data: F, areaStyle: {opacity: .25}, lineStyle: {width: 2}, itemStyle: {color: "#d7263d"}}, {name: "Heridos", type: "line", smooth: true, symbol: "none", data: H, areaStyle: {opacity: .2}, lineStyle: {width: 2}, itemStyle: {color: "#f5a000"}},
              {name: "Fallecidos (prom. 7 d)", type: "line", smooth: true, symbol: "none", data: pm(F), lineStyle: {width: 2, type: "dashed"}, itemStyle: {color: "#a3001a"}}, {name: "Heridos (prom. 7 d)", type: "line", smooth: true, symbol: "none", data: pm(H), lineStyle: {width: 2, type: "dashed"}, itemStyle: {color: "#b86e00"}}]});
        }}],
      map: {t: "Mapa de hechos", c: "Punto = hecho con ubicación (color = confianza).", f: function (m) { m.addSource("e", {type: "geojson", data: {type: "FeatureCollection", features: L30.filter(function (e) { return e.lat != null; }).map(function (e) { return {type: "Feature", properties: {t: e.titulo, c: e.confianza ? e.confianza.nivel : "Baja", id: e.id}, geometry: {type: "Point", coordinates: [e.lon, e.lat]}}; })}}); capaMun(m, "me", L30.filter(function (e) { return e.lat != null; }).map(function (e) { return [e.lon, e.lat, 1]; }), "#ef6c00", null); ctrl(m, [{id: "mm", label: "Hechos por municipio (30 d)", layers: ["mef", "mel"]}, {id: "pp", label: "Hechos (puntos)", layers: ["e"]}]);
      m.addLayer({id: "e", type: "circle", source: "e", paint: {"circle-radius": 8, "circle-color": ["match", ["get", "c"], "Alta", "#2e9e5b", "Media", "#f5b700", "#8896ab"], "circle-stroke-color": "#fff", "circle-stroke-width": 1.5}}); m.pop("e", function (p) { return "<b>" + S.esc(p.t) + "</b>Confianza " + p.c.toLowerCase() + "<br><a href='evento.html?id=" + encodeURIComponent(p.id) + "'>Abrir ficha →</a>"; }); }},
      vig: {t: "Hechos recientes (" + PL + ")", h: '<div id="aLista">' + lista(L30.slice().sort(function (a, b) { return act(b) - act(a); }), 10) + '</div>' + (T === "antropogénica" ? '<a class="btn p" style="margin-top:10px" href="index.html#tra">' + X.ic("heart") + 'Ir a Salud humana: accidentes con víctimas</a>' : '')},
      extra: galeria(L30),
      reg: L
    };
  }
  /* fotografías y notas de los medios que informaron cada hecho (se enlaza la imagen original con crédito; no se copia) */
  function fotoCardH(h) {
    var en = (h.enlaces || []).map(function (x) { return '<a href="' + S.esc(S.urlOk(x.u)) + '" target="_blank" rel="noopener">' + S.esc(x.m) + '</a>'; }).join(" · ");
    return '<div class="fcard"><a href="evento.html?id=' + encodeURIComponent(h.id) + '" style="color:inherit;text-decoration:none;display:block">' + (h.imagen ? '<img loading="lazy" referrerpolicy="no-referrer" src="' + S.esc(h.imagen) + '" alt="" onerror="this.style.display=\'none\'">' : '<div class="nofoto">' + X.ic("pulse") + '</div>') +
      '<div class="fb"><div class="t">' + S.esc(h.titulo) + '</div><div class="m">' + S.fecha(h.ts) + (act(h) - h.ts > 36 * 36e5 ? ' · última nota ' + S.fecha(act(h)) : '') + ' · ' + S.esc(h.lugar || (h.departamentos || []).join(", ") || "Bolivia") + '</div>' + (h.imagen ? '<div class="cred">Foto: ' + S.esc(h.imagen_medio || "medio de prensa") + '</div>' : '') + '</div></a>' + (en ? '<div class="fl">Informan: ' + en + '</div>' : '') + '</div>';
  }
  function galeria(L30) {
    var rec = L30.slice().sort(function (a, b) { return act(b) - act(a); }), con = rec.filter(function (h) { return h.imagen; }), sin = rec.filter(function (h) { return !h.imagen; }), g = con.slice(0, 9);
    if (g.length < 6) g = g.concat(sin.slice(0, 6 - g.length));
    if (!g.length) return '';
    return '<div class="secb" id="s-act" style="--c:' + COL + '">Fotografías y notas de los medios</div><div class="cap" style="margin:-4px 0 10px">Se enlaza la imagen original del medio, con crédito; el sistema no la copia. Cada hecho indica los medios que lo informaron. Si el medio no publica foto, se muestra un recuadro.</div><div class="fgrid">' + g.map(fotoCardH).join("") + '</div>';
  }

  function bSalud() {
    var now = Date.now(), HO = (((D.transito || {}).hechos) || []).filter(function (h) { return act(h) > now - PER * DIA && (h.departamento || h.lat != null) && !/tanzania|egipto|cairo|asu[aá]n|argentina|espa[nñ]a|m[eé]xico|per[uú]\b|chile|brasil\b|colombia|ecuador|paraguay|nigeria|india|china|pakist[aá]n|estados unidos|ee\.? ?uu/i.test(h.titulo || ""); }), H = HO.slice();
    /* corrige cifras mal leídas del titular ("tres muertos" no es 30) */
    var NUM = {un: 1, uno: 1, una: 1, dos: 2, tres: 3, cuatro: 4, cinco: 5, seis: 6, siete: 7, ocho: 8, nueve: 9, diez: 10};
    HO = HO.map(function (h) { var m = /\b(un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez)\s+(muertos?|fallecidos?|muertes)/i.exec(h.titulo || ""); if (m && NUM[m[1].toLowerCase()] !== h.fallecidos) { var c = {}; for (var k in h) c[k] = h[k]; c.fallecidos = NUM[m[1].toLowerCase()]; return c; } return h; }); H = HO.slice();
    var O = evBase().filter(function (e) { return e.categoria !== "biológica" && e.origen === "prensa" && act(e) > now - PER * DIA && ((e.cifras || {}).fallecidos || 0) + ((e.cifras || {}).heridos || 0) > 0 && !/transito/.test(e.id) && e.lat != null && !/españa|mexican|vocalista|muertos|toledo|estados unidos|texas|pensilvania|china|india|rusia|ucrania|gaza|israel/.test(norm(e.titulo)); });
    function tot() { var fa = H.reduce(function (a, h) { return a + (h.fallecidos || 0); }, 0), he = H.reduce(function (a, h) { return a + (h.heridos || 0); }, 0); return {fa: fa, he: he, l: fa + he ? Math.round(100 * fa / (fa + he)) : 0}; }
    function listas() { var conF = H.filter(function (h) { return h.fallecidos > 0; }), conH = H.filter(function (h) { return h.heridos > 0; }); return (conF.length ? conF.sort(function (a, b) { return b.ts - a.ts; }).slice(0, 8).map(f).join("") : '<p class="nota">Sin fallecidos con esos filtros.</p>') + '<h3 style="margin:14px 0 6px;font-size:14px">Morbilidad: hechos con heridos</h3>' + (conH.length ? conH.sort(function (a, b) { return b.ts - a.ts; }).slice(0, 8).map(f).join("") : '<p class="nota">Sin heridos con esos filtros.</p>'); }
    var T0 = tot();
    function f(h) { return '<a class="alert" href="evento.html?id=' + encodeURIComponent(h.id) + '" style="--c:' + (h.fallecidos ? "#7a1f2b" : "#f26a1b") + ';color:inherit;text-decoration:none"><div style="flex:1"><div class="t">' + S.esc(h.titulo) + '</div><div class="m">' + S.fecha(h.ts) + ' · ' + S.esc(h.lugar || h.departamento || "") + ' · ' + h.fallecidos + ' fallecido(s) · ' + h.heridos + ' herido(s)</div></div>' + (h.confianza ? '<span class="badge">' + S.esc(h.confianza.nivel) + '</span>' : '') + '</a>'; }
    function fotoCard(h) { return '<a class="fcard" href="evento.html?id=' + encodeURIComponent(h.id) + '" style="color:inherit;text-decoration:none">' + (h.imagen ? '<img loading="lazy" referrerpolicy="no-referrer" src="' + S.esc(h.imagen) + '" alt="" onerror="this.style.display=\'none\'">' : '<div class="nofoto">' + X.ic("heart") + '</div>') + '<div class="fb"><div class="t">' + S.esc(h.titulo) + '</div><div class="m">' + S.fecha(h.ts) + ' · ' + S.esc(h.lugar || "") + '</div>' + (h.imagen ? '<div class="cred">Foto: ' + S.esc(h.imagen_medio || "medio de prensa") + '</div>' : '') + '</div></a>'; }
    var rec = H.slice().sort(function (a, b) { return (b.ultima_nota || b.ts) - (a.ultima_nota || a.ts); }).slice(0, 9);
    return {
      kpiF: function () { var t = tot(); return kpi("Fallecidos en tránsito (30 días)", t.fa, "reportados por prensa", "#7a1f2b", "heart") + kpi("Heridos en tránsito (30 días)", t.he, "morbilidad reportada", "#f26a1b", "pulse") + kpi("Accidentes (30 días)", H.length, "únicos, ya triangulados", "#1d6fb8", "list") + kpi("Letalidad", t.l + " %", "fallecidos / (fallecidos + heridos)", "#c62828", "shield"); },
      filtros: {ctl: [{id: "gr", l: "Gravedad", o: [["", "Todos"], ["f", "Con fallecidos"], ["h", "Con heridos"], ["m", "Múltiples víctimas (3+)"]]}, {id: "ti", l: "Tipo de accidente", o: [["", "Todos"]].concat(Object.keys(contar(HO, function (h) { return h.tipo; })).sort().map(function (d) { return [d, d]; }))}, {id: "dp", l: "Departamento", o: [["", "Todos"]].concat(Object.keys(contar(HO, function (h) { return h.departamento || "Sin ubicar"; })).sort().map(function (d) { return [d, d]; }))}, {id: "ve", l: "Vehículo", o: [["", "Todos"]].concat(Object.keys(contar(HO, function (h) { return h.vehiculo || "Sin precisar"; })).sort().map(function (d) { return [d, d]; }))}, {id: "cf", l: "Confianza", o: [["", "Todas"], ["m", "Alta o media (2 o más fuentes)"], ["b", "Baja (1 sola fuente)"]]}],
        lista: listas,
        aplica: function (v) { var f = HO.filter(function (h) { var n = h.confianza ? h.confianza.nivel : "Baja", vc = (h.fallecidos || 0) + (h.heridos || 0); return (!v.gr || (v.gr === "f" ? h.fallecidos > 0 : v.gr === "h" ? h.heridos > 0 : vc >= 3)) && (!v.ti || h.tipo === v.ti) && (!v.dp || (h.departamento || "Sin ubicar") === v.dp) && (!v.ve || (h.vehiculo || "Sin precisar") === v.ve) && (!v.cf || (v.cf === "m" ? n !== "Baja" : n === "Baja")); }); H.length = 0; f.forEach(function (h) { H.push(h); }); return '<span class="emb ok">Mostrando <b>' + H.length + '</b> de ' + HO.length + ' hechos en ' + PL + '</span>'; },
        mapa: function (m) { var pts = H.filter(function (h) { return h.lat != null; }); if (m.getSource("e")) m.getSource("e").setData({type: "FeatureCollection", features: pts.map(function (h) { return {type: "Feature", properties: {t: h.titulo, f: h.fallecidos || 0, h: h.heridos || 0, id: h.id}, geometry: {type: "Point", coordinates: [h.lon, h.lat]}}; })}); if (m.getSource("ms")) { var c = {}; pts.forEach(function (h) { var k = munDe(h.lon, h.lat); if (k) c[k] = (c[k] || 0) + ((h.fallecidos || 0) + (h.heridos || 0) || 1); }); var g = geoCopia(D.geoMun); g.features.forEach(function (q) { q.properties.v = c[q.properties.n + " (" + q.properties.d + ")"] || 0; }); m.getSource("ms").setData(g); } }},
      charts: [
        {t: "Tránsito: fallecidos y heridos por día", c: "Solo accidentes de tránsito (30 días). Los demás hechos con víctimas están en la lista.", id: "s1", f: function () { var ks = dias(ND), a = {}, b = {}; H.forEach(function (h) { var k = S.diaKey(h.ts); a[k] = (a[k] || 0) + (h.fallecidos || 0); b[k] = (b[k] || 0) + (h.heridos || 0); }); X.chart("s1", {tooltip: {trigger: "axis"}, legend: {top: 0}, grid: {left: 34, right: 10, top: 34, bottom: 28}, xAxis: {type: "category", data: ks.map(function (k) { return k.slice(5); })}, yAxis: {type: "value", minInterval: 1}, series: [{name: "Fallecidos", type: "bar", stack: "v", data: ks.map(function (k) { return a[k] || 0; }), itemStyle: {color: "#7a1f2b"}}, {name: "Heridos", type: "bar", stack: "v", data: ks.map(function (k) { return b[k] || 0; }), itemStyle: {color: "#f26a1b"}}]}); }},
        {t: "Tipo de accidente", c: "Hechos por tipo (30 días).", id: "s2", f: function () { pie("s2", contar(H, function (h) { return h.tipo; })); }},
        {t: "Vehículo involucrado", c: "Según el titular de la nota.", id: "s3", f: function () { barH("s3", contar(H, function (h) { return h.vehiculo || "Sin precisar"; }), "#5c6bc0"); }},
        {t: "Víctimas de tránsito por departamento", c: "Fallecidos + heridos reportados.", id: "s4", f: function () { var o = {}; H.forEach(function (h) { var d = h.departamento || "Sin ubicar"; o[d] = (o[d] || 0) + (h.fallecidos || 0) + (h.heridos || 0); }); barH("s4", o, "#c62828"); }},
        {t: "Confianza (triangulación)", c: SALA.TRI.regla, id: "s5", f: function () { pie("s5", contar(H, function (h) { return h.confianza ? h.confianza.nivel : "Baja"; }), SALA.TRI.color); }},
        {t: "Medios que reportan", c: "Hechos por medio.", id: "s6", f: function () { barH("s6", contar(H, function (h) { return h.medios || []; }), "#0aa3a3", 10); }}],
      map: {t: "Mapa de hechos con víctimas (calles y carreteras)", c: "Círculo rojo = con fallecidos; naranja = con heridos; gris = sin víctimas reportadas. Acerque para ver calles.", f: function (m) { m.addSource("e", {type: "geojson", data: {type: "FeatureCollection", features: H.filter(function (h) { return h.lat != null; }).map(function (h) { return {type: "Feature", properties: {t: h.titulo, f: h.fallecidos || 0, h: h.heridos || 0, id: h.id}, geometry: {type: "Point", coordinates: [h.lon, h.lat]}}; })}}); capaMun(m, "ms", H.filter(function (h) { return h.lat != null; }).map(function (h) { return [h.lon, h.lat, (h.fallecidos || 0) + (h.heridos || 0) || 1]; }), "#c62828", null); ctrl(m, [{id: "mm", label: "Víctimas por municipio (30 d)", layers: ["msf", "msl"]}, {id: "pp", label: "Hechos (puntos)", layers: ["e"]}]);
      m.addLayer({id: "e", type: "circle", source: "e", paint: {"circle-radius": ["+", 6, ["*", 2, ["min", 4, ["+", ["get", "f"], ["get", "h"]]]]], "circle-color": ["case", [">", ["get", "f"], 0], "#b71c1c", [">", ["get", "h"], 0], "#f26a1b", "#8896ab"], "circle-stroke-color": "#fff", "circle-stroke-width": 2, "circle-opacity": .9}}); m.pop("e", function (p) { return "<b>" + S.esc(p.t) + "</b>" + p.f + " fallecido(s) · " + p.h + " herido(s)<br><a href='evento.html?id=" + encodeURIComponent(p.id) + "'>Abrir ficha →</a>"; }); }},
      vig: {t: "Mortalidad: hechos con fallecidos", h: '<div id="aLista">' + listas() + '</div>'},
      extra: '<div class="secb" id="s-act" style="--c:' + COL + '">Actualizaciones y fotografías de los medios</div><div class="cap" style="margin:-4px 0 10px">Se enlaza la imagen original del medio, con crédito; el sistema no la copia. Si el medio no publica foto, se muestra un recuadro.</div><div class="fgrid">' + rec.map(fotoCard).join("") + '</div>' + (O.length ? '<div class="secb" style="--c:#7a8aa3">Otros hechos con víctimas (no tránsito)</div><div class="grid g3">' + O.slice(0, 6).map(function (e) { return '<div class="card">' + lista([e], 1) + '</div>'; }).join("") + '</div>' : ''),
      reg: H.map(function (h) { return {id: h.id, ts: h.ts, lat: h.lat, lon: h.lon, titulo: h.titulo, lugar: h.lugar, departamentos: [h.departamento], nivel: h.fallecidos ? 3 : h.heridos ? 2 : 1, confianza: h.confianza, origen: "prensa", tipo: h.tipo, fallecidos: h.fallecidos || 0, heridos: h.heridos || 0, fuente: (h.medios || []).join(", ")}; })
    };
  }
  /* ---------- explorador municipal: elegir departamento → municipio y ver solo lo de ese municipio ---------- */
  var XM = {map: null};
  function munPorDep() { var o = {}; ((D.geoMun || {}).features || []).forEach(function (f) { (o[f.properties.d] = o[f.properties.d] || []).push(f); }); Object.keys(o).forEach(function (d) { o[d].sort(function (a, b) { return a.properties.n.localeCompare(b.properties.n, "es"); }); }); return o; }
  function enMun(e, key, nom, dep) { if ((e.lus || []).some(function (l) { var p = l.split(","); return norm(p[0]) === nom && norm(p[1] || "") === norm(dep); })) return true; if (e.lat != null && e.lon != null) return munDe(e.lon, e.lat) === key; if (norm(dep) === nom) return false; var t = " " + norm((e.lugar || "") + " " + (e.titulo || "")) + " "; return t.indexOf(" " + nom + " ") >= 0; }
  function exploradorHtml() {
    return '<div class="secb" id="s-mun" style="--c:' + COL + '">Ir a un departamento o municipio</div><div class="card"><div class="cl-bar"><label>Departamento<select id="xmDep"><option value="">Elija un departamento…</option>' + S.DEPS.map(function (d) { return '<option>' + d + '</option>'; }).join("") + '</select></label></div><p class="nota">Se abre la página del departamento, con su mapa por capas y reportes propios; desde allí se elige el municipio.</p></div>';
  }
  function xmDatos(f) {
    var key = f.properties.n + " (" + f.properties.d + ")", nom = norm(f.properties.n), lim = Date.now() - PER * DIA, R = {key: key, ev: [], sis: [], foc: [], av: []};
    var base = T === "salud" ? REG : evBase().filter(function (e) { return e.categoria === T && e.origen !== "modelo" && e.origen !== "sismo" && e.origen !== "foco"; });
    R.ev = base.filter(function (e) { return act(e) > lim && enMun(e, key, nom, f.properties.d); }).sort(function (a, b) { return act(b) - act(a); });
    if (T === "geológica") R.sis = (((D.sismos_oficiales || {}).sismos) || []).filter(function (x) { var t = new Date(x.fecha_local.replace(" ", "T") + "-04:00").getTime(); x.ts = t; return t > lim && munDe(x.lon, x.lat) === key; }).sort(function (a, b) { return b.ts - a.ts; });
    if (T === "climatológica") { var d = (D.focos_puntos || {}).dias || [], u = d[d.length - 1], ult = d.slice(-7); R.foc = (((D.focos_puntos || {}).puntos) || []).filter(function (p) { return p[5] === f.properties.n && p[4] === f.properties.d && ult.indexOf(p[3]) >= 0; }); }
    if (T === "meteorológica" || T === "hidrológica") R.av = avisosSen().filter(function (a) { return a._t === T && (a.municipios || []).indexOf(key) >= 0 && (a._v || Date.parse((a.publicada || "").replace(" ", "T")) > lim); }).sort(function (a, b) { return (b._v ? 1 : 0) - (a._v ? 1 : 0) || b._n - a._n; });
    return R;
  }
  function xmConteos() { var c = {}, lim = Date.now() - PER * DIA, base = T === "salud" ? REG : evBase().filter(function (e) { return e.categoria === T && e.origen !== "modelo" && e.origen !== "sismo" && e.origen !== "foco"; }); base.forEach(function (e) { if (act(e) > lim && e.lat != null && e.lon != null) { var k = munDe(e.lon, e.lat); if (k) c[k] = (c[k] || 0) + 1; } }); if (T === "geológica") (((D.sismos_oficiales || {}).sismos) || []).forEach(function (x) { var t = new Date(x.fecha_local.replace(" ", "T") + "-04:00").getTime(); if (t > lim) { var k = munDe(x.lon, x.lat); if (k) c[k] = (c[k] || 0) + 1; } }); if (T === "meteorológica" || T === "hidrológica") avisosSen().forEach(function (a) { if (a._t === T && a._v) (a.municipios || []).forEach(function (k) { c[k] = (c[k] || 0) + 1; }); }); return c; }
  function xmFicha(f) {
    var R = xmDatos(f), key = R.key, out = $("xmOut"), n = f.properties.n, dep = f.properties.d, pts = [], h = '';
    R.ev.forEach(function (e) { if (e.lat != null) pts.push({lon: e.lon, lat: e.lat, c: COLN[Math.max(0, e.nivel == null ? 1 : e.nivel)], r: 7, t: e.titulo, u: "evento.html?id=" + encodeURIComponent(e.id), f: S.fecha(e.ts, true)}); });
    R.sis.forEach(function (x) { pts.push({lon: x.lon, lat: x.lat, c: x.mag >= 4 ? "#d7263d" : x.mag >= 3 ? "#f26a1b" : "#8d6e63", r: 4 + 2 * x.mag, t: "Sismo M " + x.mag.toFixed(1) + " · prof. " + x.prof_km + " km", u: null, f: x.fecha_local}); });
    R.foc.slice(0, 400).forEach(function (p) { pts.push({lon: p[1], lat: p[0], c: "#f03b20", r: 4, t: "Foco de calor · " + p[2] + " MW", u: null, f: p[3]}); });
    var tot = R.ev.length + R.sis.length + R.foc.length + R.av.length;
    h += '<div class="xm-h"><h3>' + S.esc(n) + '</h3><span class="nota">Municipio de ' + S.esc(dep) + ' · ' + PL + '</span></div>';
    h += '<div class="grid g2 xm-g"><div><div class="map" id="xmMap" style="height:400px"></div><div class="xm-b"><label class="ck"><input type="checkbox" id="xmSat"> Imagen satelital</label><span class="nota">' + (pts.length ? pts.length + ' punto(s) con ubicación. Toque un punto para ver el detalle.' : 'Sin puntos con coordenadas en este período.') + '</span></div></div><div>';
    if (T === "geológica") { var mx = R.sis.reduce(function (a, x) { return Math.max(a, x.mag); }, 0), pm = R.sis.length ? R.sis.reduce(function (a, x) { return a + x.prof_km; }, 0) / R.sis.length : 0; h += '<div class="xm-k"><div><b>' + R.sis.length + '</b><span>sismos (epicentro aquí)</span></div><div><b>' + (R.sis.length ? "M " + mx.toFixed(1) : "—") + '</b><span>magnitud máxima</span></div><div><b>' + (R.sis.length ? Math.round(pm) + " km" : "—") + '</b><span>profundidad media</span></div></div>' + (R.sis.length ? '<table class="t-mun"><tr><th>Fecha (hora local)</th><th>M</th><th>Prof.</th><th>Sentido</th></tr>' + R.sis.slice(0, 12).map(function (x) { return '<tr><td>' + x.fecha_local.slice(5, 16).replace("-", "/") + '</td><td><b>' + x.mag.toFixed(1) + '</b></td><td>' + x.prof_km + ' km</td><td>' + (x.probable_sentido ? "probable" : "—") + '</td></tr>'; }).join("") + '</table>' : '<p class="nota">Ningún sismo del Observatorio San Calixto con epicentro en este municipio.</p>'); }
    if (T === "meteorológica" || T === "hidrológica") h += '<h4 class="xm-t">Avisos del SENAMHI que incluyen este municipio</h4>' + (R.av.length ? R.av.map(function (a) { return '<a class="alert" href="' + S.esc(S.urlOk(a.pdf || a.url)) + '" target="_blank" rel="noopener" style="--c:' + COLN[Math.max(0, a._n)] + ';color:inherit;text-decoration:none"><div style="flex:1"><div class="t">' + S.esc(a.titulo) + '</div><div class="m">' + (a._v ? "Vigente" : "Vencido") + ' ' + S.esc(a.inicio || "") + ' → ' + S.esc(a.fin || "") + '</div></div><span class="badge b' + Math.max(0, a._n) + '">' + NIVT[Math.max(0, a._n)] + '</span></a>'; }).join("") : '<p class="nota">Sin avisos para este municipio en el período.</p>') + '<p class="nota"><a href="#s-mon" id="xmMon">Ver la serie histórica de temperatura, lluvia ' + (T === "hidrológica" ? "y caudal " : "") + 'de este municipio →</a></p>';
    if (T === "climatológica") { var fr = R.foc.reduce(function (a, p) { return a + p[2]; }, 0), sq = ((D.sequia || {}).departamentos || {})[dep] || {}; h += '<div class="xm-k"><div><b>' + R.foc.length + '</b><span>focos de calor (7 días)</span></div><div><b>' + Math.round(fr) + ' MW</b><span>potencia radiativa</span></div><div><b>' + (sq.spi3 != null ? (sq.spi3 > 0 ? "+" : "") + (+sq.spi3).toFixed(2) : "—") + '</b><span>SPI-3 de ' + S.esc(dep) + '</span></div></div><p class="nota"><a href="#s-mon" id="xmMon">Ver sequía, temperatura y lluvia históricas de este municipio →</a></p>'; }
    if (T !== "geológica" || R.ev.length) h += '<h4 class="xm-t">' + (T === "geológica" ? "Notas de prensa sobre este municipio" : "Eventos registrados en este municipio") + ' (' + R.ev.length + ')</h4>' + (R.ev.length ? '<div class="xm-l">' + R.ev.slice(0, 10).map(function (e) { return '<a class="alert" href="evento.html?id=' + encodeURIComponent(e.id) + '" style="--c:' + COLN[Math.max(0, e.nivel == null ? 1 : e.nivel)] + ';color:inherit;text-decoration:none"><div style="flex:1"><div class="t">' + S.esc(e.titulo) + '</div><div class="m">' + (S.viene(e.ts, act(e)) ? "desde el " + S.diaMes(e.ts) + " · última nota " : "") + S.fecha(act(e), true) + (e.lat == null ? ' · sin coordenadas' : '') + ' · ' + S.esc(e.fuente || e.origen || "") + (e.fallecidos ? ' · ' + e.fallecidos + ' fallecido(s)' : '') + (e.heridos ? ' · ' + e.heridos + ' herido(s)' : '') + '</div></div></a>'; }).join("") + '</div>' : '<p class="nota">Ningún evento de este tipo asociado a este municipio en el período.</p>');
    h += '</div></div>' + (tot ? '<div class="card" style="margin-top:12px"><h2>Actividad en este municipio</h2><div class="cap">Registros por día (' + PL + ').</div><div class="ch s" id="xmCh"></div></div>' : '');
    h += '<div class="card" style="margin-top:12px"><a class="btn p" href="municipio.html?d=' + encodeURIComponent(f.properties.d) + '&m=' + encodeURIComponent(f.properties.n) + '">Ficha territorial completa de ' + S.esc(f.properties.n) + '</a> <a class="btn" href="departamento.html?d=' + encodeURIComponent(f.properties.d) + '">Departamento de ' + S.esc(f.properties.d) + '</a></div><div class="card" style="margin-top:12px" id="xmPerfil"></div>';
    out.innerHTML = h;
    if (window.PERFIL) PERFIL.render($("xmPerfil"), f, {D: D});
    /* mini-mapa del municipio */
    if (XM.map) { try { XM.map.remove(); } catch (e) {} XM.map = null; }
    var g = f.geometry, ring = g.type === "Polygon" ? g.coordinates[0] : [].concat.apply([], g.coordinates.map(function (q) { return q[0]; })), b = [180, 90, -180, -90]; ring.forEach(function (c) { b = [Math.min(b[0], c[0]), Math.min(b[1], c[1]), Math.max(b[2], c[0]), Math.max(b[3], c[1])]; });
    pts.forEach(function (q) { b = [Math.min(b[0], q.lon), Math.min(b[1], q.lat), Math.max(b[2], q.lon), Math.max(b[3], q.lat)]; });
    var m = new maplibregl.Map({container: "xmMap", style: {version: 8, sources: {osm: {type: "raster", tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"], tileSize: 256, maxzoom: 19, attribution: "© OpenStreetMap"}, sat: {type: "raster", tiles: [ESRI("World_Imagery")], tileSize: 256, maxzoom: 17, attribution: "Esri, Maxar"}}, layers: [{id: "bg", type: "background", paint: {"background-color": X.css("--soft")}}, {id: "osm", type: "raster", source: "osm", paint: {"raster-opacity": .85}}, {id: "sat", type: "raster", source: "sat", layout: {visibility: "none"}}]}, bounds: [[b[0], b[1]], [b[2], b[3]]], fitBoundsOptions: {padding: 40, maxZoom: 13}, attributionControl: {compact: true}});
    m.addControl(new maplibregl.NavigationControl({showCompass: false}), "top-right"); XM.map = m;
    m.on("load", function () {
      m.addSource("mm", {type: "geojson", data: {type: "FeatureCollection", features: [f]}}); m.addLayer({id: "mm-f", type: "fill", source: "mm", paint: {"fill-color": COL, "fill-opacity": .12}}); m.addLayer({id: "mm-l", type: "line", source: "mm", paint: {"line-color": COL, "line-width": 3}});
      m.addSource("pp", {type: "geojson", data: {type: "FeatureCollection", features: pts.map(function (q) { return {type: "Feature", properties: {c: q.c, r: q.r, t: q.t, u: q.u || "", f: q.f}, geometry: {type: "Point", coordinates: [q.lon, q.lat]}}; })}});
      m.addLayer({id: "pp", type: "circle", source: "pp", paint: {"circle-radius": ["get", "r"], "circle-color": ["get", "c"], "circle-stroke-color": "#fff", "circle-stroke-width": 1.5, "circle-opacity": .9}});
      m.on("click", "pp", function (e) { var q = e.features[0].properties; new maplibregl.Popup().setLngLat(e.lngLat).setHTML('<div class="pop"><b>' + S.esc(q.t) + '</b>' + S.esc(q.f) + (q.u ? '<br><a href="' + S.esc(q.u) + '">Abrir ficha →</a>' : '') + '</div>').addTo(m); });
      m.on("mouseenter", "pp", function () { m.getCanvas().style.cursor = "pointer"; }); m.on("mouseleave", "pp", function () { m.getCanvas().style.cursor = ""; });
    });
    $("xmSat").onchange = function () { var v = this.checked; m.setLayoutProperty("sat", "visibility", v ? "visible" : "none"); m.setPaintProperty("osm", "raster-opacity", v ? 0 : .85); };
    if ($("xmCh")) { var C = {}, ks = dias(Math.min(PER, 60)); R.ev.forEach(function (e) { var k = S.diaKey(act(e)); C[k] = (C[k] || 0) + 1; }); R.sis.forEach(function (x) { var k = S.diaKey(x.ts); C[k] = (C[k] || 0) + 1; }); R.foc.forEach(function (p) { C[p[3]] = (C[p[3]] || 0) + 1; }); if (R.foc.length) ks = ks.slice(-7); X.chart("xmCh", {tooltip: {trigger: "axis"}, grid: {left: 34, right: 10, top: 10, bottom: 28}, xAxis: {type: "category", data: ks.map(function (k) { return k.slice(5); })}, yAxis: {type: "value", minInterval: 1}, series: [{type: "bar", data: ks.map(function (k) { return C[k] || 0; }), itemStyle: {color: COL, borderRadius: [4, 4, 0, 0]}}]}); }
    var lk = $("xmMon"); if (lk) lk.onclick = function (e) { e.preventDefault(); if (window.CLIMA) CLIMA.irMun(key); document.getElementById("s-mon").scrollIntoView({behavior: "smooth"}); };
    /* resalta también en el mapa nacional */
    var M0 = (window.__mapas || {}).mmap; if (M0) { var hz = function () { try { ["xs-f", "xs-l"].forEach(function (i) { if (M0.getLayer(i)) M0.removeLayer(i); }); if (M0.getSource("xs")) M0.removeSource("xs"); M0.addSource("xs", {type: "geojson", data: {type: "FeatureCollection", features: [f]}}); M0.addLayer({id: "xs-f", type: "fill", source: "xs", paint: {"fill-color": "#58a6ff", "fill-opacity": .2}}); M0.addLayer({id: "xs-l", type: "line", source: "xs", paint: {"line-color": "#0b5fd1", "line-width": 3}}); } catch (e) {} }; if (M0.loaded && M0.loaded()) hz(); else M0.once("load", hz); }
  }
  function exploradorInit() {
    var sd = $("xmDep"); if (!sd) return;
    sd.onchange = function () { if (sd.value) location.href = "departamento.html?d=" + encodeURIComponent(sd.value); };
    var q = new URLSearchParams(location.search).get("mun"); if (q) { var i0 = q.lastIndexOf(" ("); if (i0 > 0) location.replace("municipio.html?d=" + encodeURIComponent(q.slice(i0 + 2, -1)) + "&m=" + encodeURIComponent(q.slice(0, i0))); }
  }
  /* ---------- armado de la página ---------- */
  var CATS_INF = {"salud": "antropogénica"};
  function panel(k) {
    var P = $("pnl"); if (!k) { P.style.display = "none"; return; }
    P.style.display = "";
    if (k === "per") {
      P.innerHTML = '<h2>' + X.ic("doc") + 'Informe general de este tipo de evento por período</h2><div class="cap">Consolidado con gráficos, tabla y, en tipos climáticos, el monitoreo histórico; se imprime o se guarda en PDF.</div><div class="filtros"><label>Período<select id="rPer"><option value="7">7 días</option><option value="30" selected>30 días</option><option value="90">90 días</option><option value="365">12 meses</option></select></label><label>Departamento<select id="rDep"><option value="">Todos</option>' + S.DEPS.map(function (d) { return '<option>' + d + '</option>'; }).join("") + '</select></label></div><button class="btn p" id="rGo" style="margin-top:12px">' + X.ic("doc") + 'Generar informe</button>';
      $("rGo").onclick = function () { window.open("informes.html?cat=" + encodeURIComponent(CATS_INF[T] || T) + "&per=" + $("rPer").value + "&dep=" + encodeURIComponent($("rDep").value), "_blank"); };
    } else {
      P.innerHTML = '<h2>' + X.ic("list") + 'Buscar un hecho con varios datos</h2><div class="cap">Dé al menos 2 datos además del tipo (este módulo). El sistema califica cada hecho según cuántos datos coinciden y le muestra el porcentaje.</div>' +
        '<div class="filtros"><label>Lugar (municipio, departamento o calle)<input type="text" id="fL" placeholder="ej. Caranavi"></label><label>Fecha aproximada<input type="date" id="fF"></label><label>Palabra clave<input type="text" id="fK" placeholder="ej. bus, dengue, M 4, bloqueo"></label>' + (T === "salud" || T === "antropogénica" || T === "tecnológica" ? '<label>Víctimas<select id="fV"><option value="">No sé</option><option value="f">Con fallecidos</option><option value="h">Con heridos</option></select></label>' : '') + '</div><div id="hRes" style="margin-top:10px"></div>';
      var tm = null; ["fL", "fF", "fK", "fV"].forEach(function (i) { var el = $(i); if (el) el.oninput = el.onchange = function () { clearTimeout(tm); tm = setTimeout(buscarHecho, 200); }; });
      buscarHecho();
    }
    P.scrollIntoView({behavior: "smooth", block: "nearest"});
  }
  function buscarHecho() {
    var L = $("fL").value.trim(), F = $("fF").value, K = $("fK").value.trim(), V = $("fV") ? $("fV").value : "", dados = [L, F, K, V].filter(Boolean).length;
    if (dados < 2) { $("hRes").innerHTML = '<div class="resmsg no">Dé al menos 2 datos (lugar, fecha, palabra clave' + ($("fV") ? " o víctimas" : "") + ').</div>'; return; }
    var base = T === "salud" ? REG : evBase().filter(function (e) { return e.categoria === T && e.origen !== "modelo"; }), nl = norm(L), nk = norm(K), tf = F ? new Date(F + "T12:00:00-04:00").getTime() : 0;
    var peso = {l: L ? 35 : 0, f: F ? 25 : 0, k: K ? 25 : 0, v: V ? 15 : 0}, tot = peso.l + peso.f + peso.k + peso.v;
    var r = base.map(function (e) {
      var tx = norm(e.titulo + " " + (e.lugar || "") + " " + (e.departamentos || []).join(" ") + " " + (e.detalle || "")), pts = 0, ok = [];
      if (L && nl.split(" ").every(function (w) { return tx.indexOf(w) >= 0; })) { pts += peso.l; ok.push("lugar"); }
      if (F) { var d = Math.abs(e.ts - tf) / DIA; if (d <= 2) { pts += peso.f; ok.push("fecha"); } else if (d <= 7) { pts += peso.f * .5; ok.push("fecha (±7 d)"); } }
      if (K && nk.split(" ").every(function (w) { return tx.indexOf(w) >= 0; })) { pts += peso.k; ok.push("palabra clave"); }
      if (V) { var c = e.cifras || {}, f = c.fallecidos != null ? c.fallecidos : (e.fallecidos || 0), h = c.heridos != null ? c.heridos : (e.heridos || 0); if ((V === "f" && f > 0) || (V === "h" && h > 0)) { pts += peso.v; ok.push("víctimas"); } }
      return {e: e, p: Math.round(100 * pts / tot), ok: ok};
    }).filter(function (x) { return x.p >= 25; }).sort(function (a, b) { return b.p - a.p || b.e.ts - a.e.ts; });
    var mejor = r.length ? r[0].p : 0, q = [L, K].filter(Boolean).join(" ") + (F ? " " + F : ""), fuerte = mejor >= 60;
    $("hRes").innerHTML = '<div class="resmsg ' + (fuerte ? "si" : "no") + '">' + (fuerte ? "Se encontró el hecho con <b>" + mejor + " %</b> de coincidencia." : r.length ? "Hay posibles coincidencias, pero ninguna segura (la mejor: " + mejor + " %)." : "No se encontró ningún hecho que coincida en la base de este tipo.") + '</div>' +
      r.slice(0, 5).map(function (x) { return '<div style="border-bottom:1px solid var(--line);padding:7px 0;display:flex;gap:10px;align-items:flex-start"><div class="badge" style="background:' + (x.p >= 60 ? "#2e9e5b" : "#f5a000") + ';min-width:48px;text-align:center">' + x.p + ' %</div><div><a href="evento.html?id=' + encodeURIComponent(x.e.id) + '" target="_blank"><b>' + S.esc(x.e.titulo.slice(0, 100)) + '</b></a><div class="nota">' + S.fecha(x.e.ts, true) + ' · coinciden: ' + x.ok.join(", ") + ' · abrir ficha con mapa, gráficos y PDF</div></div></div>'; }).join("") +
      '<div style="margin-top:10px"><div class="nota">' + (fuerte ? "¿Quiere más detalle (lectura de notas, cifras por medio)? " : "Para buscarlo en la prensa de 12 meses y en fuentes oficiales: ") + 'copie este texto, abra el formulario y péguelo. El informe llega a su correo en unos 5–10 minutos.</div><div style="display:flex;gap:8px;margin-top:6px;flex-wrap:wrap"><input type="text" readonly id="fQ" value="' + S.esc(q) + '" style="flex:1;min-width:200px" onclick="this.select()"><button class="btn s" onclick="var i=document.getElementById(\'fQ\');i.select();document.execCommand(\'copy\');this.textContent=\'Copiado\'">' + X.ic("doc") + 'Copiar</button><a class="btn p s" href="' + S.URL_PEDIR + '" target="_blank" rel="noopener">' + X.ic("db") + 'Abrir formulario</a><a class="btn s" href="tema.html?q=' + encodeURIComponent(q) + '" target="_blank">' + X.ic("list") + 'Ver en Informe por tema</a></div></div>';
  }
  var REG = [];
  function registro(arr, titulo) {
    var hoyK = S.diaKey(Date.now()), f = arr.filter(function (e) { return act(e) > Date.now() - PER * DIA || (e.origen === "senamhi" && ((e.cifras || {}).fin || "") >= hoyK); }).sort(function (a, b) { return act(b) - act(a); });
    return '<details class="ayuda" id="s-reg" style="margin-top:14px"><summary>' + X.ic("list") + titulo + ' (' + f.length + ')</summary><div class="ayuda-c" style="overflow:auto;max-height:480px"><table><tr><th>Fecha</th><th>Evento</th><th>Lugar</th><th>Nivel</th><th>Confianza</th><th>Fuente</th></tr>' + f.slice(0, 120).map(function (e) { return '<tr><td style="white-space:nowrap">' + S.fecha(e.ts, true) + (act(e) - e.ts > 36e5 ? '<br><small style="color:#2e9e5b">actualizado ' + S.fecha(act(e), true) + '</small>' : "") + '</td><td><a href="evento.html?id=' + encodeURIComponent(e.id) + '">' + S.esc(e.titulo) + '</a></td><td>' + S.esc(e.lugar || (e.departamentos || []).join(", ")) + '</td><td>' + X.nivBadge(e) + '</td><td>' + X.confBadge(e) + '</td><td>' + (e.origen === "prensa" && e.fuente ? S.esc(e.fuente) : X.badgeOrigen(e)) + '</td></tr>'; }).join("") + '</table></div></details>';
  }
  var CLIM_MODO = {"meteorológica": "meteo", "hidrológica": "hidro", "climatológica": "clima"}, CLIM = CLIM_MODO[T];
  function render() {
    var B = T === "geológica" ? bGeo() : T === "meteorológica" ? bMeteo() : T === "hidrológica" ? bHidro() : T === "climatológica" ? bClima() : T === "biológica" ? bBio() : T === "salud" ? bSalud() : bPrensa();
    REG = B.reg || [];
    var h = '<nav class="tnav" aria-label="Ruta">' + X.migas() + '</nav><div class="mhero" style="--c:' + COL + '"><h1>' + X.ic(T === "salud" ? "heart" : (X.CATICON[T] || "shield")) + CDEF.n + '</h1><p>' + CDEF.def + '</p><div class="src">' + CDEF.fu.map(function (s) { return '<span>' + S.esc(s) + '</span>'; }).join("") + '</div></div>';
    h += '<div class="mbar" id="mbar"><div class="mb-g"><span class="mb-l">Ir a</span><a href="#s-mapa" class="btn s">' + X.ic("map") + 'Mapa</a><a href="#s-mun" class="btn s">' + X.ic("map") + 'Departamento / municipio</a>' + (CLIM ? '<a href="#s-mon" class="btn s">' + X.ic("pulse") + 'Monitoreo' + '</a>' : '') + '<a href="#s-sub" class="btn s">' + X.ic("list") + 'Subtipos y niveles</a><a href="#s-graf" class="btn s">' + X.ic("pulse") + 'Gráficos</a>' + (B.extra ? '<a href="#s-act" class="btn s">' + X.ic("heart") + 'Actualizaciones</a>' : '') + '<a href="#s-reg" class="btn s">' + X.ic("db") + 'Registro</a></div><div class="mb-g"><span class="mb-l">Acciones</span><label class="btn s" style="cursor:default">Periodo <select id="selPer" style="margin-left:6px;background:transparent;color:inherit;border:0;font:inherit"><option value="1">24 horas</option><option value="7">7 días</option><option value="30">30 días</option><option value="365">1 año</option><option value="0">Todo</option></select></label><a class="btn p s" id="bInf" href="informes.html?cat=' + encodeURIComponent(CATS_INF[T] || T) + '&per=' + (PER >= 36500 ? 400 : PER) + '" target="_blank" rel="noopener" data-tip="Abre el informe de situación con este tipo de evento y este período ya elegidos">' + X.ic("doc") + 'Reporte de este tipo de evento (PDF)</a><button class="btn p s" data-p="hecho">' + X.ic("list") + 'Buscar un hecho</button><a class="btn s" href="indicadores.html?t=' + encodeURIComponent(T) + '" target="_blank" data-tip="Qué mide cada indicador de este tipo: definición, fórmula, fuente y límite">' + X.ic("info") + 'Definiciones' + '</a><a class="btn s" href="datos/eventos_unificados.csv" download>' + X.ic("dl") + 'Base (CSV)</a></div></div><div class="card" id="pnl" style="display:none;margin-bottom:14px"></div>';
    h += '<div class="grid g4" style="margin-bottom:6px">' + (B.kpiF ? B.kpiF() : B.kpis) + '</div>' + filtrosHtml(B);
    h += '<div class="secb" id="s-mapa" style="--c:' + COL + '">Mapa y situación vigente</div><div class="grid g21"><div class="card"><h2>' + X.ic("map") + B.map.t + '</h2><div class="cap">' + B.map.c + '</div><div class="map" id="mmap" style="height:' + (T === "geológica" ? 600 : 470) + 'px"></div></div><div class="card"><h2>' + X.ic("shield") + B.vig.t + '</h2><div style="max-height:500px;overflow:auto">' + B.vig.h + '</div></div></div>';
    if (T !== "salud") h += '<div id="eviP"></div>';
    h += exploradorHtml();
    if (CLIM) h += CLIMA.seccion(CLIM, {col: COL, geoMun: D.geoMun, colN: COLN, nivT: NIVT, avisos: function (k) { return avisosSen().filter(function (a) { return a._v && (a.municipios || []).indexOf(k) >= 0; }); }});
    h += '<div class="secb" id="s-sub" style="--c:' + COL + '">Subtipos y nivel de importancia</div><div class="card"><div class="cap">Cada fenómeno dentro de este tipo, desglosado por nivel (últimos 30 días). El nivel viene de la fuente oficial cuando existe; en prensa es «sin nivel» hasta que se confirme.</div><div class="ch s" id="chSub"></div></div>';
    if (B.extra) h += B.extra;
    if (T === "biológica") h += bioHtml(B.bio); else h += '<div class="secb" id="s-graf" style="--c:' + COL + '">' + (T === "meteorológica" || T === "hidrológica" ? "Avisos oficiales del SENAMHI: análisis" : "Indicadores y gráficos de análisis") + '</div><div class="grid g3">' + B.charts.map(function (c) { return card(c.t, c.c, c.id, "s", c.extra); }).join("") + '</div>';
    if (T !== "biológica") h += registro(B.reg, "Registro de eventos");
    h = h.replace(/Últimos 30 días/g, PLU).replace(/\(30 días\)/g, "(" + PL + ")").replace(/30 días/g, PL);
    $("app").innerHTML = h; if (window.EVI && T !== "salud") EVI.panel("eviP", T, D);
    (function () { var s = document.getElementById("selPer"); if (!s) return; s.value = String(PER >= 36500 ? 0 : PER); s.onchange = function () { var u = new URL(location.href); u.searchParams.set("p", s.value); location.href = u.toString(); }; })();
    mapa("mmap", B.map.f); if (B.vig && B.vig.hook) B.vig.hook(B); filtrosInit(B);
    exploradorInit();
    if (CLIM) CLIMA.iniciar(CLIM, {col: COL, geoMun: D.geoMun, colN: COLN, nivT: NIVT, avisos: function (k) { return avisosSen().filter(function (a) { return a._v && (a.municipios || []).indexOf(k) >= 0; }); }});
    var arrSub = T === "salud" ? B.reg : evBase().filter(function (e) { return e.categoria === T && e.origen !== "modelo" && act(e) > Date.now() - PER * DIA; });
    subNivel("chSub", arrSub);
    if (T === "biológica") bioCharts(B); else B.charts.forEach(function (c) { c.f(); });
    [].forEach.call(document.querySelectorAll("#mbar [data-p]"), function (b) { b.onclick = function () { panel(b.dataset.p); }; });
  }
  function bioHtml(b) {
    var h = '<div class="secb" style="--c:' + COL + '">Vigilancia oficial (OPS · OMS · Ministerio de Salud y Deportes)</div><div class="grid g2">' + B_c("b1", "t") + B_c("b2", "t") + '</div><div class="grid g2" style="margin-top:16px">' + B_c("b3", "t") + B_c("b4", "t") + '</div>';
    h += '<div class="grid g2" style="margin-top:16px"><div class="card"><h2>' + X.ic("shield") + 'Alertas y publicaciones vigentes (60 días)</h2><div class="cap">Ordenadas por prioridad de vigilancia para Bolivia.</div><div style="max-height:460px;overflow:auto">' + (b.vig.slice().sort(function (a, c) { var r = {Alta: 0, Media: 1, Baja: 2}; return r[a._c.prio] - r[c._c.prio] || Date.parse(c.fecha) - Date.parse(a.fecha); }).map(function (x) { return '<a class="alert" href="' + S.esc(S.urlOk(x.url)) + '" target="_blank" rel="noopener" style="--c:' + PRIOC[x._c.prio] + ';color:inherit;text-decoration:none"><div style="flex:1"><div class="t">' + S.esc(x.titulo) + '</div><div class="m">' + S.esc(x.fuente) + ' · ' + S.esc(x.fecha) + ' · ' + x._c.tipo + ' · ' + x._c.enf + (x._c.bol ? ' · menciona Bolivia' : '') + '</div></div><span class="badge" style="background:' + PRIOC[x._c.prio] + '">Prioridad ' + x._c.prio.toLowerCase() + '</span></a>'; }).join("") || '<p class="nota">No hay publicaciones vigentes.</p>') + '</div></div>';
    h += '<div class="card"><h2>' + X.ic("doc") + 'Boletín epidemiológico del Ministerio de Salud y Deportes</h2>' + (b.bol[0] ? '<div class="nota" style="margin-bottom:6px">Semana epidemiológica ' + b.bol[0].semana + ' · ' + S.esc(b.bol[0].periodo) + ' · <a href="' + S.esc(S.urlOk(b.bol[0].url)) + '" target="_blank" rel="noopener">abrir boletín</a></div><ul style="margin:0 0 0 18px;font-size:13px">' + (b.bol[0].frases || []).slice(0, 8).map(function (f) { return '<li style="margin-bottom:5px">' + S.esc(f) + '</li>'; }).join("") + '</ul>' : '<p class="nota">Sin boletín leído todavía.</p>') + '</div></div>';
    h += '<div class="card" style="margin-top:16px"><h2>' + X.ic("info") + 'Declaratorias de alerta (internacional · nacional · departamental · municipal)</h2><div class="cap">Las declaratorias no tienen una fuente abierta automática: se registran en el archivo <b>docs/declaratorias.json</b> (fecha, ámbito, nivel, evento, norma, enlace).</div>' + (b.dec.length ? '<table><tr><th>Fecha</th><th>Ámbito</th><th>Nivel</th><th>Evento</th><th>Norma</th></tr>' + b.dec.map(function (d) { return '<tr><td>' + S.esc(d.fecha || "") + '</td><td>' + S.esc(d.ambito || "") + '</td><td>' + S.esc(d.nivel || "") + '</td><td>' + S.esc(d.evento || "") + '</td><td>' + (d.url ? '<a href="' + S.esc(S.urlOk(d.url)) + '" target="_blank">' + S.esc(d.norma || "ver") + '</a>' : S.esc(d.norma || "")) + '</td></tr>'; }).join("") + '</table>' : '<p class="nota">Aún no hay declaratorias registradas.</p>') + '</div>';
    h += '<div class="sep"><div class="secb" style="--c:#7a8aa3">Prensa sobre salud en Bolivia <small class="nota">(preliminar, no verificada — separada de la vigilancia oficial)</small></div><div class="grid g3">' + B_c("b5") + B_c("b6") + '<div class="card"><h2>Notas recientes</h2><div style="max-height:260px;overflow:auto">' + lista(b.pr, 8) + '</div></div></div></div>';
    return h;
  }
  function B_c(id, cls) { var m = {b1: ["Prioridad de vigilancia → enfermedad", "Anillo interior = prioridad (criterio del sistema, no oficial); anillo exterior = enfermedad. Publicaciones vigentes."], b2: ["Mapa de calor: enfermedad por semana", "Publicaciones OPS/OMS/ECDC en 12 semanas; más oscuro = más publicaciones."], b3: ["Línea de tiempo de publicaciones", "Cada punto es una publicación OPS/OMS (tamaño = prioridad)."], b4: ["Flujo: fuente → tipo → prioridad", "Cada cinta une una fuente con el tipo de publicación y su prioridad."], b5: ["Prensa: enfermedades mencionadas", "Mapa de árbol, últimos 90 días (preliminar)."], b6: ["Prensa: notas por día", "Línea punteada = promedio móvil de 7 días."]}[id]; return card(m[0], m[1], id, cls || "s"); }
  function bioCharts(B) {
    B.charts.forEach(function (c) { c.f(); });
    var pr = B.bio.pr, now = Date.now(), p90 = pr.filter(function (e) { return e.ts > now - 90 * DIA; });
    var o5 = contar(p90, function (e) { return enfermedad(e.titulo); }), k5 = Object.keys(o5);
    if (k5.length) X.chart("b5", {tooltip: {formatter: function (q) { return S.esc(q.name) + ": " + q.value + " nota(s)"; }}, series: [{type: "treemap", roam: false, nodeClick: false, breadcrumb: {show: false}, top: 4, bottom: 4, left: 4, right: 4, label: {show: true, formatter: "{b}\n{c}", fontSize: 11.5, color: "#fff"}, itemStyle: {borderColor: X.css("--card"), borderWidth: 2, gapWidth: 2}, data: k5.map(function (k) { var mx5 = Math.max.apply(null, k5.map(function (z) { return o5[z]; })), f = mx5 > 1 ? (o5[k] - 1) / (mx5 - 1) : 1, pal = ["#b88ac9", "#a05cb8", "#8e24aa", "#6a1b9a", "#4a148c"]; return {name: k, value: o5[k], itemStyle: {color: pal[Math.min(4, Math.floor(f * 4.99))]}}; })}]});
    else $("b5").innerHTML = '<div class="vacio">Sin notas de prensa en 90 días.</div>';
    var ks = dias(Math.min(ND, 30)), c6 = contar(pr, function (e) { return S.diaKey(e.ts); }), v6 = ks.map(function (k) { return c6[k] || 0; }), ma = v6.map(function (_, i) { var a = v6.slice(Math.max(0, i - 6), i + 1); return Math.round(a.reduce(function (x, y) { return x + y; }, 0) / a.length * 10) / 10; });
    X.chart("b6", {tooltip: {trigger: "axis"}, legend: {top: 0}, grid: {left: 30, right: 10, top: 30, bottom: 26}, xAxis: {type: "category", data: ks.map(function (k) { return k.slice(8) + "/" + k.slice(5, 7); }), boundaryGap: false, axisLabel: {fontSize: 10}}, yAxis: {type: "value", minInterval: 1}, series: [{name: "Notas por día", type: "line", data: v6, smooth: .25, symbol: "circle", symbolSize: 5, itemStyle: {color: "#8e24aa"}, areaStyle: {opacity: .15}}, {name: "Promedio móvil 7 d", type: "line", data: ma, smooth: true, symbol: "none", lineStyle: {type: "dashed", width: 2, color: "#c9a0dc"}, itemStyle: {color: "#c9a0dc"}}]});
    registroBio();
  }
  function registroBio() { }
  X.datos().then(function (d) {
    D = d; X.live(d.eventos_unificados && d.eventos_unificados.generado);
    var opt = function (u) { return fetch(u + "?t=" + Date.now()).then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; }); };
    Promise.all([opt("declaratorias.json"), opt("fuentes_nuevas.json"), opt("hechos.json")]).then(function (r) { D.declaratorias = r[0]; D.nuevas = r[1] ? r[1].datos || {} : {}; D.hx = adaptarHechos(r[2]); D.hxModelo = r[2] && r[2].modelo; render(); });
  }).catch(function (e) { $("app").innerHTML = '<div class="card vacio">No se pudieron cargar los datos: ' + S.esc(e.message) + '</div>'; });
})();
