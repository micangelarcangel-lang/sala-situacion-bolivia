/* Mapa base vectorial (nítido a cualquier acercamiento: ríos, caminos y nombres se redibujan en vez de agrandar una imagen).
   Datos: OpenFreeMap (https://openfreemap.org, sin clave) = teselas OpenMapTiles con datos de OpenStreetMap.
   Estilo propio en dos versiones (oscuro/claro) para que armonice con el sitio; usa el esquema OpenMapTiles (capas water, waterway, transportation, place…).
   Una familia de color por tipo de línea (agua celeste · caminos ámbar/arena · límites violeta sólidos · ferrocarril escalerilla), leyenda dentro del mapa y «¿qué es esta línea?» al pasar el cursor (queLinea / identificar).
   Sin íconos de sprite: solo líneas, rellenos y texto (tipografías Noto Sans del propio OpenFreeMap). */
var BASEVEC = (function () {
  var FUENTE = {type: "vector", url: "https://tiles.openfreemap.org/planet", attribution: '<a href="https://openfreemap.org" target="_blank" rel="noopener">OpenFreeMap</a> © <a href="https://www.openmaptiles.org/" target="_blank" rel="noopener">OpenMapTiles</a> · datos © <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">colaboradores de OpenStreetMap</a>', maxzoom: 14};
  var GLYPHS = "https://tiles.openfreemap.org/fonts/{fontstack}/{range}.pbf";
  var PRE = "v-";
  var NOM = ["coalesce", ["get", "name:es"], ["get", "name"]];
  var P = {
    /* UN COLOR POR NATURALEZA DE LA LÍNEA (para no confundirlas al acercar):
       agua = celeste · caminos = ámbar/arena con borde (más fuerte y ancho = más importante; de tierra, a trazos) · límites = violeta pálido, SIEMPRE sólidos · ferrocarril = escalerilla */
    osc: {bg: "#0b1524", bosque: "#0e2233", resid: "#112238", parque: "#10263a", agua: "#0f3a60", rio: "#38c8ff", rioFino: "#5cd0f7", cTrk: "#d0a869", cMin: "#a39580", cSec: "#e6bd72", cPri: "#ffad2a", cAut: "#ffd166", cas: "rgba(14,8,0,.8)", casMin: "rgba(14,8,0,.55)", riel: "#dbe1ec", rielBase: "#4d576a", fronte: "#f3efff", fronteHalo: "rgba(5,10,20,.7)", limDep: "#efeaff", limMun: "#c4b8f0", edif: "#13253d", edifL: "#1d3556",
      tCiu: "#eaf2fd", tPue: "#bfd2ec", tAld: "#93abcb", tOtr: "#6f88a8", tHalo: "#08111e", tAgua: "#6fcfff", tVia: "#e2c58c", tPais: "#a9bfdd"},
    cla: {bg: "#edf0f4", bosque: "#dbe8d6", resid: "#e4e7ec", parque: "#d3e5cf", agua: "#b4d3ee", rio: "#0f6fc0", rioFino: "#3d8fd0", cTrk: "#a87d3a", cMin: "#ffffff", cSec: "#ffe39a", cPri: "#f5a21d", cAut: "#ee8f12", cas: "#9b7a46", casMin: "#c8c0b0", riel: "#ffffff", rielBase: "#6b7686", fronte: "#241a47", fronteHalo: "rgba(255,255,255,.75)", limDep: "#1d1440", limMun: "#3b2d6b", edif: "#dde1e7", edifL: "#c8ced8",
      tCiu: "#1a2638", tPue: "#2f3e55", tAld: "#4b5b73", tOtr: "#6b7a90", tHalo: "#ffffff", tAgua: "#0f5fa3", tVia: "#7a5a24", tPais: "#44546d"}
  };
  var LIN = ["LineString", "MultiLineString"], POL = ["Polygon", "MultiPolygon"];
  function g(tipos) { return ["match", ["geometry-type"], tipos, true, false]; }
  function exp(b, st) { return ["interpolate", ["exponential", b], ["zoom"]].concat(st); }
  function lin(st) { return ["interpolate", ["linear"], ["zoom"]].concat(st); }
  function cls(l) { return ["match", ["get", "class"], l, true, false]; }
  /* opacidad de los ríos de la base; «tem» = el módulo dibuja su propia red hídrica (hidrología): la base queda casi invisible hasta el detalle fino para no duplicar trazos */
  function opRios(tem) {
    var i = ["==", ["get", "intermittent"], 1];
    return {rio: tem ? lin([10.5, 0, 12.5, ["case", i, .3, .6]]) : lin([7, ["case", i, .55, .85], 12, ["case", i, .75, 1]]),
      arroyo: tem ? lin([11.5, 0, 13.5, .5]) : lin([9.5, .6, 12, .95]), arroyoI: tem ? lin([11.5, 0, 13.5, .5]) : lin([9.5, .55, 12, .9])};
  }
  /* aplica la opacidad a las capas de agua de un mapa ya creado */
  function opRiosAplica(map, tem) {
    var o = opRios(!!tem); if (!map || !map.getLayer) return;
    [["rio", o.rio], ["arroyo", o.arroyo], ["arroyo-i", o.arroyoI]].forEach(function (x) { if (map.getLayer(PRE + x[0])) map.setPaintProperty(PRE + x[0], "line-opacity", x[1]); });
  }
  /* grupos de capas que el usuario activa o apaga (una sola definición para todos los mapas) */
  var GRUPOS = {rios: ["rio", "arroyo", "arroyo-i", "t-rio", "t-arroyo"], vias: ["via-trk", "via-min-c", "via-min", "via-sec-c", "via-sec", "via-pri-c", "via-pri", "via-aut-c", "via-aut", "riel-c", "riel", "sendero", "t-via", "t-via-menor"]};
  function sinTunel() { return ["!=", ["get", "brunnel"], "tunnel"]; }

  function capas(osc) {
    var c = osc ? P.osc : P.cla, L = [];
    function add(o) { o.id = PRE + o.id; o.source = "ofm"; L.push(o); }
    function carretera(id, clases, minz, b, st, color, cas, casC) {
      var f = ["all", g(LIN), sinTunel(), cls(clases)], st2 = st.map(function (v, i) { return i % 2 ? v * 1.7 + .7 : v; });
      if (cas) add({id: id + "-c", type: "line", "source-layer": "transportation", minzoom: minz, filter: f, layout: {"line-cap": "round", "line-join": "round"}, paint: {"line-color": casC || c.cas, "line-width": exp(b, st2)}});
      add({id: id, type: "line", "source-layer": "transportation", minzoom: minz, filter: f, layout: {"line-cap": "round", "line-join": "round"}, paint: {"line-color": color, "line-width": exp(b, st)}});
    }
    add({id: "fondo", type: "background", paint: {"background-color": c.bg}});
    delete L[0].source;
    /* sin relleno de bosque / uso de suelo / parques: eran manchas azules sin significado para la vigilancia; solo agua, vías, límites y nombres */
    add({id: "agua", type: "fill", "source-layer": "water", filter: ["all", g(POL), sinTunel()], paint: {"fill-color": c.agua, "fill-antialias": true}});
    /* agua: celeste saturado, sin borde, con ancho visible desde la vista departamental; el arroyo intermitente (frecuente en Bolivia) va a trazos, como en cartografía topográfica */
    var op = opRios(false), arr = ["all", g(LIN), cls(["stream", "drain", "ditch"])];
    add({id: "rio", type: "line", "source-layer": "waterway", minzoom: 7, filter: ["all", g(LIN), cls(["river", "canal"])], layout: {"line-cap": "round", "line-join": "round"}, paint: {"line-color": c.rio, "line-opacity": op.rio, "line-width": exp(1.5, [7, 1.1, 10, 1.9, 12, 2.9, 14, 4.4, 18, 12])}});
    add({id: "arroyo", type: "line", "source-layer": "waterway", minzoom: 9.5, filter: arr.concat([["!=", ["get", "intermittent"], 1]]), layout: {"line-cap": "round", "line-join": "round"}, paint: {"line-color": c.rioFino, "line-opacity": op.arroyo, "line-width": exp(1.5, [9.5, .8, 12, 1.4, 14, 2, 18, 5])}});
    add({id: "arroyo-i", type: "line", "source-layer": "waterway", minzoom: 9.5, filter: arr.concat([["==", ["get", "intermittent"], 1]]), layout: {"line-cap": "butt", "line-join": "round"}, paint: {"line-color": c.rioFino, "line-opacity": op.arroyoI, "line-width": exp(1.5, [9.5, .8, 12, 1.4, 14, 2, 18, 5]), "line-dasharray": [3, 2.2]}});
    add({id: "edif", type: "fill", "source-layer": "building", minzoom: 13, filter: g(POL), paint: {"fill-color": c.edif, "fill-outline-color": c.edifL, "fill-opacity": lin([13, 0, 15, 1])}});
    /* ferrocarril: «escalerilla» (base oscura + trazo claro discontinuo) para no confundirlo con un camino ni con un límite */
    add({id: "riel-c", type: "line", "source-layer": "transportation", minzoom: 9, filter: ["all", g(LIN), sinTunel(), cls(["rail", "transit"])], paint: {"line-color": c.rielBase, "line-width": lin([9, 1.6, 16, 3.6])}});
    add({id: "riel", type: "line", "source-layer": "transportation", minzoom: 9, filter: ["all", g(LIN), sinTunel(), cls(["rail", "transit"])], paint: {"line-color": c.riel, "line-width": lin([9, 1.2, 16, 2.4]), "line-dasharray": [3, 3]}});
    add({id: "sendero", type: "line", "source-layer": "transportation", minzoom: 14, filter: ["all", g(LIN), cls(["path", "pedestrian"])], layout: {"line-cap": "butt"}, paint: {"line-color": c.cTrk, "line-opacity": .75, "line-width": lin([14, .6, 19, 1.8]), "line-dasharray": [1, 2]}});
    /* caminos: familia ámbar/arena (nunca gris ni violeta, para que no se confundan con límites): principal = ámbar fuerte con borde · secundario = arena con borde · local = taupe · de tierra = a trazos */
    add({id: "via-trk", type: "line", "source-layer": "transportation", minzoom: 11, filter: ["all", g(LIN), cls(["track"])], layout: {"line-cap": "butt", "line-join": "round"}, paint: {"line-color": c.cTrk, "line-width": lin([11, .9, 14, 1.7, 18, 3.4]), "line-dasharray": [2.4, 1.6]}});
    carretera("via-min", ["minor", "service"], 11.5, 1.55, [11.5, .7, 14, 1.7, 20, 16], c.cMin, true, c.casMin);
    carretera("via-sec", ["secondary", "tertiary"], 8.5, 1.5, [8.5, .9, 11, 1.8, 14, 3.2, 20, 18], c.cSec, true);
    carretera("via-pri", ["primary", "trunk"], 5, 1.45, [5, .9, 8, 1.9, 11, 3, 14, 5, 20, 24], c.cPri, true);
    carretera("via-aut", ["motorway"], 5, 1.45, [5, 1.1, 8, 2.1, 11, 3.3, 14, 5.6, 20, 28], c.cAut, true);
    /* la frontera internacional ya NO sale del mapa base: era otra generalización de la misma línea y, al acercar, se montaba sobre el contorno del país (doble línea con halo).
       Ahora el contorno sale de los mismos datos que departamentos y municipios (docs/geo_pais.geojson; ver limites()) y existe una sola vez. */
    /* rótulos */
    function txt(id, sl, minz, maxz, filtro, font, tam, color, extra, lay) {
      var o = {id: id, type: "symbol", "source-layer": sl, filter: filtro, layout: {"text-field": NOM, "text-font": [font], "text-size": tam, "text-max-width": 7, "text-padding": 3}, paint: {"text-color": color, "text-halo-color": c.tHalo, "text-halo-width": 1.4, "text-halo-blur": .4}};
      if (minz != null) o.minzoom = minz; if (maxz != null) o.maxzoom = maxz;
      Object.keys(lay || {}).forEach(function (k) { o.layout[k] = lay[k]; });
      add(o);
    }
    txt("t-agua", "water_name", 0, null, g(["Point", "MultiPoint"]), "Noto Sans Italic", lin([2, 10, 8, 13]), c.tAgua, null, {"text-letter-spacing": .15});
    txt("t-rio", "waterway", 9, null, ["all", g(LIN), cls(["river", "canal"])], "Noto Sans Italic", lin([9, 11, 14, 14]), c.tAgua, null, {"symbol-placement": "line", "symbol-spacing": 360, "text-letter-spacing": .12});
    txt("t-arroyo", "waterway", 13, null, ["all", g(LIN), cls(["stream"])], "Noto Sans Italic", 11, c.tAgua, null, {"symbol-placement": "line", "symbol-spacing": 300});
    txt("t-via", "transportation_name", 12, null, ["all", g(LIN), cls(["motorway", "trunk", "primary", "secondary", "tertiary"])], "Noto Sans Regular", lin([12, 10, 16, 13]), c.tVia, null, {"symbol-placement": "line", "text-rotation-alignment": "map"});
    txt("t-via-menor", "transportation_name", 15, null, ["all", g(LIN), cls(["minor", "service", "track"])], "Noto Sans Regular", 11, c.tVia, null, {"symbol-placement": "line", "text-rotation-alignment": "map"});
    txt("t-otro", "place", 12, null, cls(["hamlet", "suburb", "neighbourhood", "isolated_dwelling", "quarter"]), "Noto Sans Regular", lin([12, 10, 16, 12]), c.tOtr, null, {"text-transform": "uppercase", "text-letter-spacing": .06});
    txt("t-aldea", "place", 9, null, cls(["village"]), "Noto Sans Regular", lin([9, 10, 14, 13]), c.tAld);
    txt("t-pueblo", "place", 7, null, cls(["town"]), "Noto Sans Regular", lin([7, 11, 12, 14]), c.tPue);
    txt("t-ciudad", "place", 4, null, cls(["city"]), "Noto Sans Bold", lin([4, 11, 8, 14, 12, 17]), c.tCiu);
    txt("t-pais", "place", 2, 8, cls(["country"]), "Noto Sans Bold", lin([2, 10, 7, 16]), c.tPais, null, {"text-transform": "uppercase", "text-letter-spacing": .12});
    return L;
  }
  /* ---------- leyenda, identificación de líneas y estilos propios ---------- */
  function esc(t) { return String(t == null ? "" : t).replace(/[&<>"]/g, function (c) { return {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]; }); }
  function css() {
    if (typeof document === "undefined" || document.getElementById("bv-css")) return;
    var st = document.createElement("style"); st.id = "bv-css";
    st.textContent = ".bv-leg{list-style:none;margin:0;padding:0}.bv-leg li{display:flex;align-items:center;gap:8px;padding:2px 0}.bv-leg li.h{font-size:11px;letter-spacing:.06em;text-transform:uppercase;opacity:.65;padding:6px 0 1px}.bv-leg li.h:first-child{padding-top:0}.bv-nota{font-size:11px;line-height:1.3;opacity:.75;margin-top:5px;max-width:206px}" +
      ".bv-tip{position:absolute;z-index:6;pointer-events:none;max-width:270px;background:var(--card,#fff);color:var(--ink,#10233d);border:1px solid var(--line,rgba(120,130,150,.4));border-radius:8px;box-shadow:0 3px 12px rgba(0,0,0,.32);padding:6px 9px;font:12px/1.3 var(--font,system-ui,sans-serif)}" +
      ".bv-lins{margin-top:5px;padding-top:5px;border-top:1px solid var(--line,rgba(120,130,150,.35))}.bv-tip .bv-lins{margin:0;padding:0;border:0}.bv-lin{display:flex;gap:7px;align-items:flex-start;padding:1px 0}.bv-lin i{flex:none;width:18px;height:4px;border-radius:2px;margin-top:6px}.bv-lin small{font-size:11px;opacity:.8}.bv-h{display:block;font-size:11px;opacity:.7;margin-bottom:2px}" +
      ".mz-leg{font:11.5px/1.25 var(--font,system-ui,sans-serif);background:var(--card,#fff);color:var(--ink,#10233d);border:1px solid var(--line,rgba(120,130,150,.35));border-radius:8px;box-shadow:0 2px 8px rgba(0,0,0,.25);padding:0;margin:6px 10px 0 0!important;max-width:222px;float:right;clear:both}.mz-leg summary{cursor:pointer;padding:5px 9px;font-weight:600;list-style:none;display:flex;justify-content:space-between;gap:8px}.mz-leg summary::-webkit-details-marker{display:none}.mz-leg summary:after{content:'\\25BE';opacity:.6}.mz-leg[open] summary:after{content:'\\25B4'}.mz-leg .bv-in{padding:0 9px 7px}";
    document.head.appendChild(st);
  }
  /* leyenda de líneas: cada muestra repite el trazo real del mapa (color, ancho, borde y trazos). La usan el panel de territorio y el control plegable de los mapas. */
  function leyenda(osc) {
    css();
    var K = osc ? P.osc : P.cla;
    function sv(c) { return '<svg viewBox="0 0 36 10" aria-hidden="true" style="width:36px;height:10px;flex:none">' + c + '</svg>'; }
    function ln(col, w, da, cap) { return '<line x1="1" y1="5" x2="35" y2="5" stroke="' + col + '" stroke-width="' + w + '"' + (da ? ' stroke-dasharray="' + da + '"' : "") + (cap ? ' stroke-linecap="round"' : "") + '/>'; }
    var f = [
      ["Límites"],
      ["Frontera del país", ln(K.fronteHalo, 5) + ln(K.fronte, 2.4)],
      ["Límite departamental", ln(K.limDep, 2.2)],
      ["Límite municipal", ln(K.limMun, 1)],
      ["Agua"],
      ["Río", ln(K.rio, 2.6, null, 1)],
      ["Quebrada o arroyo", ln(K.rioFino, 1.5, null, 1)],
      ["Arroyo intermitente", ln(K.rioFino, 1.5, "3 2.2")],
      ["Caminos"],
      ["Camino principal", ln(K.cas, 5.2, null, 1) + ln(K.cPri, 3, null, 1)],
      ["Camino secundario", ln(K.cas, 4.2, null, 1) + ln(K.cSec, 2.2, null, 1)],
      ["Camino local", ln(K.casMin, 3.4, null, 1) + ln(K.cMin, 1.7, null, 1)],
      ["Camino de tierra", ln(K.cTrk, 1.8, "3.4 2.2")],
      ["Ferrocarril", ln(K.rielBase, 3.6) + ln(K.riel, 1.8, "3.5 3.5")]
    ];
    return '<ul class="bv-leg">' + f.map(function (r) { return r.length === 1 ? '<li class="h">' + r[0] + '</li>' : '<li>' + sv(r[1]) + '<span>' + r[0] + '</span></li>'; }).join("") + '</ul><div class="bv-nota">Límites generalizados: ubican el territorio, no trazan la frontera exacta. Pase el cursor sobre una línea para ver qué es.</div>';
  }
  /* control plegable «Líneas del mapa» (bajo los botones de zoom) */
  function control(map, osc) {
    if (map._leyL || typeof maplibregl === "undefined") return; css();
    var ctl = {onAdd: function () { var d = document.createElement("details"); d.className = "maplibregl-ctrl mz-leg"; try { d.open = localStorage.getItem("sala:leyL") === "1"; } catch (e) {} d.innerHTML = '<summary>Líneas del mapa</summary><div class="bv-in">' + leyenda(osc) + '</div>'; d.addEventListener("toggle", function () { try { localStorage.setItem("sala:leyL", d.open ? "1" : "0"); } catch (e) {} }); return d; }, onRemove: function () {}};
    map._leyL = ctl; map.addControl(ctl, "top-right");
  }
  /* ---- ¿qué es esta línea? ---- */
  var CLASE = {motorway: "Autopista", trunk: "Carretera troncal", primary: "Camino principal", secondary: "Camino secundario", tertiary: "Camino terciario", minor: "Camino local", service: "Vía de servicio", track: "Camino de tierra", path: "Sendero", pedestrian: "Sendero peatonal"};
  var SUP = {paved: "pavimentado", asphalt: "pavimentado", concrete: "pavimentado", unpaved: "sin pavimentar", gravel: "ripio", dirt: "tierra", ground: "tierra", compacted: "tierra compactada", sand: "arena"};
  var CAPAS_L = ["rio", "arroyo", "arroyo-i", "via-aut", "via-pri", "via-sec", "via-min", "via-trk", "sendero", "riel"];
  function nombres(fs) { var v = {}, o = []; fs.forEach(function (f) { var n = (f.properties || {}).n; if (n && !v[n]) { v[n] = 1; o.push(n); } }); return o; }
  function porCapa(fs, id) { return fs.filter(function (f) { return f.layer.id === id; }); }
  /* líneas bajo un punto de pantalla: [{tipo, nom, det, col, o}] ordenadas de mayor a menor jerarquía */
  function queLinea(map, pt, osc, r) {
    var K = osc ? P.osc : P.cla, out = [], R = r || 6;
    if (!map || !map.queryRenderedFeatures) return out;
    var ids = CAPAS_L.map(function (i) { return PRE + i; }).concat(["p-l", "d-l", "dep-line", "m-l"]).filter(function (id) { return map.getLayer(id) && map.getLayoutProperty(id, "visibility") !== "none"; });
    if (!ids.length) return out;
    var fs = map.queryRenderedFeatures([[pt.x - R, pt.y - R], [pt.x + R, pt.y + R]], {layers: ids}), vis = {};
    var pais = porCapa(fs, "p-l"), dep = porCapa(fs, "d-l").concat(porCapa(fs, "dep-line")), mun = porCapa(fs, "m-l");
    if (pais.length) out.push({tipo: "Frontera internacional", nom: "Bolivia", col: K.fronte, o: 0});
    if (dep.length) { var nd = nombres(dep); out.push({tipo: "Límite departamental", nom: nd.join(" | "), det: nd.length < 2 ? "el otro lado es otro departamento" : "", col: K.limDep, o: 1}); }
    if (mun.length) { var nm = nombres(mun); out.push({tipo: "Límite municipal", nom: nm.join(" | "), col: K.limMun, o: 2}); }
    fs.forEach(function (f) {
      var id = f.layer.id.indexOf(PRE) === 0 ? f.layer.id.slice(PRE.length) : "", p = f.properties || {}, nom = p["name:es"] || p.name || "", c = p["class"], k = id + "|" + c + "|" + nom;
      if (!id || vis[k]) return; vis[k] = 1;
      if (id === "rio") out.push({tipo: c === "canal" ? "Canal" : "Río", nom: nom, col: K.rio, o: 3});
      else if (id === "arroyo" || id === "arroyo-i") out.push({tipo: id === "arroyo-i" ? "Arroyo intermitente" : c === "stream" ? "Quebrada o arroyo" : "Canal de drenaje", nom: nom, det: id === "arroyo-i" ? "seco parte del año" : "", col: K.rioFino, o: 3});
      else if (id === "riel") out.push({tipo: "Ferrocarril", nom: nom, col: K.riel, o: 5});
      else { var sf = SUP[p.surface]; out.push({tipo: CLASE[c] || "Camino", nom: nom, det: sf ? sf : "", col: id === "via-pri" ? K.cPri : id === "via-aut" ? K.cAut : id === "via-sec" ? K.cSec : id === "via-trk" || id === "sendero" ? K.cTrk : K.cMin, o: 4}); }
    });
    out.sort(function (a, b) { return a.o - b.o; });
    return out.slice(0, 4);
  }
  /* mismo resultado como fragmento HTML (para sumarlo a un globo que ya existe) */
  function htmlLineas(map, pt, osc) {
    var L = queLinea(map, pt, osc); if (!L.length) return ""; css();
    return '<div class="bv-lins">' + (L.length > 1 ? '<span class="bv-h">En este punto coinciden ' + L.length + ' líneas:</span>' : "") + L.map(function (r) {
      return '<div class="bv-lin"><i style="background:' + r.col + '"></i><span><b>' + esc(r.tipo) + '</b>' + (r.nom ? ' · ' + esc(r.nom) : "") + (r.det ? '<br><small>' + esc(r.det) + '</small>' : "") + '</span></div>';
    }).join("") + '</div>';
  }
  /* globo propio al pasar el cursor, para los mapas que no tienen globo por municipio; no aparece si hay un símbolo o punto del módulo bajo el cursor */
  function identificar(map, osc) {
    if (!map || map._bvId || typeof document === "undefined") return; map._bvId = 1; css();
    var tip = document.createElement("div"); tip.className = "bv-tip"; tip.style.display = "none"; tip.setAttribute("role", "status"); map.getContainer().appendChild(tip);
    var raf = 0, ev = null;
    function oculta() { tip.style.display = "none"; }
    function otro(pt) { return map.queryRenderedFeatures(pt).some(function (f) { var t = f.layer.type; return (t === "circle" || t === "symbol") && f.layer.id.indexOf(PRE) !== 0; }); }
    map.on("mousemove", function (e) {
      ev = e; if (raf) return;
      raf = requestAnimationFrame(function () {
        raf = 0; if (!ev) return;
        var h = otro(ev.point) ? "" : htmlLineas(map, ev.point, osc);
        if (!h) { oculta(); return; }
        tip.innerHTML = h; tip.style.display = "block";
        var W = map.getContainer().clientWidth, H = map.getContainer().clientHeight, w = tip.offsetWidth, hh = tip.offsetHeight;
        tip.style.left = Math.max(4, Math.min(W - w - 4, ev.point.x + 14)) + "px"; tip.style.top = Math.max(4, Math.min(H - hh - 4, ev.point.y + 16)) + "px";
      });
    });
    map.on("movestart", oculta); map.getContainer().addEventListener("mouseleave", oculta);
  }
  /* sube las líneas y rótulos de la base por encima de los rellenos temáticos (para que no se tiñan de su color); «antes» = primera capa de límites */
  function sobre(map, antes) {
    if (!map || !map.getLayer || !map.getLayer(antes)) return;
    map.getStyle().layers.filter(function (l) { return l.id.indexOf(PRE) === 0 && l.type !== "fill" && l.type !== "background"; }).forEach(function (l) { map.moveLayer(l.id, antes); });
  }
  /* límites con trazos propios (los mismos de MAPAZ.limites) para mapas que no usan MAPAZ; requiere fuentes geojson «dep» y «mun» */
  function limites(map, osc, antes, pais) {
    var K = osc ? P.osc : P.cla, z = function (a, b, c) { return ["interpolate", ["linear"], ["zoom"], 3, a, 7, b, 11, c]; };
    if (!map.getLayer("m-l")) map.addLayer({id: "m-l", type: "line", source: "mun", paint: {"line-color": K.limMun, "line-width": z(.55, .8, 1.2), "line-opacity": z(.5, .75, .9)}}, antes);
    if (map.getSource("dep") && !map.getLayer("d-l")) map.addLayer({id: "d-l", type: "line", source: "dep", layout: {"line-join": "round"}, paint: {"line-color": K.limDep, "line-width": z(1.3, 1.9, 2.6), "line-opacity": 1}}, antes);
    contorno(map, osc, antes, pais);
  }
  /* contorno del país: la línea más marcada (sólida, con halo), dibujada con los mismos datos que los demás límites */
  function contorno(map, osc, antes, pais) {
    var K = osc ? P.osc : P.cla;
    if (pais && !map.getSource("pais")) map.addSource("pais", {type: "geojson", data: pais});
    if (!map.getSource("pais") || map.getLayer("p-l")) return;
    var lay = {"line-cap": "round", "line-join": "round"};
    map.addLayer({id: "p-h", type: "line", source: "pais", layout: lay, paint: {"line-color": K.fronteHalo, "line-width": exp(1.3, [2, 3.4, 10, 5.6, 16, 9])}}, antes);
    map.addLayer({id: "p-l", type: "line", source: "pais", layout: lay, paint: {"line-color": K.fronte, "line-width": exp(1.3, [2, 1.5, 10, 2.8, 16, 4.8])}}, antes);
  }
  return {fuente: FUENTE, glyphs: GLYPHS, pre: PRE, capas: capas, colores: function (osc) { return osc ? P.osc : P.cla; }, opRios: opRios, opRiosAplica: opRiosAplica, grupos: GRUPOS, leyenda: leyenda, control: control, queLinea: queLinea, htmlLineas: htmlLineas, identificar: identificar, sobre: sobre, limites: limites, contorno: contorno};
})();
