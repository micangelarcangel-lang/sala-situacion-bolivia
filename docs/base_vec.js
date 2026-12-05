/* Mapa base vectorial (nítido a cualquier acercamiento: ríos, caminos y nombres se redibujan en vez de agrandar una imagen).
   Datos: OpenFreeMap (https://openfreemap.org, sin clave) = teselas OpenMapTiles con datos de OpenStreetMap.
   Estilo propio en dos versiones (oscuro/claro) para que armonice con el sitio; usa el esquema OpenMapTiles (capas water, waterway, transportation, place…).
   Sin íconos de sprite: solo líneas, rellenos y texto (tipografías Noto Sans del propio OpenFreeMap). */
var BASEVEC = (function () {
  var FUENTE = {type: "vector", url: "https://tiles.openfreemap.org/planet", attribution: '<a href="https://openfreemap.org" target="_blank" rel="noopener">OpenFreeMap</a> © <a href="https://www.openmaptiles.org/" target="_blank" rel="noopener">OpenMapTiles</a> · datos © <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">colaboradores de OpenStreetMap</a>', maxzoom: 14};
  var GLYPHS = "https://tiles.openfreemap.org/fonts/{fontstack}/{range}.pbf";
  var PRE = "v-";
  var NOM = ["coalesce", ["get", "name:es"], ["get", "name"]];
  var P = {
    /* jerarquía de líneas: ríos = celeste saturado sin borde · caminos = grises con borde (más claros = más importantes) · límites = blanco/violeta pálido con trazo punteado (ver MAPAZ.limites) · ferrocarril = escalerilla */
    osc: {bg: "#0b1524", bosque: "#0e2233", resid: "#112238", parque: "#10263a", agua: "#0f3a60", rio: "#38c8ff", rioFino: "#2c9ccf", cMin: "#3b4351", cSec: "#586272", cPri: "#8b95a7", cAut: "#c5ccd8", cas: "rgba(4,8,16,.72)", riel: "#dbe1ec", rielBase: "#4d576a", fronte: "#f3efff", fronteHalo: "rgba(5,10,20,.7)", limDep: "#efeaff", limMun: "#c4b8f0", edif: "#13253d", edifL: "#1d3556",
      tCiu: "#eaf2fd", tPue: "#bfd2ec", tAld: "#93abcb", tOtr: "#6f88a8", tHalo: "#08111e", tAgua: "#6fcfff", tVia: "#9aa6ba", tPais: "#a9bfdd"},
    cla: {bg: "#edf0f4", bosque: "#dbe8d6", resid: "#e4e7ec", parque: "#d3e5cf", agua: "#b4d3ee", rio: "#1478c8", rioFino: "#4c9bd8", cMin: "#ffffff", cSec: "#fffaf0", cPri: "#f9d777", cAut: "#f2b84a", cas: "#98a2b2", riel: "#ffffff", rielBase: "#6b7686", fronte: "#241a47", fronteHalo: "rgba(255,255,255,.75)", limDep: "#1d1440", limMun: "#3b2d6b", edif: "#dde1e7", edifL: "#c8ced8",
      tCiu: "#1a2638", tPue: "#2f3e55", tAld: "#4b5b73", tOtr: "#6b7a90", tHalo: "#ffffff", tAgua: "#0f5fa3", tVia: "#52627a", tPais: "#44546d"}
  };
  var LIN = ["LineString", "MultiLineString"], POL = ["Polygon", "MultiPolygon"];
  function g(tipos) { return ["match", ["geometry-type"], tipos, true, false]; }
  function exp(b, st) { return ["interpolate", ["exponential", b], ["zoom"]].concat(st); }
  function lin(st) { return ["interpolate", ["linear"], ["zoom"]].concat(st); }
  function cls(l) { return ["match", ["get", "class"], l, true, false]; }
  /* opacidad de los ríos de la base; «tem» = el módulo dibuja su propia red hídrica (hidrología): la base queda casi invisible hasta el detalle fino para no duplicar trazos */
  function opRios(tem) {
    var i = ["==", ["get", "intermittent"], 1];
    return {rio: tem ? lin([10.5, 0, 12.5, ["case", i, .3, .6]]) : lin([8, ["case", i, .35, .7], 12, ["case", i, .5, .95]]), arroyo: tem ? lin([11.5, 0, 13.5, .5]) : lin([11, .4, 14, .8])};
  }
  function sinTunel() { return ["!=", ["get", "brunnel"], "tunnel"]; }

  function capas(osc) {
    var c = osc ? P.osc : P.cla, L = [];
    function add(o) { o.id = PRE + o.id; o.source = "ofm"; L.push(o); }
    function carretera(id, clases, minz, b, st, color, cas) {
      var f = ["all", g(LIN), sinTunel(), cls(clases)], st2 = st.map(function (v, i) { return i % 2 ? v * 1.6 + .6 : v; });
      if (cas) add({id: id + "-c", type: "line", "source-layer": "transportation", minzoom: minz, filter: f, layout: {"line-cap": "round", "line-join": "round"}, paint: {"line-color": c.cas, "line-width": exp(b, st2)}});
      add({id: id, type: "line", "source-layer": "transportation", minzoom: minz, filter: f, layout: {"line-cap": "round", "line-join": "round"}, paint: {"line-color": color, "line-width": exp(b, st)}});
    }
    add({id: "fondo", type: "background", paint: {"background-color": c.bg}});
    delete L[0].source;
    /* sin relleno de bosque / uso de suelo / parques: eran manchas azules sin significado para la vigilancia; solo agua, vías, límites y nombres */
    add({id: "agua", type: "fill", "source-layer": "water", filter: ["all", g(POL), sinTunel()], paint: {"fill-color": c.agua, "fill-antialias": true}});
    /* ríos: celeste saturado, sin borde, adelgazan aguas arriba; los intermitentes (frecuentes en Bolivia) más tenues */
    add({id: "rio", type: "line", "source-layer": "waterway", minzoom: 8, filter: ["all", g(LIN), cls(["river", "canal"])], layout: {"line-cap": "round", "line-join": "round"}, paint: {"line-color": c.rio, "line-opacity": opRios(false).rio, "line-width": exp(1.6, [8, .7, 11, 1.5, 14, 3.2, 18, 9])}});
    add({id: "arroyo", type: "line", "source-layer": "waterway", minzoom: 11, filter: ["all", g(LIN), cls(["stream", "drain", "ditch"])], layout: {"line-cap": "round", "line-join": "round"}, paint: {"line-color": c.rioFino, "line-opacity": opRios(false).arroyo, "line-width": exp(1.6, [11, .4, 14, 1.1, 18, 3.2])}});
    add({id: "edif", type: "fill", "source-layer": "building", minzoom: 13, filter: g(POL), paint: {"fill-color": c.edif, "fill-outline-color": c.edifL, "fill-opacity": lin([13, 0, 15, 1])}});
    /* ferrocarril: «escalerilla» (base oscura + trazo claro discontinuo) para no confundirlo con un camino ni con un límite */
    add({id: "riel-c", type: "line", "source-layer": "transportation", minzoom: 9, filter: ["all", g(LIN), sinTunel(), cls(["rail", "transit"])], paint: {"line-color": c.rielBase, "line-width": lin([9, 1.6, 16, 3.6])}});
    add({id: "riel", type: "line", "source-layer": "transportation", minzoom: 9, filter: ["all", g(LIN), sinTunel(), cls(["rail", "transit"])], paint: {"line-color": c.riel, "line-width": lin([9, 1.2, 16, 2.4]), "line-dasharray": [3, 3]}});
    add({id: "sendero", type: "line", "source-layer": "transportation", minzoom: 14, filter: ["all", g(LIN), cls(["path", "pedestrian"])], layout: {"line-cap": "butt"}, paint: {"line-color": c.cSec, "line-opacity": .6, "line-width": lin([14, .5, 19, 1.6]), "line-dasharray": [1, 2]}});
    /* caminos: grises neutros, más claro y ancho = más importante; los menores recién aparecen cerca y con poca fuerza */
    carretera("via-min", ["minor", "service", "track"], 12, 1.55, [12, .5, 14, 1.5, 20, 16], c.cMin, false);
    carretera("via-sec", ["secondary", "tertiary"], 9, 1.5, [9, .5, 11, 1.2, 14, 2.8, 20, 18], c.cSec, true);
    carretera("via-pri", ["primary", "trunk"], 5, 1.45, [5, .7, 8, 1.3, 11, 2.2, 14, 4.2, 20, 22], c.cPri, true);
    carretera("via-aut", ["motorway"], 5, 1.45, [5, .9, 8, 1.7, 11, 2.8, 14, 5, 20, 26], c.cAut, true);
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
  /* leyenda de líneas (lista HTML con los mismos colores del estilo); la usan los mapas de MAPAZ y los de territorio */
  function leyenda(osc) {
    var K = osc ? P.osc : P.cla;
    function sv(c) { return '<svg viewBox="0 0 36 10" aria-hidden="true" style="width:36px;height:10px;flex:none">' + c + '</svg>'; }
    function ln(col, w, da, cap) { return '<line x1="1" y1="5" x2="35" y2="5" stroke="' + col + '" stroke-width="' + w + '"' + (da ? ' stroke-dasharray="' + da + '"' : "") + (cap ? ' stroke-linecap="round"' : "") + '/>'; }
    var f = [
      ["País", ln(K.fronteHalo, 5) + ln(K.fronte, 2.4)],
      ["Departamento", ln(K.limDep, 2.2)],
      ["Municipio", ln(K.limMun, 0.9)],
      ["Río", ln(K.rio, 2.2, null, 1)],
      ["Carretera", ln(K.cas, 4.2, null, 1) + ln(K.cPri, 2.4, null, 1)],
      ["Ferrocarril", ln(K.rielBase, 3.6) + ln(K.riel, 1.8, "3.5 3.5")]
    ];
    return '<ul class="bv-leg" style="list-style:none;margin:0;padding:0">' + f.map(function (r) { return '<li style="display:flex;align-items:center;gap:8px;padding:2px 0">' + sv(r[1]) + '<span>' + r[0] + '</span></li>'; }).join("") + '</ul><div style="font-size:10.5px;line-height:1.3;opacity:.75;margin-top:4px;max-width:196px">Los límites están generalizados: ubican el territorio, no trazan la frontera exacta ni siguen ríos o caminos al acercar.</div>';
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
  return {fuente: FUENTE, glyphs: GLYPHS, pre: PRE, capas: capas, colores: function (osc) { return osc ? P.osc : P.cla; }, opRios: opRios, leyenda: leyenda, limites: limites, contorno: contorno};
})();
