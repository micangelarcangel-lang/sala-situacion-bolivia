/* Módulo Geológica: sismos (mapa de epicentros por magnitud y profundidad), exposición por radio, derrumbes/deslizamientos de prensa y antecedentes.
   Mapa: epicentros como anillos (tamaño = magnitud, color = profundidad, opacidad = antigüedad, pulso = últimas 24 h); contexto a pedido desde «Capas»; datos solo al pasar el cursor. */
var GEO = (function () {
  var LG = {d: "", m: ""}, S = SALA, X = S2, A, T, Q = [], P = [], st = {p: 30, m: 0, pr: false, vias: false, pob: false, sal: false, eme: false}, VIA = null, sel = null, selD = null, map = null, PN = null, LAT = 0, DEPC = {}, rq = 0, MK = [], baseAct = "calles", bErr = {}, bOk = {};
  var PROF = [[70, "Superficial (< 70 km)", "#d7263d"], [300, "Intermedio (70–300 km)", "#f2a41b"], [1e5, "Profundo (> 300 km)", "#4f5bd5"]];
  var BOL = /bolivia|la paz|potos|cochabamba|santa cruz|tarija|oruro|beni|pando|chuquisaca|yungas|el alto/i;
  function esc(s) { return S.esc(s == null ? "" : String(s)); }
  function fmt(n, d) { return d ? (n == null ? "—" : Number(n).toFixed(d).replace(".", ",")) : A.fmt(n); }
  function pc(km) { for (var i = 0; i < 3; i++) if (km < PROF[i][0]) return i; return 2; }
  function hav(a, b, c, d) { var r = Math.PI / 180, dl = (c - a) * r, dn = (d - b) * r, q = Math.sin(dl / 2) * Math.sin(dl / 2) + Math.cos(a * r) * Math.cos(c * r) * Math.sin(dn / 2) * Math.sin(dn / 2); return 12742 * Math.asin(Math.sqrt(q)); }
  function hora(ts) { return new Date(ts).toLocaleString("es-BO", {timeZone: "America/La_Paz", day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", hour12: false}); }
  function hace(ts) { var h = (Date.now() - ts) / 36e5; return h < 1 ? "hace " + Math.max(1, Math.round(h * 60)) + " min" : h < 48 ? "hace " + Math.round(h) + " h" : "hace " + Math.round(h / 24) + " días"; }
  function circulo(lat, lon, km) { var o = [], i, r = Math.PI / 180; for (i = 0; i <= 64; i++) { var a = i / 64 * 2 * Math.PI, dl = km / 111.32 * Math.cos(a), dn = km / (111.32 * Math.cos(lat * r)) * Math.sin(a); o.push([lon + dn, lat + dl]); } return o; }

  function preparar(D, off) {
    var of = (off.sismos || []).map(function (s) { return {id: s.id, ts: Date.parse(s.fecha_local.replace(" ", "T") + "-04:00"), lat: s.lat, lon: s.lon, mag: s.mag, prof: s.prof_km, lugar: (s.provincia ? s.provincia + ", " : "") + s.departamento, dep: s.departamento, fuente: s.fuente, sentido: !!s.probable_sentido}; });
    D.ev.filter(function (e) { return e.origen === "usgs" && e.lat != null; }).forEach(function (e) {
      var m = /M\s*([\d.]+)/.exec(e.titulo), p = /(\d+(?:[.,]\d+)?)\s*km/.exec(e.detalle || ""); if (!m) return;
      if (of.some(function (o) { return Math.abs(o.ts - e.ts) < 180000 && hav(o.lat, o.lon, e.lat, e.lon) < 150; })) return;
      var mu = T.donde(e.lat, e.lon); of.push({id: e.id, ts: e.ts, lat: e.lat, lon: e.lon, mag: +m[1], prof: p ? +p[1].replace(",", ".") : null, lugar: e.lugar, dep: mu ? mu.d : "fuera de Bolivia", fuente: "USGS", sentido: false});
    });
    of.sort(function (a, b) { return b.ts - a.ts; }); return of;
  }
  function prensa(D) {
    var G = D.ev.filter(function (e) { return e.categoria === "geológica" && e.origen === "prensa"; }), out = {sis: [], mm: [], sin: [], desc: 0};
    G.forEach(function (e) {
      var loc = (e.departamentos && e.departamentos.length) || e.lat != null, tipo = /sismo|terremoto|tembl/i.test(e.titulo) ? "sis" : "mm";
      if (loc) out[tipo].push(e); else if (BOL.test(e.titulo)) out.sin.push(e); else out.desc++;
    });
    return out;
  }
  function enLugar(q) { if (!LG.d) return true; if (LG.m) { var m = T.M[LG.d + "|" + LG.m]; if (!m._c) m._c = A.cenPoly(m.f.geometry); return hav(q.lat, q.lon, m._c[1], m._c[0]) <= 50; } return q.dep === LG.d; }
  function filtrado() { var t0 = st.p ? Date.now() - st.p * 864e5 : 0; return Q.filter(function (q) { return q.ts >= t0 && q.mag >= st.m && enLugar(q); }); }
  /* ---- infraestructura y población: código común en mapaz.js (OpenStreetMap vía HOT/HDX; población: malla WorldPop+INE o, si no existe, municipios INE) ---- */
  var INFN = {hosp: "Hospital (por nombre)", cli: "Centro, puesto o clínica", cons: "Consultorio", bom: "Bomberos", res: "Rescate", pol: "Policía"};
  function expo(lat, lon, radios, km) { return MAPAZ.expo(lat, lon, radios, km); }
  function primero(C, ks) { for (var i = 0; i < C.length; i++) if (ks.indexOf(C[i].p.k) >= 0) return C[i]; return null; }
  function eTNT(M) { var t = Math.pow(10, 1.5 * M + 4.8) / 4.184e9; return t < 1 ? fmt(Math.max(1, Math.round(t * 1000))) + " kg de TNT" : t < 1000 ? fmt(t, t < 10 ? 1 : 0) + " t de TNT" : fmt(t / 1000, 1) + " kt de TNT"; }
  function claseM(m) { return m < 4 ? ["menor", "Suele sentirse, rara vez causa daños."] : m < 5 ? ["ligero", "Se nota el movimiento de objetos y ruidos en interiores; daños significativos poco probables."] : m < 6 ? ["moderado", "Puede dañar edificios mal construidos en zonas pequeñas; daño leve en los bien diseñados."] : m < 7 ? ["fuerte", "Puede ser destructivo en áreas de hasta ~160 km en zonas pobladas."] : ["mayor", "Puede causar daño grave en zonas extensas."]; }
  var EX = null, DX = null;

  function html() {
    return '<nav class="tnav" aria-label="Ruta">' + X.migas() + '</nav><h1 class="th">Geológica <small>sismos, derrumbes y deslizamientos</small></h1>' +
      '<div class="cap">Fuentes: Observatorio San Calixto (boletín sísmico), USGS y prensa. Registro disponible desde el ' + desde() + ': <b>sirve para vigilancia, no para estimar frecuencia ni amenaza</b>. Información preliminar.</div>' +
      '<div class="gpulso"><div class="card gult" id="gUlt"></div><div class="gkp" id="gK"></div><div class="card gsp"><h3>Ritmo diario</h3><div id="gSp" style="height:112px"></div><div class="nota" id="gSpN"></div></div></div>' +
      '<div class="xq"><div class="xs1" id="lgBox"></div><div class="xs1"><b>Período</b><select id="gP"><option value="7">Últimos 7 días</option><option value="30" selected>Últimos 30 días</option><option value="0">Todo lo disponible</option></select></div>' +
      '<div class="xs1"><b>Magnitud mínima</b><select id="gM"><option value="0">Todas</option><option value="3.5">≥ 3,5</option><option value="4">≥ 4</option><option value="5">≥ 5</option></select></div>' +
      '</div>' +
      '<div class="xhelp" id="gH"></div><div class="xg"><div class="xmw"><div class="xtool"><span class="xtl">Mapa base</span><button data-b="calles" class="on">Calles</button><button data-b="topo">Relieve</button><button data-b="sat">Satélite</button><button data-b="none">Sin mapa</button></div><div style="position:relative"><div class="xmap" id="gMap"></div><div id="gCapas"></div><div class="xav" id="gAv" style="top:14px" hidden></div></div><div class="xleg" id="gL"></div></div>' +
      '<div class="xside"><div id="gDet"></div></div></div><div id="eviP"></div>' +
      '<div class="g3"><div class="card"><h3>Magnitud y energía en el tiempo</h3><div id="gCh" style="height:250px"></div><p class="nota" id="gChN"></p></div>' +
      '<div class="card"><h3>Corte de profundidad</h3><div id="gCor" style="height:250px"></div><p class="nota" id="gCorN"></p></div>' +
      '<div class="card"><h3 id="gMmT">Sismos por municipio</h3><div class="gmm" id="gMm"></div><div class="leg" id="gMmL"></div><p class="nota" id="gMmN"></p></div></div>' +
      '<div class="card" style="margin-top:12px"><div class="xtabs"><button class="on" data-s="gTs">Sismos (lista)</button><button data-s="gTm">Prensa geológica</button><button data-s="gTa">Antecedentes 1970–2015</button></div><div id="gTs"></div><div id="gTm" style="display:none"></div><div id="gTa" style="display:none"></div></div>';
  }
  function $(i) { return document.getElementById(i); }
  function desde() { var t = Q.length ? Q[Q.length - 1].ts : Date.now(); return new Date(t).toLocaleDateString("es-BO", {timeZone: "America/La_Paz", day: "numeric", month: "short", year: "numeric"}).replace(/\./g, ""); }

  function fc(f) { return {type: "FeatureCollection", features: f}; }
  function geoSism(L) { return fc(L.map(function (q) { return {type: "Feature", geometry: {type: "Point", coordinates: [q.lon, q.lat]}, properties: {id: q.id, mag: q.mag, c: PROF[q.prof == null ? 1 : pc(q.prof)][2], ed: Math.max(0, Math.round((Date.now() - q.ts) / 36e5)), s: sel && sel.id === q.id ? 1 : 0}}; })); }
  /* ajuste a la vía (derrumbes_via.json, lo calcula GitHub Actions con OpenStreetMap): solo se usa si la nota habla de una vía y se encontró una coincidencia razonable */
  function viaDe(e) { var it = VIA && VIA.items && VIA.items[e.id]; return it && (it.precision === "texto" || it.precision === "cercana") ? it : null; }
  function geoPrensa() {
    return fc(st.pr ? P.mm.filter(function (e) { return e.lat != null && LUGAR.ev(T, LG, e); }).map(function (e) {
      var v = viaDe(e), it = VIA && VIA.items && VIA.items[e.id];
      return {type: "Feature", geometry: {type: "Point", coordinates: v ? [v.lon, v.lat] : [e.lon, e.lat]}, properties: {id: e.id, t: e.titulo, f: e.fuente || "", u: e.metodo || "ubicación aproximada", s: selD && selD.id === e.id ? 1 : 0,
        v: v ? 1 : 0, cl: v ? v.via.clase : "", vn: v ? (v.via.nombre || "vía sin nombre") + (v.via.ref ? " · ruta " + v.via.ref : "") : "", vt: v ? v.via.tipo_es : "", dm: v ? v.dist_ajuste_m : 0, pc: v ? v.precision : "", sv: !v && it ? (it.motivo || "") : (!it ? "aún no calculada" : "")}};
    }) : []);
  }
  function geoVia() {
    var f = []; if (st.pr) P.mm.forEach(function (e) { var v = viaDe(e); if (v && v.tramo && v.tramo.length > 1 && e.lat != null && LUGAR.ev(T, LG, e)) f.push({type: "Feature", geometry: {type: "LineString", coordinates: v.tramo}, properties: {cl: v.via.clase, id: e.id}}); });
    return fc(f);
  }
  function geoExp() {
    var f = [];
    if (sel && EX) EX.mu.forEach(function (x) { f.push({type: "Feature", geometry: x.m.f.geometry, properties: {pob: x.m.pob == null ? -1 : x.m.pob, n: x.m.n}}); });
    else if (selD && DX && DX.m) f.push({type: "Feature", geometry: DX.m.f.geometry, properties: {pob: DX.m.pob == null ? -1 : DX.m.pob, n: DX.m.n}});
    return fc(f);
  }
  function geoAn() {
    var f = [];
    if (sel) [100, 50, 25].forEach(function (r) { f.push({type: "Feature", geometry: {type: "Polygon", coordinates: [circulo(sel.lat, sel.lon, r)]}, properties: {r: r, u: 0}}); });
    else if (selD && selD.lat != null) { [25, 10].forEach(function (r) { f.push({type: "Feature", geometry: {type: "Polygon", coordinates: [circulo(selD.lat, selD.lon, r)]}, properties: {r: r, u: 0}}); }); if (DX && DX.rad > 0) f.push({type: "Feature", geometry: {type: "Polygon", coordinates: [circulo(selD.lat, selD.lon, DX.rad)]}, properties: {r: 0, u: 1}}); }
    return fc(f);
  }
  function geoInf() {
    var C = sel && EX ? EX.C : selD && DX ? DX.C : [];
    if (!C.length && (st.sal || st.eme)) return MAPAZ.infTodos(function (p) { return !LG.d || p.dep === LG.d; }).map(MAPAZ.infoFeat);
    return C.map(MAPAZ.infoFeat);
  }
  function limpiaMK() { MK.forEach(function (m) { m.remove(); }); MK = []; }
  function marca(html, cls, lon, lat, anchor) { var el = document.createElement("div"); el.className = cls; el.innerHTML = html; MK.push(new maplibregl.Marker({element: el, anchor: anchor || "center"}).setLngLat([lon, lat]).addTo(map)); }
  function etiquetas() { limpiaMK(); }
  function fmtP(n) { return n >= 1e6 ? fmt(n / 1e6, 1) + " M" : A.fmt(n); }
  function leyenda() {
    var g = function (t, body) { return '<div class="glg"><b>' + t + '</b><div>' + body + '</div></div>'; }, h = '';
    var ani = function (px, c) { return '<i class="gar" style="width:' + px + 'px;height:' + px + 'px;--c:' + c + '"></i>'; };
    h += g("Epicentros (un anillo por sismo)", '<span class="xs">' + ani(9, "#9aa7bd") + ani(14, "#9aa7bd") + ani(22, "#9aa7bd") + ' tamaño = magnitud (3 · 4 · 5)</span><br>' + PROF.map(function (p) { return '<span>' + ani(13, p[2]) + p[1] + '</span>'; }).join(" ") + '<br><small>Color = profundidad · más tenue = más antiguo · el anillo que late = ocurrió en las últimas 24 h</small>');
    if (sel) h += g("Distancia al epicentro", '<span><i class="gbn"></i>Bandas de 25, 50 y 100 km<br><small>más intensa = más cerca; no es intensidad del sismo. Pase el cursor para ver la población.</small></span>');
    if (st.pob) h += MAPAZ.leyendaPob();
    if (st.sal || st.eme) h += MAPAZ.legInfra(st.sal, st.eme);
    if (st.pr) h += g("Derrumbes sobre la vía (prensa)", '<span class="gic">' + MAPAZ.ico("der", 22) + 'Derrumbe, deslizamiento o mazamorra · con la vía: sólido; sin vía identificada: tenue</span>' + '<span class="glin"><i style="--c:#ff6b5e"></i>Troncal (red fundamental)</span><span class="glin"><i style="--c:#ffa43a"></i>Primaria</span><span class="glin"><i style="--c:#ffd36b"></i>Secundaria</span><span class="glin"><i style="--c:#d9d3a0"></i>Terciaria</span>' + '<small>Reporte de prensa, no confirmado. El símbolo se ajusta a la vía solo si la nota habla de una carretera (por su número o nombre, o la vía importante más cercana); el kilómetro exacto casi nunca se conoce. Tipo de camino según OpenStreetMap, no la clasificación oficial de la ABC.' + (VIA && VIA.actualizado ? '' : ' <b>El ajuste a la vía aún no se ha calculado:</b> los derrumbes se ven en el centro del lugar nombrado.') + '</small>' + (selD && DX && DX.rad > 0 ? '<br><span><i style="background:rgba(245,166,35,.35);border:1px dashed #f5a623;border-radius:50%;width:12px;height:12px;box-sizing:border-box"></i>Incertidumbre de ubicación (~' + fmt(DX.rad) + ' km)</span>' : ""));
    if (st.vias) h += g("Red vial por tipo de camino (OpenStreetMap)", '<span class="glin"><i style="--c:#ff6b5e"></i>Troncal / autopista</span><span class="glin"><i style="--c:#ffa43a"></i>Primaria</span><span class="glin"><i style="--c:#ffd36b"></i>Secundaria</span><span class="glin"><i style="--c:#d9d3a0"></i>Terciaria</span><small>Se ve al acercar el mapa (requiere el mapa base «Calles»).</small>');
    $("gL").innerHTML = h;
  }
  function iconos() { MAPAZ.iconos(map); }
  function crearMapa() {
    var osc = document.documentElement.getAttribute("data-theme") === "dark";
    map = new maplibregl.Map({container: "gMap", style: MAPAZ.estiloBase(osc), bounds: [[-70.2, -23.2], [-56.8, -8.8]], fitBoundsOptions: {padding: 10}, attributionControl: {compact: true}});
    map.addControl(new maplibregl.NavigationControl({showCompass: false}), "top-right"); map.addControl(new maplibregl.ScaleControl({unit: "metric"}), "bottom-right");
    var pop = new maplibregl.Popup({closeButton: false, closeOnClick: false, offset: 10, maxWidth: "300px"});
    MAPAZ.baseControl(map, {av: "gAv", tool: ".xtool", msg: "Los municipios, sismos e infraestructura se muestran igual."});
    map.on("load", function () {
      iconos();
      map.addSource("dep", {type: "geojson", data: fc(T.D.geoDep.features)}); map.addSource("mun", {type: "geojson", data: fc(((T.D.geoMun || {}).features) || [])});
      map.addSource("ex", {type: "geojson", data: geoExp()}); map.addSource("an", {type: "geojson", data: geoAn()}); map.addSource("sis", {type: "geojson", data: geoSism([])}); map.addSource("pr", {type: "geojson", data: geoPrensa()}); map.addSource("prv", {type: "geojson", data: geoVia()});
      map.addLayer({id: "d-f", type: "fill", source: "dep", paint: {"fill-color": "#ffffff", "fill-opacity": osc ? .05 : .03}});
      LUGAR.capa(map);
      map.addLayer({id: "ex-f", type: "fill", source: "ex", paint: {"fill-color": ["case", ["<", ["get", "pob"], 0], "#9aa3b2", ["step", ["get", "pob"], "#c9b8ff", 1000, "#a68cff", 5000, "#8461f0", 20000, "#6338d6", 100000, "#3f1fa3"]], "fill-opacity": .14}});
      MAPAZ.capaMalla(map, ["sis", "pr"]);
      map.addLayer({id: "ex-l", type: "line", source: "ex", paint: {"line-color": osc ? "#ffffff" : "#25165c", "line-width": 1.1, "line-opacity": .75}});
      MAPAZ.limites(map, osc); MAPAZ.leyendaLineas(map, osc);
      map.addLayer({id: "an-f", type: "fill", source: "an", paint: {"fill-color": ["case", ["==", ["get", "u"], 1], "#f5a623", sel ? "#f26a1b" : "#7b4a2b"], "fill-opacity": ["case", ["==", ["get", "u"], 1], .2, ["match", ["get", "r"], 25, .13, 50, .1, 100, .07, .05]]}});
      map.addLayer({id: "an-l", type: "line", source: "an", paint: {"line-color": ["case", ["==", ["get", "u"], 1], "#f5a623", "#f26a1b"], "line-width": 1.6, "line-dasharray": [3, 2]}});
      MAPAZ.capasInfra(map, {ref: function () { return sel ? "del epicentro" : "del punto"; }});
      /* red vial por tipo de camino (capa de la base vectorial; solo si esa base está activa) y tramo de la vía de cada derrumbe, coloreado por clase */
      var CLR = ["match", ["get", "class"], ["motorway", "trunk"], "#ff6b5e", "primary", "#ffa43a", "secondary", "#ffd36b", "#d9d3a0"], CLRV = ["match", ["get", "cl"], ["motorway", "trunk"], "#ff6b5e", "primary", "#ffa43a", "secondary", "#ffd36b", "#d9d3a0"];
      if (map.getSource("ofm")) {
        map.addLayer({id: "vc-c", type: "line", source: "ofm", "source-layer": "transportation", minzoom: 4, filter: ["all", ["match", ["geometry-type"], ["LineString", "MultiLineString"], true, false], ["match", ["get", "class"], ["motorway", "trunk", "primary", "secondary", "tertiary"], true, false]], layout: {"line-cap": "round", "line-join": "round", visibility: "none"}, paint: {"line-color": "rgba(5,10,20,.8)", "line-width": ["interpolate", ["exponential", 1.5], ["zoom"], 4, 1.6, 8, 3.2, 12, 6, 16, 12]}});
        map.addLayer({id: "vc-l", type: "line", source: "ofm", "source-layer": "transportation", minzoom: 4, filter: ["all", ["match", ["geometry-type"], ["LineString", "MultiLineString"], true, false], ["match", ["get", "class"], ["motorway", "trunk", "primary", "secondary", "tertiary"], true, false]], layout: {"line-cap": "round", "line-join": "round", visibility: "none"}, paint: {"line-color": CLR, "line-width": ["interpolate", ["exponential", 1.5], ["zoom"], 4, .8, 8, 1.8, 12, 3.6, 16, 8]}});
      }
      map.addLayer({id: "prv-c", type: "line", source: "prv", layout: {"line-cap": "round", "line-join": "round"}, paint: {"line-color": "rgba(5,10,20,.85)", "line-width": ["interpolate", ["linear"], ["zoom"], 5, 3.4, 10, 6.4, 14, 11]}});
      map.addLayer({id: "prv-l", type: "line", source: "prv", layout: {"line-cap": "round", "line-join": "round"}, paint: {"line-color": CLRV, "line-width": ["interpolate", ["linear"], ["zoom"], 5, 1.8, 10, 3.8, 14, 7]}});
      map.addLayer({id: "pr-h", type: "circle", source: "pr", filter: ["==", ["get", "s"], 1], paint: {"circle-radius": 16, "circle-color": "#f5a623", "circle-opacity": .3, "circle-stroke-color": "#f5a623", "circle-stroke-width": 2}});
      map.addLayer({id: "pr", type: "symbol", source: "pr", layout: {"icon-image": "i-der", "icon-size": ["interpolate", ["linear"], ["zoom"], 5, .6, 10, .85, 14, 1.1], "icon-allow-overlap": false, "icon-ignore-placement": false, "icon-padding": 3, "symbol-sort-key": ["case", ["==", ["get", "v"], 1], 0, 1]}, paint: {"icon-opacity": ["case", ["==", ["get", "v"], 1], 1, .62]}});
      var MG = ["interpolate", ["linear"], ["get", "mag"], 2, 3.5, 3, 6, 4, 10, 5, 16, 6, 24], EDAD = ["interpolate", ["linear"], ["get", "ed"], 0, 1, 168, .85, 720, .5, 4000, .3], SELC = ["case", ["==", ["get", "s"], 1], osc ? "#ffffff" : "#000000", ["get", "c"]];
      map.addLayer({id: "sis-g", type: "circle", source: "sis", paint: {"circle-radius": ["*", MG, 2.1], "circle-color": ["get", "c"], "circle-opacity": ["*", .16, EDAD], "circle-blur": 1}});
      map.addLayer({id: "sis-p", type: "circle", source: "sis", filter: ["<=", ["get", "ed"], 24], paint: {"circle-radius": MG, "circle-color": "rgba(0,0,0,0)", "circle-stroke-color": ["get", "c"], "circle-stroke-width": 1.6, "circle-stroke-opacity": 0, "circle-opacity": 0}});
      map.addLayer({id: "sis", type: "circle", source: "sis", paint: {"circle-radius": MG, "circle-color": ["get", "c"], "circle-opacity": ["*", .22, EDAD], "circle-stroke-color": SELC, "circle-stroke-opacity": EDAD, "circle-stroke-width": ["case", ["==", ["get", "s"], 1], 3.2, ["interpolate", ["linear"], ["get", "mag"], 3, 1.6, 5, 2.4]]}});
      map.addLayer({id: "sis-c", type: "circle", source: "sis", paint: {"circle-radius": ["interpolate", ["linear"], ["get", "mag"], 2, 1.2, 5, 2.6], "circle-color": ["get", "c"], "circle-opacity": EDAD, "circle-stroke-width": 0}});
      latido(map);
      var arriba = function (e, ids) { var ls = ids.filter(function (l) { return map.getLayer(l) && map.getLayoutProperty(l, "visibility") !== "none"; }); return ls.length > 0 && map.queryRenderedFeatures(e.point, {layers: ls}).length > 0; };
      map.on("mousemove", "an-f", function (e) {
        if (arriba(e, ["sis", "pr"])) return; var f = e.features.map(function (z) { return z.properties; }).sort(function (a, b) { return (a.u - b.u) || (a.r - b.r); })[0], R = sel && EX ? EX.R : selD && DX ? DX.R : [], z = R.filter(function (x) { return x.km === f.r; })[0];
        map.getCanvas().style.cursor = "help";
        pop.setLngLat(e.lngLat).setHTML('<div class="pop">' + (+f.u ? '<b style="margin:0">Incertidumbre de la ubicación</b>El reporte de prensa solo nombra el lugar: el punto real puede estar en cualquier parte de este círculo (~' + fmt(selD && DX ? DX.rad : 0) + ' km).' : '<b style="margin:0">≤ ' + f.r + ' km ' + (sel ? 'del epicentro' : 'del punto') + '</b>' + (z ? (z.pob ? fmtP(z.pob) + ' hab. en la malla' : 'sin población en la malla') + ' · ' + (z.hosp + z.cli + z.cons) + ' establecimiento(s) de salud' : 'sin dato') + '<br><i>distancia, no intensidad del sismo</i>') + '</div>').addTo(map);
      });
      map.on("mouseleave", "an-f", function () { pop.remove(); map.getCanvas().style.cursor = ""; });
      map.on("mousemove", "ex-f", function (e) {
        if (arriba(e, ["sis", "pr"])) return; var p = e.features[0].properties; map.getCanvas().style.cursor = "help";
        pop.setLngLat(e.lngLat).setHTML('<div class="pop"><b style="margin:0">' + esc(p.n) + '</b>' + (p.pob >= 0 ? fmtP(p.pob) + ' hab. (INE)' : 'población sin dato') + '</div>').addTo(map);
      });
      map.on("mouseleave", "ex-f", function () { pop.remove(); map.getCanvas().style.cursor = ""; });
      map.on("mousemove", "d-f", function (e) {
        if (!PN || !PN.get("dep") || arriba(e, ["sis", "pr", "an-f", "ex-f", "inf-s", "inf-s2", "inf-s1", "inf-e", "inf-p"])) return; var d = e.features[0].properties.n, n = filtrado().filter(function (q) { return q.dep === d; }).length;
        pop.setLngLat(e.lngLat).setHTML('<div class="pop"><b style="margin:0">' + esc(d) + '</b>' + n + ' sismo' + (n === 1 ? "" : "s") + ' en el filtro actual</div>').addTo(map);
      });
      map.on("mouseleave", "d-f", function () { pop.remove(); });
      map.on("mousemove", "sis", function (e) { var q = Q.filter(function (z) { return z.id === e.features[0].properties.id; })[0]; if (!q) return; map.getCanvas().style.cursor = "pointer"; pop.setLngLat(e.lngLat).setHTML('<div class="pop"><b style="margin:0">M ' + fmt(q.mag, 1) + ' · ' + esc(q.lugar) + '</b>' + hora(q.ts) + ' · ' + hace(q.ts) + (q.prof != null ? ' · prof. ' + fmt(q.prof) + ' km (' + PROF[pc(q.prof)][1].split(" (")[0].toLowerCase() + ')' : ' · profundidad sin dato') + '<br>clic para ver población e infraestructura cercanas</div>').addTo(map); });
      map.on("mouseleave", "sis", function () { pop.remove(); map.getCanvas().style.cursor = ""; });
      map.on("click", "sis", function (e) { sel = Q.filter(function (z) { return z.id === e.features[0].properties.id; })[0] || null; selD = null; selecciona(); });
      map.on("mousemove", "pr", function (e) {
        var p = e.features[0].properties; map.getCanvas().style.cursor = "pointer";
        var v = +p.v ? '<br><b style="margin:0;display:inline">Vía:</b> ' + esc(p.vn) + ' · ' + esc(p.vt) + '<br><span class="nota">símbolo ajustado a la vía (' + (p.pc === "texto" ? "coincide con el texto de la nota" : "vía importante más cercana") + '), a ' + fmt(+p.dm / 1000, 1) + ' km del punto de la nota</span>' : '<br><span class="nota">sin vía identificada' + (p.sv ? ' (' + esc(p.sv) + ')' : '') + ': se muestra en el centro del lugar nombrado</span>';
        pop.setLngLat(e.lngLat).setHTML('<div class="pop"><b style="margin:0">' + esc(p.t) + '</b>' + esc(p.f) + ' · ' + esc(p.u) + v + '<br>clic para ver la ficha</div>').addTo(map);
      });
      map.on("mouseleave", "pr", function () { pop.remove(); map.getCanvas().style.cursor = ""; });
      map.on("click", "pr", function (e) { var id = e.features[0].properties.id; selD = P.mm.filter(function (z) { return z.id === id; })[0] || null; if (selD) { sel = null; seleccionaD(); } });
      map.on("zoom", function () { $("gMap").classList.toggle("gz-lo", map.getZoom() < 6.3); }); map.on("zoomend", etiquetas);
      map._ok = 1; LUGAR.ajusta(map, T, LG, false); capas(); dibuja();
    });
  }
  function latido(m) {
    var red = false; try { red = matchMedia("(prefers-reduced-motion: reduce)").matches || document.documentElement.getAttribute("data-mov") === "off"; } catch (e) {}
    if (red || LAT) return; var ph = 0, ult = 0, MG = ["interpolate", ["linear"], ["get", "mag"], 2, 3.5, 3, 6, 4, 10, 5, 16, 6, 24];
    function tic(ts) {
      LAT = requestAnimationFrame(tic); if (document.hidden || ts - ult < 60 || !m.getLayer("sis-p") || m.getLayoutProperty("sis-p", "visibility") === "none") return; ult = ts; ph = (ph + .03) % 1;
      m.setPaintProperty("sis-p", "circle-radius", ["+", MG, 4 + 18 * ph]); m.setPaintProperty("sis-p", "circle-stroke-opacity", .85 * (1 - ph)); m.setPaintProperty("sis-p", "circle-stroke-width", 2.4 - 1.4 * ph);
    }
    LAT = requestAnimationFrame(tic);
  }
  function vis(id, on) { MAPAZ.vis(map, id, on); }
  function capas() {
    if (!map || !map._ok) return; var on = function (i) { return !PN || PN.get(i); };
    vis("d-l", on("dep")); vis("m-l", on("mun")); ["sis-g", "sis", "sis-c", "sis-p"].forEach(function (l) { vis(l, on("sis")); }); vis("pr", st.pr); vis("pr-h", st.pr); vis("prv-c", st.pr); vis("prv-l", st.pr); vis("vc-c", st.vias); vis("vc-l", st.vias);
    vis("an-f", on("ban")); vis("an-l", on("ban")); vis("ex-f", st.pob); vis("ex-l", st.pob); vis("inf-s", st.sal); vis("inf-e", st.eme);
  }
  var GRUPOS = [
    {t: "Base", items: [{id: "dep", t: "Departamentos", on: true, sw: "#cfe0f7", h: "El nombre aparece al pasar el cursor"}, {id: "mun", t: "Límites municipales", on: true, sw: "#9db4d4", h: "Se ven al acercar el mapa"}]},
    {t: "Sismos y derrumbes", items: [{id: "sis", t: "Epicentros (anillos)", on: true, sw: "#d7263d", h: "Observatorio San Calixto y USGS"}, {id: "ban", t: "Bandas de distancia", on: true, sw: "#f26a1b", h: "25, 50 y 100 km alrededor del sismo elegido"}, {id: "pr", t: "Derrumbes sobre la vía (prensa)", on: false, sw: "#f5a623", h: "Se ubican sobre la carretera cuando la nota habla de una vía; ubicación aproximada"}, {id: "vias", t: "Red vial por tipo de camino", on: false, sw: "#ff9f1c", h: "Troncal, primaria, secundaria y terciaria (OpenStreetMap)"}]},
    {t: "Contexto (a pedido)", items: [{id: "pob", t: "Población", on: false, sw: "#8461f0"}, {id: "sal", t: "Hospitales y centros de salud", on: false, sw: "#34d17a"}, {id: "eme", t: "Bomberos y policía", on: false, sw: "#ff6b5e"}]}
  ];
  function alPanel() {
    if (!PN) return; var pr = PN.get("pr"), cambio = pr !== st.pr; st.pr = pr; st.vias = PN.get("vias"); st.pob = PN.get("pob"); st.sal = PN.get("sal"); st.eme = PN.get("eme");
    if (cambio) { dibuja(); return; } capas(); if (map && map._ok) { MAPAZ.infData(map, geoInf()); leyenda(); }
  }
  function fuente() { return sel ? "q" : selD ? "d" : ""; }
  function refrescaMapa() {
    if (!map || !map._ok) return;
    map.getSource("ex").setData(geoExp()); map.getSource("an").setData(geoAn()); MAPAZ.infData(map, geoInf()); map.getSource("sis").setData(geoSism(filtrado())); map.getSource("pr").setData(geoPrensa()); map.getSource("prv").setData(geoVia());
    MAPAZ.pintaMalla(map, sel ? EX : selD ? DX : null);
    map.setPaintProperty("an-f", "fill-color", ["case", ["==", ["get", "u"], 1], "#f5a623", sel ? "#f26a1b" : "#7b4a2b"]);
    capas(); leyenda();
  }
  function recalcula() {
    if (sel) { EX = expo(sel.lat, sel.lon, [25, 50, 100], 100); EX._id = sel.id; }
    else if (selD && selD.lat != null && DX) DX = Object.assign({m: DX.m, rad: DX.rad}, expo(selD.lat, selD.lon, [10, 25], 25));
    if (map && map._ok) refrescaMapa();
    detalle();
  }
  function selecciona() {
    EX = sel ? expo(sel.lat, sel.lon, [25, 50, 100], 100) : null; if (EX) EX._id = sel.id; DX = null;
    if (map && map._ok) { refrescaMapa(); if (sel) { var dl = 1.0, dn = 1.0 / Math.cos(sel.lat * Math.PI / 180); map.fitBounds([[sel.lon - dn, sel.lat - dl], [sel.lon + dn, sel.lat + dl]], {duration: 600, padding: 24, maxZoom: 9.5}); } }
    detalle();
  }
  function radioInc(e, m) {
    if (/municipio/i.test(e.metodo || "") && m && m.km2) return Math.min(60, Math.sqrt(m.km2 / Math.PI));
    if (/departamento/i.test(e.metodo || "")) { var ms = (e.departamentos && T.DEP[e.departamentos[0]]) || []; var ar = ms.reduce(function (a, z) { return a + (z.km2 || 0); }, 0); return ar ? Math.min(150, Math.sqrt(ar / Math.PI)) : 0; }
    return 0;
  }
  function seleccionaD() {
    var e = selD, m = e && e.lat != null ? T.donde(e.lat, e.lon) : null; if (!e || e.lat == null) return;
    EX = null; DX = Object.assign({m: m, rad: radioInc(e, m)}, expo(e.lat, e.lon, [10, 25], 25));
    if (map && map._ok) { refrescaMapa(); var r = Math.max(25, DX.rad) * 1.15, dl = r / 111.32, dn = dl / Math.cos(e.lat * Math.PI / 180); map.fitBounds([[e.lon - dn, e.lat - dl], [e.lon + dn, e.lat + dl]], {duration: 600, padding: 24, maxZoom: 11}); }
    detalle();
  }
  function dato(k, v) { return '<div class="gpar"><span>' + k + '</span><b>' + v + '</b></div>'; }
  function detalle() {
    var el = $("gDet");
    if (selD) { el.innerHTML = fichaDerr(selD); return; }
    if (!sel) { el.innerHTML = '<div class="xc xhint"><h3>Sin sismo para mostrar</h3>No hay sismos con este filtro. Cambie el período o la magnitud, o toque un derrumbe en el mapa.</div>'; return; }
    if (!EX) EX = expo(sel.lat, sel.lon, [25, 50, 100], 100);
    var q = sel, cl = q.prof == null ? 1 : pc(q.prof), kc = claseM(q.mag), R = EX.R, h = q.prof, ficha = T.D.ev.some(function (e) { return e.id === q.id; }),
      nP = P.sis.filter(function (e) { return Math.abs(e.ts - q.ts) < 432e5 && (e.departamentos || []).indexOf(q.dep) >= 0; }).length,
      act = Q.filter(function (z) { return z.id !== q.id && Math.abs(z.ts - q.ts) <= 7 * 864e5 && hav(q.lat, q.lon, z.lat, z.lon) <= 50; }).length,
      sent = (q.mag >= 4 && q.prof != null && q.prof <= 100) || q.mag >= 6, hc = primero(EX.C, ["hosp"]), bc = primero(EX.C, ["bom", "res"]),
      pr = MAPAZ.principales(EX, 4);
    el.innerHTML = '<div class="xc gfi"><div class="gfi-h"><div class="gfi-m" style="--c:' + PROF[cl][2] + '">M ' + fmt(q.mag, 1) + '</div><div><h3>' + esc(q.lugar) + '</h3><div class="nota">' + hora(q.ts) + ' · ' + hace(q.ts) + '</div></div></div>' +
      '<div class="gsec">Parámetros del sismo</div><div class="gpars">' +
      dato("Magnitud", "M " + fmt(q.mag, 1) + ' <small>(' + kc[0] + ')</small>') + dato("Profundidad", h != null ? fmt(h) + ' km <small>(' + PROF[cl][1].split(" (")[0].toLowerCase() + ')</small>' : "sin dato") +
      dato("Energía liberada", "≈ " + eTNT(q.mag)) + (h != null ? dato("Ondas S a la superficie", "≈ " + fmt(h / 4.6) + "–" + fmt(h / 3.5) + " s") : "") +
      dato("Actividad cercana", act + ' sismo(s) a ≤ 50 km en ± 7 días') + dato("¿Sentido?", sent ? "Probablemente sí" : "Poco probable") + '</div>' +
      '<p class="nota" style="margin:6px 0 0">' + (h != null && h > 70 ? '<b>El foco está ' + fmt(h) + ' km bajo el epicentro:</b> ningún punto de la superficie queda a menos de esa distancia del foco, por eso la energía llega muy atenuada. ' : h != null ? 'Foco superficial: el movimiento llega con poca atenuación a las zonas cercanas. ' : "") + 'Efecto típico de un sismo «' + kc[0] + '» (USGS, foco superficial): ' + kc[1] + '</p>' +
      '<div class="gsec">Qué hay cerca del epicentro</div>' + MAPAZ.tablaAn(R) +
      '<p class="nota" style="margin:6px 0">' + MAPAZ.notaPob(EX) + '</p>' +
      (hc ? '<div class="gpar"><span>Hospital más cercano</span><b>' + esc(hc.p.n) + ' · ' + fmt(hc.d, 1) + ' km</b></div>' : '<div class="gpar"><span>Hospital más cercano</span><b>ninguno a ≤ 100 km en el mapa</b></div>') + (bc ? '<div class="gpar"><span>Bomberos / rescate</span><b>' + esc(bc.p.n) + ' · ' + fmt(bc.d, 1) + ' km</b></div>' : '<div class="gpar"><span>Bomberos / rescate</span><b>ninguno a ≤ 100 km en el mapa</b></div>') +
      (pr.length ? '<div class="gsec">Poblaciones principales (≤ 100 km)</div><table class="xt2 gfi-t"><tr><td></td><td style="text-align:right"><b>' + MAPAZ.cabHab(EX) + '</b></td><td style="text-align:right"><b>Al epicentro</b></td><td style="text-align:right"><b>Al foco</b></td></tr>' + pr.map(function (x) { return '<tr><td><a href="municipio.html?d=' + encodeURIComponent(x.m.d) + '&m=' + encodeURIComponent(x.m.n) + '">' + esc(x.m.n) + '</a></td><td style="text-align:right">' + MAPAZ.habX(x, EX) + '</td><td style="text-align:right">' + (x.en ? "aquí" : fmt(x.d) + ' km') + '</td><td style="text-align:right">' + (h != null ? fmt(Math.sqrt(x.d * x.d + h * h)) + ' km' : "—") + '</td></tr>'; }).join("") + '</table>' : '<p class="nota">Ningún municipio a menos de 100 km del epicentro.</p>') +
      '<p class="nota" style="margin:8px 0 0">No hay intensidad medida (Mercalli) ni datos de viviendas, suelos o carreteras: <b>no se estima daño</b>. ' + (nP ? nP + ' nota(s) de prensa del mismo día en ' + esc(q.dep) + '. ' : 'Sin notas de prensa del mismo día en ' + esc(q.dep) + '. ') + 'Fuente: ' + esc(q.fuente) + '.</p>' +
      (ficha ? '<a class="btn" href="evento.html?id=' + encodeURIComponent(q.id) + '">Abrir ficha del hecho →</a>' : "") + '</div>';
  }
  function viaTxt(e) {
    var v = viaDe(e), it = VIA && VIA.items && VIA.items[e.id];
    if (v) return esc((v.via.nombre || "vía sin nombre") + (v.via.ref ? " · ruta " + v.via.ref : "")) + ' · ' + esc(v.via.tipo_es) + ' <small>(' + (v.precision === "texto" ? "coincide con el texto" : "vía importante más cercana") + '; el símbolo está a ' + fmt(v.dist_ajuste_m / 1000, 1) + ' km del punto de la nota)</small>';
    return it ? 'no identificada <small>(' + esc(it.motivo || "") + ')</small>' : 'aún no calculada';
  }
  function tipoD(t) { return /mazamorra/i.test(t) ? "Mazamorra (flujo de lodo)" : /deslizamiento|deslizan|desliz/i.test(t) ? "Deslizamiento" : /derrumbe|derrumb/i.test(t) ? "Derrumbe" : "Movimiento de masa"; }
  function fichaDerr(e) {
    var m = DX && DX.m, R = DX ? DX.R : [], dh = (T.dh && T.dh.municipios && m && T.dh.municipios[m.k]) || [], desl = dh.filter(function (r) { return r[2] === "Deslizamiento"; }), fall = desl.reduce(function (a, r) { return a + (r[3] || 0); }, 0),
      av = (e.departamentos || []).length ? avisoLluvia(e) : null, vig = T.avisos.filter(function (a) { return (a.departamentos || []).some(function (x) { return (e.departamentos || []).indexOf(x) >= 0; }); }),
      npm = m ? P.mm.filter(function (z) { if (z.lat == null) return false; var mm = T.donde(z.lat, z.lon); return mm && mm.k === m.k; }).length : 0, hc = DX ? primero(DX.C, ["hosp"]) : null, bc = DX ? primero(DX.C, ["bom", "res"]) : null;
    return '<div class="xc gfi"><div class="gfi-h"><div class="gfi-m" style="--c:#7b4a2b;font-size:11px">' + ({"Derrumbe": "Derrumbe", "Deslizamiento": "Desliz.", "Mazamorra (flujo de lodo)": "Mazamorra"}[tipoD(e.titulo)] || "Mov. masa") + '</div><div><h3>' + esc(e.lugar || (e.departamentos || []).join(", ")) + '</h3><div class="nota">' + hora(e.ts) + ' · ' + hace(e.ts) + ' · ' + esc(e.fuente || "prensa") + '</div></div></div>' +
      '<p style="margin:4px 0 8px;font-size:13.5px">' + (e.url ? '<a href="' + esc(e.url) + '" target="_blank" rel="noopener">' + esc(e.titulo) + '</a>' : esc(e.titulo)) + '</p>' +
      '<div class="gsec">Parámetros del reporte</div><div class="gpars">' + dato("Tipo", tipoD(e.titulo)) + dato("Fuente", "Prensa (no confirmado)") +
      dato("Ubicación", esc(e.metodo || "aproximada")) + dato("Vía (OpenStreetMap)", viaTxt(e)) + dato("Incertidumbre", DX && DX.rad > 0 ? "≈ " + fmt(DX.rad) + " km de radio" : "no estimada") +
      dato("Aviso SENAMHI de lluvia ese día", av ? '<a href="' + esc(av.url) + '" target="_blank" rel="noopener">' + esc(av.nivel) + '</a> (' + esc(av.inicio === av.fin ? av.inicio : av.inicio + " a " + av.fin) + ')' : "sin aviso registrado") +
      dato("Avisos SENAMHI vigentes hoy en el departamento", vig.length ? vig.length + " (" + esc(vig.slice(0, 2).map(function (a) { return a.fenomeno || "aviso"; }).join(", ")) + ")" : "ninguno") + '</div>' +
      '<p class="nota" style="margin:6px 0 0">' + (viaDe(e) ? 'El símbolo se ajustó a la vía; el kilómetro exacto casi nunca se conoce' : 'La ubicación es el centro del lugar nombrado en la nota, no el punto exacto del evento') + '' + (DX && DX.rad > 0 ? ': el círculo ámbar muestra hasta dónde podría estar realmente.' : '.') + '</p>' +
      (m ? '<div class="gsec">Municipio: ' + esc(m.n) + '</div><div class="gpars">' + dato("Población (est.)", m.pob != null ? fmtP(m.pob) : "sin dato") + dato("Superficie", fmt(m.km2) + " km²") + dato("Antecedentes 1970–2015 (DesInventar)", desl.length ? desl.length + " deslizamiento(s), " + fall + " fallecido(s)" : "sin registros") + dato("Reportes de prensa en el municipio", npm + " en el período") + '</div>' : "") +
      (R.length ? '<div class="gsec">Qué hay cerca</div>' + MAPAZ.tablaAn(R).replace(/<tr>[^]*?<\/tr>/, function (x) { return x; }) + '<p class="nota" style="margin:6px 0">' + (hc ? 'Hospital más cercano: <b>' + esc(hc.p.n) + '</b> (' + fmt(hc.d, 1) + ' km). ' : 'Sin hospital a ≤ 25 km en el mapa. ') + (bc ? 'Bomberos/rescate: <b>' + esc(bc.p.n) + '</b> (' + fmt(bc.d, 1) + ' km). ' : 'Sin bomberos ni rescate a ≤ 25 km en el mapa. ') + MAPAZ.notaPob(DX) + '</p>' : "") +
      '<p class="nota" style="margin:8px 0 0">No hay datos de pendiente, geología, lluvia acumulada ni red vial: <b>no se estima susceptibilidad ni se confirma el hecho</b>. Sirve para ubicar el reporte y ver qué hay alrededor.</p></div>';
  }
  function dibuja() {
    var L = filtrado();
    if (selD && (!st.pr || selD.lat == null || !LUGAR.ev(T, LG, selD))) { selD = null; DX = null; }
    if (!selD) { if (sel && !L.some(function (q) { return q.id === sel.id; })) sel = null; if (!sel && L.length) sel = L[0]; }
    if (sel && (!EX || EX._id !== sel.id)) { EX = expo(sel.lat, sel.lon, [25, 50, 100], 100); EX._id = sel.id; } if (!sel && !selD) EX = null;
    $("gH").innerHTML = '<b>' + L.length + ' sismos</b> en ' + esc(LUGAR.etiqueta(LG)) + (LG.m ? ' (≤ 50 km del centro del municipio)' : "") + ' · ' + (st.p ? 'últimos ' + st.p + ' días' : 'todo el período disponible') + (st.m ? ' · M ≥ ' + st.m : '') + ' <span class="nota">— Toque un sismo o un derrumbe del mapa para ver población e infraestructura cercanas. Magnitudes y profundidades preliminares.</span>';
    refrescaMapa();
    pulso(); detalle(); serie(L); corte(L); munMapa(L); lista(L); tabsPrensa(); antecedentes();
  }
  function base() { return Q.filter(enLugar); }
  function mayor(L) { return L.reduce(function (a, q) { return !a || q.mag > a.mag ? q : a; }, null); }
  function pulso() {
    var B = base(), now = Date.now(), q = B[0], n24 = B.filter(function (z) { return z.ts > now - 864e5; }), n7 = B.filter(function (z) { return z.ts > now - 7 * 864e5; }), c4 = B.filter(function (z) { return z.mag >= 4; }), mx = mayor(B), mx24 = mayor(n24), mx7 = mayor(n7);
    if (!q) {
      var c = LG.m ? (T.M[LG.d + "|" + LG.m]._c || A.cenPoly(T.M[LG.d + "|" + LG.m].f.geometry)) : LG.d ? DEPC[LG.d] : null, best = null;
      if (c) Q.forEach(function (z) { var d = hav(c[1], c[0], z.lat, z.lon); if (!best || d < best.d) best = {d: d, q: z}; });
      $("gUlt").innerHTML = '<span class="eye">Último sismo registrado</span><h3 style="margin:4px 0">Sin sismos en ' + esc(LUGAR.etiqueta(LG)) + '</h3><p class="nota" style="margin:0 0 6px">La red no registró sismos aquí desde el ' + desde() + '. Eso no descarta sismos pequeños que no detecta la red.</p>' + (best ? '<p style="margin:0;font-size:13px"><b>Más cercano:</b> M ' + fmt(best.q.mag, 1) + ' a ' + fmt(best.d) + ' km, ' + esc(best.q.lugar) + ' · ' + hora(best.q.ts) + '.</p>' : "");
    } else {
      var cl = q.prof == null ? 1 : pc(q.prof);
      $("gUlt").innerHTML = '<span class="eye">Último sismo registrado · ' + hace(q.ts) + '</span><div class="gl-m"><div class="gl-n" style="--c:' + PROF[cl][2] + '"><u></u><u></u><u></u><i></i><b>M ' + fmt(q.mag, 1) + '</b></div><div><div class="gl-lug">' + esc(q.lugar) + '</div><div class="gl-sub">' + hora(q.ts) + '</div><div class="gl-sub">' + (q.prof != null ? 'prof. ' + fmt(q.prof) + ' km · ' + PROF[cl][1].split(" (")[0].toLowerCase() : 'profundidad sin dato') + '</div></div></div>' +
        '<div class="nota">' + esc(q.fuente) + (q.sentido ? ' · <b>probablemente sentido</b>' : "") + '</div><div><button class="btn p" id="gUv">Ver exposición de este sismo</button></div>';
      $("gUv").onclick = function () { sel = q; selD = null; selecciona(); window.scrollTo({top: $("gMap").getBoundingClientRect().top + scrollY - 140, behavior: "smooth"}); };
    }
    var kk = function (l, v, d, col) { return '<div class="card kpi" style="--k:' + col + '"><div class="l">' + l + '</div><div class="v">' + v + '</div><div class="d">' + d + '</div></div>'; };
    $("gK").innerHTML = kk("Últimas 24 horas", n24.length, mx24 ? "máxima M " + fmt(mx24.mag, 1) : "sin sismos", "#4f5bd5") + kk("Últimos 7 días", n7.length, mx7 ? "máxima M " + fmt(mx7.mag, 1) : "sin sismos", "#f2a41b") +
      kk("Todo el registro", B.length, c4.length + " de M ≥ 4 · desde el " + desde().replace(/ de? \d{4}$| \d{4}$/, ""), "#a1887f") + kk("Mayor magnitud", mx ? "M " + fmt(mx.mag, 1) : "—", mx ? esc(mx.lugar) + " · " + hora(mx.ts) : "sin sismos", "#d7263d");
    /* ritmo diario */
    var dk = [], i, hoy = Date.now(), cnt = {}; B.forEach(function (z) { var k = S.diaKey(z.ts); cnt[k] = (cnt[k] || 0) + 1; });
    for (i = 29; i >= 0; i--) dk.push(S.diaKey(hoy - i * 864e5));
    var el = $("gSp"), ch = echarts.getInstanceByDom(el) || echarts.init(el, null, {renderer: "svg"}), tx = X.css("--mut") || "#888", ln = X.css("--line") || "#ccc";
    ch.setOption({animation: true, grid: {left: 26, right: 8, top: 8, bottom: 20}, tooltip: {trigger: "axis", formatter: function (p) { return p[0].axisValue.slice(8) + "/" + p[0].axisValue.slice(5, 7) + ": <b>" + p[0].data + "</b> sismo(s)"; }}, xAxis: {type: "category", data: dk, boundaryGap: false, axisLabel: {color: tx, fontSize: 10, interval: 6, formatter: function (v) { return v.slice(8) + "/" + v.slice(5, 7); }}, axisLine: {lineStyle: {color: ln}}, axisTick: {show: false}}, yAxis: {type: "value", minInterval: 1, axisLabel: {color: tx, fontSize: 10}, splitLine: {lineStyle: {color: ln, opacity: .5}}},
      series: [{type: "line", smooth: .35, symbol: "none", lineStyle: {width: 2.4, color: "#5aa9f0"}, areaStyle: {color: {type: "linear", x: 0, y: 0, x2: 0, y2: 1, colorStops: [{offset: 0, color: "rgba(90,169,240,.5)"}, {offset: 1, color: "rgba(90,169,240,0)"}]}}, data: dk.map(function (k) { return cnt[k] || 0; })}]}, true);
    var pk = dk.reduce(function (a, k) { return (cnt[k] || 0) > (cnt[a] || 0) ? k : a; }, dk[0]);
    $("gSpN").textContent = B.length ? "Pico: " + (cnt[pk] || 0) + " sismo(s) el " + pk.slice(8) + "/" + pk.slice(5, 7) + ". Solo cuenta lo que detecta la red." : "Sin sismos en el período.";
  }
  function serie(L) {
    var el = $("gCh"), c0 = echarts.getInstanceByDom(el);
    if (!L.length) { if (c0) c0.dispose(); el.style.height = "90px"; el.innerHTML = '<p class="nota" style="padding:18px 4px">Sin sismos con este filtro. En zonas de baja sismicidad es lo esperable; pruebe «Todo lo disponible» (el registro empieza el ' + desde() + ').</p>'; $("gChN").textContent = ""; return; }
    if (!c0) el.innerHTML = ""; el.style.height = "250px";
    var ch = echarts.getInstanceByDom(el) || echarts.init(el, null, {renderer: "svg"}), tx = X.css("--mut") || "#888", ln = X.css("--line") || "#ccc";
    var asc = L.slice().sort(function (a, b) { return a.ts - b.ts; }), E = 0, cum = asc.map(function (q) { E += Math.pow(10, 1.5 * q.mag + 4.8); return [q.ts, +((Math.log(E) / Math.LN10 - 4.8) / 1.5).toFixed(2)]; });
    ch.setOption({animation: false, grid: {left: 38, right: 44, top: 44, bottom: 28}, legend: {top: 0, right: 0, textStyle: {color: tx, fontSize: 11}, itemWidth: 12, itemHeight: 8, data: ["Magnitud equivalente acumulada"]},
      tooltip: {formatter: function (p) { if (p.seriesType === "line") return "M equivalente acumulada: <b>" + fmt(p.data[1], 1) + "</b>"; var q = p.data[3]; return 'M ' + fmt(q.mag, 1) + ' · ' + esc(q.lugar) + '<br>' + hora(q.ts) + (q.prof != null ? ' · ' + fmt(q.prof) + ' km' : ''); }},
      xAxis: {type: "time", axisLabel: {color: tx, fontSize: 11}, axisLine: {lineStyle: {color: ln}}, splitLine: {show: false}},
      yAxis: [{type: "value", name: "M", nameTextStyle: {color: tx}, min: 2.5, axisLabel: {color: tx, fontSize: 11}, splitLine: {lineStyle: {color: ln, opacity: .6}}}, {type: "value", name: "M eq.", nameTextStyle: {color: "#19b8a6"}, scale: true, axisLabel: {color: "#19b8a6", fontSize: 11}, splitLine: {show: false}}],
      series: PROF.map(function (p, i) { return {type: "scatter", name: p[1], symbolSize: 9, itemStyle: {color: p[2], opacity: .85, borderColor: "#fff", borderWidth: .8}, data: L.filter(function (q) { return (q.prof == null ? 1 : pc(q.prof)) === i; }).map(function (q) { return [q.ts, q.mag, q.prof, q]; })}; }).concat([{type: "line", name: "Magnitud equivalente acumulada", yAxisIndex: 1, step: "end", symbol: "none", lineStyle: {width: 2.2, color: "#19b8a6"}, areaStyle: {color: "rgba(25,184,166,.12)"}, data: cum, z: 1}])}, true);
    ch.off("click"); ch.on("click", function (p) { if (p.data && p.data[3]) { sel = p.data[3]; selD = null; selecciona(); } });
    $("gChN").innerHTML = 'Puntos: sismos (color = profundidad). Línea verde: la energía liberada acumulada expresada como <b>un solo sismo equivalente</b> (log E = 1,5 M + 4,8); sube a saltos cuando ocurre uno grande.';
  }
  function corte(L) {
    var el = $("gCor"), c0 = echarts.getInstanceByDom(el), D = L.filter(function (q) { return q.prof != null; });
    if (!D.length) { if (c0) c0.dispose(); el.style.height = "90px"; el.innerHTML = '<p class="nota" style="padding:18px 4px">Sin sismos con profundidad en este filtro.</p>'; $("gCorN").textContent = ""; return; }
    if (!c0) el.innerHTML = ""; el.style.height = "250px";
    var ch = echarts.getInstanceByDom(el) || echarts.init(el, null, {renderer: "svg"}), tx = X.css("--mut") || "#888", ln = X.css("--line") || "#ccc", mp = Math.max(100, Math.ceil(D.reduce(function (a, q) { return Math.max(a, q.prof); }, 0) / 100) * 100);
    ch.setOption({animation: false, grid: {left: 54, right: 14, top: 14, bottom: 36}, tooltip: {formatter: function (p) { var q = p.data[3]; return 'M ' + fmt(q.mag, 1) + ' · ' + esc(q.lugar) + '<br>prof. ' + fmt(q.prof) + ' km · ' + hora(q.ts); }},
      xAxis: {type: "value", min: -70, max: -56, interval: 2, name: "Longitud (oeste → este)", nameLocation: "middle", nameGap: 22, nameTextStyle: {color: tx, fontSize: 11}, axisLabel: {color: tx, fontSize: 10, formatter: function (v) { return Math.abs(v) + "°O"; }}, axisLine: {lineStyle: {color: ln}}, splitLine: {lineStyle: {color: ln, opacity: .4}}},
      yAxis: {type: "value", inverse: true, min: 0, max: mp, name: "Profundidad (km)", nameLocation: "middle", nameGap: 38, nameTextStyle: {color: tx, fontSize: 11}, axisLabel: {color: tx, fontSize: 10}, splitLine: {lineStyle: {color: ln, opacity: .4}}},
      series: PROF.map(function (p, i) { return {type: "scatter", name: p[1], symbolSize: function (v) { return 5 + Math.max(0, v[2] - 2.5) * 4.5; }, itemStyle: {color: p[2], opacity: .85, borderColor: "#fff", borderWidth: .8}, data: D.filter(function (q) { return pc(q.prof) === i; }).map(function (q) { return [q.lon, q.prof, q.mag, q]; }),
        markLine: i === 0 ? {silent: true, symbol: "none", label: {color: tx, fontSize: 10, position: "insideEndTop"}, lineStyle: {color: tx, type: "dashed", opacity: .55}, data: [{yAxis: 70, label: {formatter: "70 km"}}, {yAxis: 300, label: {formatter: "300 km"}}]} : undefined}; })}, true);
    ch.off("click"); ch.on("click", function (p) { if (p.data && p.data[3]) { sel = p.data[3]; selD = null; selecciona(); } });
    $("gCorN").innerHTML = 'Cada punto es un hipocentro (tamaño = magnitud). En los Andes la profundidad suele aumentar hacia el este, donde la placa de Nazca se hunde bajo Sudamérica.' + (L.length > D.length ? ' ' + (L.length - D.length) + ' sismo(s) sin dato de profundidad no se muestran.' : "");
  }
  var MM = null;
  function munMapa(L) {
    var cnt = {}, mxk = null; L.forEach(function (q) { var m = T.donde(q.lat, q.lon); if (!m) return; var k = m.d + "|" + m.n; cnt[k] = (cnt[k] || 0) + 1; });
    var ks = Object.keys(cnt).sort(function (a, b) { return cnt[b] - cnt[a]; });
    $("gMmT").textContent = LG.d ? "Sismos por municipio · " + LG.d : "Sismos por municipio";
    $("gMmN").innerHTML = ks.length ? 'Más sismos: ' + ks.slice(0, 3).map(function (k) { var p = k.split("|"); return '<a href="municipio.html?d=' + encodeURIComponent(p[0]) + '&m=' + encodeURIComponent(p[1]) + '">' + esc(p[1]) + '</a> (' + cnt[k] + ')'; }).join(", ") + '. Según el epicentro; no mide efectos.' : 'Sin epicentros dentro de un municipio con este filtro.';
    $("gMmL").innerHTML = [["1", "#5b6fd5"], ["2–3", "#a67cff"], ["4–7", "#f2a41b"], ["8+", "#d7263d"]].map(function (x) { return '<span><i style="background:' + x[1] + '"></i>' + x[0] + '</span>'; }).join("") + '<span><i style="background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.3)"></i>0</span>';
    var fc = {type: "FeatureCollection", features: ((T.D.geoMun && T.D.geoMun.features) || []).map(function (f) { return {type: "Feature", geometry: f.geometry, properties: {n: f.properties.n, d: f.properties.d, c: cnt[f.properties.d + "|" + f.properties.n] || 0}}; })};
    if (!MM) {
      MM = new maplibregl.Map({container: "gMm", style: {version: 8, sources: {}, layers: [{id: "bg", type: "background", paint: {"background-color": "rgba(0,0,0,0)"}}]}, bounds: [[-70.2, -23.2], [-56.8, -8.8]], fitBoundsOptions: {padding: 6}, attributionControl: false, scrollZoom: false});
      MM.addControl(new maplibregl.NavigationControl({showCompass: false}), "top-right");
      MM.on("load", function () {
        MM.addSource("m", {type: "geojson", data: fc}); MM.addSource("dp", {type: "geojson", data: {type: "FeatureCollection", features: T.D.geoDep.features}});
        MM.addLayer({id: "m-f", type: "fill", source: "m", paint: {"fill-color": ["step", ["get", "c"], "rgba(255,255,255,.07)", 1, "#5b6fd5", 2, "#a67cff", 4, "#f2a41b", 8, "#d7263d"], "fill-opacity": ["case", [">", ["get", "c"], 0], .92, 1]}});
        MM.addLayer({id: "m-l", type: "line", source: "m", paint: {"line-color": "rgba(255,255,255,.18)", "line-width": .4}});
        MM.addLayer({id: "dp-l", type: "line", source: "dp", paint: {"line-color": "rgba(255,255,255,.7)", "line-width": 1}});
        var pp = new maplibregl.Popup({closeButton: false, closeOnClick: false, offset: 6});
        MM.on("mousemove", "m-f", function (e) { var p = e.features[0].properties; MM.getCanvas().style.cursor = "pointer"; pp.setLngLat(e.lngLat).setHTML('<div class="pop"><b style="margin:0">' + esc(p.n) + ' (' + esc(p.d) + ')</b>' + (+p.c ? p.c + ' sismo(s) con epicentro aquí' : 'sin sismos') + '</div>').addTo(MM); });
        MM.on("mouseleave", "m-f", function () { pp.remove(); MM.getCanvas().style.cursor = ""; });
        MM.on("click", "m-f", function (e) { var p = e.features[0].properties; location.href = "municipio.html?d=" + encodeURIComponent(p.d) + "&m=" + encodeURIComponent(p.n); });
        MM._ok = 1; MM._fc = fc; ajustaMM();
      });
    } else if (MM._ok) { MM.getSource("m").setData(fc); ajustaMM(); }
  }
  function ajustaMM() { if (!MM || !MM._ok) return; var f = LUGAR.feat(T, LG), b = f ? bboxG(f.geometry) : [-70.2, -23.2, -56.8, -8.8]; MM.resize(); MM.fitBounds([[b[0], b[1]], [b[2], b[3]]], {padding: 8, duration: 0, maxZoom: 9}); }
  function bboxG(g) { var b = [180, 90, -180, -90]; (function rec(c) { if (typeof c[0] === "number") b = [Math.min(b[0], c[0]), Math.min(b[1], c[1]), Math.max(b[2], c[0]), Math.max(b[3], c[1])]; else c.forEach(rec); })(g.coordinates); return b; }
  var LISTA_TODOS = false;
  function lista(L) {
    if (!L.length) { $("gTs").innerHTML = '<p class="nota">Sin sismos con este filtro.</p>'; return; }
    var N = 40, INI = 12, vis = LISTA_TODOS ? L.slice(0, N) : L.slice(0, INI), fu = {};
    L.forEach(function (q) { fu[q.fuente] = 1; });
    var unica = Object.keys(fu).length === 1 ? Object.keys(fu)[0] : "";   /* una sola fuente: se dice una vez arriba, no en cada fila */
    $("gTs").innerHTML = '<p class="nota" style="margin:0 0 8px">' + (unica ? 'Fuente de todos los sismos: <b>' + esc(unica) + '</b>. ' : "") + 'Toque una fila para ubicarla en el mapa.</p>' +
      '<table class="xt2"><tr><th align="left">Fecha (hora de Bolivia)</th><th align="left">Lugar</th><th>M</th><th>Prof. km</th>' + (unica ? "" : '<th align="left">Fuente</th>') + '</tr>' +
      vis.map(function (q) { return '<tr data-id="' + esc(q.id) + '" tabindex="0" title="Ver este sismo en el mapa"><td>' + hora(q.ts) + '</td><td>' + esc(q.lugar) + '</td><td style="text-align:center"><i class="xdot" style="background:' + PROF[q.prof == null ? 1 : pc(q.prof)][2] + '"></i>' + fmt(q.mag, 1) + '</td><td style="text-align:center">' + (q.prof != null ? fmt(q.prof) : "sin dato") + '</td>' + (unica ? "" : '<td>' + esc(q.fuente) + '</td>') + '</tr>'; }).join("") + '</table>' +
      (L.length > vis.length ? '<p class="nota"><button type="button" class="btn s" id="gTsMas">Ver ' + (Math.min(N, L.length) - vis.length) + ' más</button>' + (L.length > N ? ' · se muestran como máximo los ' + N + ' más recientes de ' + L.length : "") + '</p>' : (L.length > N ? '<p class="nota">Se muestran los ' + N + ' más recientes de ' + L.length + '.</p>' : ""));
    function ver(r) { sel = L.filter(function (q) { return q.id === r.dataset.id; })[0]; selD = null; selecciona(); window.scrollTo({top: $("gMap").getBoundingClientRect().top + scrollY - 140, behavior: "smooth"}); }
    [].forEach.call(document.querySelectorAll("#gTs tr[data-id]"), function (r) {
      r.onclick = function () { ver(r); };
      r.onkeydown = function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); ver(r); } };
    });
    var mas = $("gTsMas"); if (mas) mas.onclick = function () { LISTA_TODOS = true; lista(L); };
  }
  function noticias(L, vacio) { return L.length ? '<table class="xt2">' + L.map(function (e) { return '<tr><td style="white-space:nowrap">' + hora(e.ts) + '</td><td>' + (e.url ? '<a href="' + esc(e.url) + '" target="_blank" rel="noopener">' + esc(e.titulo) + '</a>' : esc(e.titulo)) + '</td><td class="nota">' + esc(e.fuente || "") + '</td><td class="nota">' + esc((e.departamentos || []).join(", ") || (e.lat == null ? "sin coordenada" : "")) + '</td></tr>'; }).join("") + '</table>' : '<p class="nota">' + vacio + '</p>'; }
  function antecedentes() {
    var tipos = ["Deslizamiento", "Sismo"], h = (T.dh && T.dh.departamentos) || {}, el = $("gTa"), cab = '<p class="nota"><b>Limitación:</b> DesInventar (UNDRR) cubre 1970–2015, con subregistro, y no incluye eventos recientes. Solo sirve de contexto.</p>';
    if (LG.m) {
      var R = ((T.dh && T.dh.municipios) || {})[LG.d + "|" + LG.m] || [], o = {}; R.forEach(function (r) { if (tipos.indexOf(r[2]) >= 0) { var x = o[r[2]] || (o[r[2]] = {n: 0, m: 0}); x.n++; x.m += r[3]; } });
      el.innerHTML = cab + (Object.keys(o).length ? '<table class="xt2"><tr><th align="left">Evento</th><th>Registros</th><th>Fallecidos</th></tr>' + Object.keys(o).map(function (t) { return '<tr><td>' + t + '</td><td align="center">' + o[t].n + '</td><td align="center">' + o[t].m + '</td></tr>'; }).join("") + '</table><p class="nota">Registros de ' + esc(LUGAR.etiqueta(LG)) + '.</p>' : '<p class="nota">Sin registros de deslizamientos ni sismos para este municipio en DesInventar (puede ser subregistro).</p>'); return;
    }
    var k = Object.keys(h).sort().filter(function (d) { return !LG.d || d === LG.d; });
    var fil = k.map(function (d) { var f = tipos.map(function (t) { return h[d][t] || [0, 0, 0]; }); return {d: d, f: f, tot: f[0][0] + f[1][0]}; }).sort(function (a, b) { return b.tot - a.tot; });
    el.innerHTML = cab + '<table class="xt2"><tr><th align="left">Departamento</th><th>Deslizamientos</th><th>Fallecidos</th><th>Sismos</th><th>Fallecidos</th></tr>' + fil.map(function (r) { return '<tr><td>' + esc(r.d) + '</td><td align="center">' + r.f[0][0] + '</td><td align="center">' + r.f[0][1] + '</td><td align="center">' + r.f[1][0] + '</td><td align="center">' + r.f[1][1] + '</td></tr>'; }).join("") + '</table>';
  }
  function avisoLluvia(e) {
    var A = ((T.D.senamhi_alertas && T.D.senamhi_alertas.alertas) || []), d = S.diaKey(e.ts), rx = /lluvia|precipitaci|tormenta|granizo|desborde|crecida|riada|inundaci/i;
    return A.filter(function (a) { return rx.test((a.titulo || "") + " " + (a.fenomeno || "")) && a.inicio && a.fin && d >= a.inicio && d <= a.fin && (a.departamentos || []).some(function (x) { return (e.departamentos || []).indexOf(x) >= 0; }); })[0] || null;
  }
  function tabsPrensa() {
    var MM_ = P.mm.filter(function (e) { return LUGAR.ev(T, LG, e); }), nAv = MM_.filter(function (e) { return (e.departamentos || []).length && avisoLluvia(e); }).length, SS = P.sis.filter(function (e) { return LUGAR.ev(T, LG, e); });
    $("gTm").innerHTML = '<p class="nota">Reportes de prensa de derrumbes, deslizamientos y similares. La posición es aproximada (se deduce del lugar nombrado). Se cruzan con los <b>avisos de lluvia del SENAMHI</b> vigentes el día de la nota en el mismo departamento: es una coincidencia de fecha y lugar, <b>no prueba que la lluvia fuera la causa</b>. ' + P.sin.length + ' notas no tienen lugar identificable y no se grafican.</p>' + (MM_.length ? '<p style="margin:6px 0;font-size:13.5px"><b>' + nAv + ' de ' + MM_.length + '</b> reportes coinciden con un aviso de lluvia del SENAMHI (fecha y departamento).</p>' : "") +
      (MM_.length ? '<table class="xt2"><tr><th align="left">Fecha</th><th align="left">Nota</th><th align="left">Medio</th><th align="left">Departamento</th><th align="left">Aviso SENAMHI de lluvia ese día</th><th></th></tr>' + MM_.map(function (e) { var av = (e.departamentos || []).length ? avisoLluvia(e) : null; return '<tr><td style="white-space:nowrap">' + hora(e.ts) + '</td><td>' + (e.url ? '<a href="' + esc(e.url) + '" target="_blank" rel="noopener">' + esc(e.titulo) + '</a>' : esc(e.titulo)) + '</td><td class="nota">' + esc(e.fuente || "") + '</td><td class="nota">' + esc((e.departamentos || []).join(", ") || "sin lugar") + '</td><td>' + ((e.departamentos || []).length ? (av ? '<a href="' + esc(av.url) + '" target="_blank" rel="noopener"><b style="color:' + (av.nivel === "ROJO" ? "#d7263d" : av.nivel === "NARANJA" ? "#f2831b" : "#d9a400") + '">' + esc(av.nivel) + '</b></a> <span class="nota">' + esc((av.inicio === av.fin ? av.inicio : av.inicio + " a " + av.fin)) + '</span>' : '<span class="nota">sin aviso registrado</span>') : '<span class="nota">sin dato</span>') + '</td><td>' + (e.lat != null ? '<button class="xlink" data-d="' + esc(e.id) + '">Ver en el mapa</button>' : '') + '</td></tr>'; }).join("") + '</table>' : '<p class="nota">Sin reportes de derrumbes o deslizamientos en este lugar.</p>') +
      '<details class="gdet"><summary>Notas de prensa sobre sismos (' + SS.length + ') — sirven para corroborar, no se grafican</summary><p class="nota">El mapa usa solo fuentes instrumentales.' + (P.desc ? ' ' + P.desc + ' notas clasificadas como geológicas se descartaron por no referirse a Bolivia (terremotos en otros países, usos figurados).' : '') + '</p>' + noticias(SS, "Sin notas en este lugar.") + '</details>';
      [].forEach.call(document.querySelectorAll("#gTm button[data-d]"), function (b) { b.onclick = function () { selD = P.mm.filter(function (z) { return z.id === b.dataset.d; })[0] || null; if (selD) { if (!st.pr) { st.pr = true; if (PN) PN.set("pr", true); } sel = null; seleccionaD(); window.scrollTo({top: $("gMap").getBoundingClientRect().top + scrollY - 140, behavior: "smooth"}); } }; });
  }
  function iniciar() {
    TERR.cargar().then(function (t) {
      T = t; A = TERR.api; A.estilos(); X.header("modulo.html"); document.title = "Geológica — Sala de Situación Bolivia";
      return Promise.all([fetch("sismos_oficiales.json").then(function (r) { return r.json(); }).catch(function () { return {sismos: []}; }), fetch("derrumbes_via.json").then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; })]).then(function (r) { VIA = r[1]; return r[0]; });
    }).then(function (off) {
      Q = preparar(T.D, off); P = prensa(T.D); MAPAZ.iniciar(T); MAPAZ.malla(recalcula);
      $("app").innerHTML = html(); if (window.EVI) EVI.panel("eviP", "geológica", T.D);
      (T.D.geoDep.features || []).forEach(function (f) { DEPC[f.properties.n] = A.cenPoly(f.geometry); });
      LUGAR.init(T, $("lgBox"), LG, function () { sel = null; dibuja(); LUGAR.ajusta(map, T, LG); }); $("gP").onchange = function () { st.p = +this.value; dibuja(); }; $("gM").onchange = function () { st.m = +this.value; dibuja(); };
      [].forEach.call(document.querySelectorAll(".xtabs button"), function (b) { b.onclick = function () { [].forEach.call(document.querySelectorAll(".xtabs button"), function (z) { z.classList.toggle("on", z === b); $(z.dataset.s).style.display = z === b ? "" : "none"; }); }; });
      crearMapa(); PN = MAPAZ.panelCapas($("gCapas"), GRUPOS, alPanel, {mapa: function () { return map; }}); dibuja();
    }).catch(function (err) {
      var app = document.getElementById("app");
      if (window.S2 && S2.header) { try { S2.header("modulo.html"); } catch (e) {} }
      if (app) app.innerHTML = '<section class="card" role="alert" style="padding:22px;border-left:4px solid #d97706"><h2 style="margin:0 0 8px">No se pudo cargar el módulo Geológica</h2><p style="margin:0 0 8px">Falló la preparación de datos o de un servicio necesario. La página ya no quedará en blanco.</p><p class="nota" style="margin:0">Detalle técnico: ' + esc(err && err.message ? err.message : String(err)) + '</p><button class="btn p" style="margin-top:14px" onclick="location.reload()">Reintentar</button></section>';
      console.error("Geológica: error de inicialización", err);
    });
  }
  return {iniciar: iniciar};
})();
