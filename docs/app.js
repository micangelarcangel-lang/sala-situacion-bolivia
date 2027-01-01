/* Tablero principal — Sala de Situación Bolivia 2.0 */
(function () {
  var S = SALA, X = S2, D = null, INIT = {}, MAPS = {};
  var VISTA = (document.body && document.body.getAttribute("data-vista")) || "";   /* «map»: página mapa-vivo.html, que usa solo la sección del mapa */
  var TABS = [["res", "Resumen", "home", "Lo más importante de hoy: tipos de evento, alertas prioritarias y gráficos"], ["map", "Mapa", "map", "Mapa interactivo con capas. Permite llegar hasta municipio"],
    ["sal", "Salud", "virus", "Eventos biológicos: brotes, epidemias, boletín del Ministerio de Salud y alertas OPS/OMS"], ["tra", "Tránsito", "car", "Accidentes detectados en la prensa, con nivel de confianza por número de medios"],
    ["inc", "Incendios", "fire", "Focos de calor por satélite (NASA FIRMS) y complejos de incendio"], ["seq", "Sequías", "sun", "Índice de sequía SPI por departamento"], ["rio", "Ríos", "water", "Caudales de ríos y riesgo de crecida (modelo GloFAS)"],
    ["ev", "Eventos", "list", "Tabla de todos los eventos con filtros por tipo, departamento y municipio; descarga en CSV/Excel/JSON"], ["rep", "Boletines PDF", "doc", "Archivo de los boletines automáticos: alertas, diarios, semanales, mensuales y reportes preliminares"], ["dat", "Descargas", "db", "Descargar la base de datos completa (CSV, Excel, JSON, GeoJSON)"], ["sal2", "Impacto en salud", "heart", "Vista transversal: víctimas de todos los tipos de evento y contexto de salud de Bolivia", "modulo.html?t=salud"]];
  X.header(VISTA ? "mapa-vivo.html" : "index.html");
  var wrap = document.querySelector(".wrap"), IC = {INFO: "info", ALERT: "shield", PULSE: "pulse", MAP: "map", LIST: "list", FIRE: "fire", SUN: "sun", WATER: "water", DL: "dl", DOC: "doc"};
  wrap.innerHTML = wrap.innerHTML.replace(/__I_(\w+)__/g, function (_, k) { return X.ic(IC[k]); });
  function $(id) { return document.getElementById(id); }
  var HOY = S.diaKey(Date.now()), DIA = 86400000;
  var NIVN = {"VERDE": 0, "AMARILLO": 1, "AMARILLA": 1, "NARANJA": 2, "ROJO": 2.99, "ROJA": 3};
  function nivN(t) { t = (t || "").toUpperCase(); return t === "ROJO" || t === "ROJA" ? 3 : t === "NARANJA" ? 2 : t.indexOf("AMARIL") === 0 ? 1 : t === "VERDE" ? 0 : -1; }
  function fichaUrl(id) { return "evento.html?id=" + encodeURIComponent(id); }
  function kpi(l, v, d, col, ic) { return '<div class="card kpi" style="--k:' + col + '"><div class="ic" style="color:' + col + '">' + X.ic(ic) + '</div><div class="l">' + l + '</div><div class="v">' + v + '</div><div class="d">' + d + '</div></div>'; }
  function mesesAtras(um, n) { var p = um.split("-"), y = +p[0], m = +p[1], o = []; for (var i = n - 1; i >= 0; i--) { var t = y * 12 + (m - 1) - i; o.push(Math.floor(t / 12) + "-" + ("0" + (t % 12 + 1)).slice(-2)); } return o; }
  var SPICOL = ["#c0392b", -2, "#ef8a3b", -1.5, "#f7c873", -1, "#eef1f5", 1, "#8fc0e8", 1.5, "#3b82c4", 2, "#1d4e9c"];
  var SPICLS = [["Extrema", "#c0392b"], ["Severa", "#ef8a3b"], ["Moderada", "#f7c873"], ["Normal", "#eef1f5"], ["Húmedo", "#8fc0e8"], ["Muy húmedo", "#3b82c4"], ["Extremo húmedo", "#1d4e9c"]];
  function spiColor(v) { if (v == null) return "#ccd3dd"; var c = SPICOL[0]; for (var i = 1; i < SPICOL.length; i += 2) if (v >= SPICOL[i]) c = SPICOL[i + 1]; return c; }
  var COLNIV = {0: "#2e9e5b", 1: "#f5b700", 2: "#f26a1b", 3: "#d7263d"};

  /* ---------- datos derivados ---------- */
  function derivar() {
    var d = D, P = (d.focos_puntos && d.focos_puntos.puntos) || [], dias = (d.focos_puntos && d.focos_puntos.dias) || [];
    d.P = P; d.dias = dias; d.ultDia = dias.length ? dias[dias.length - 1] : null;
    d.sis = ((d.sismos_oficiales && d.sismos_oficiales.sismos) || []).map(function (s) { s.ts = new Date(s.fecha_local.replace(" ", "T") + "-04:00").getTime(); return s; });
    d.avisos = ((d.senamhi_alertas && d.senamhi_alertas.alertas) || []).filter(function (a) { return (a.fin || "9999") >= HOY; });
    d.sq = (d.sequia && d.sequia.departamentos) || {};
    d.cau = ((d.caudales && d.caudales.puntos) || []).filter(function (p) { return p.fechas; });
    var ts = [d.eventos_unificados && d.eventos_unificados.generado, d.focos_puntos && d.focos_puntos.actualizado && Date.parse(d.focos_puntos.actualizado), d.estado_fuentes && d.estado_fuentes.generado].filter(function (x) { return x && !isNaN(x); });
    X.live(Math.max.apply(null, ts.concat([0])) || null);
  }

  /* ---------- RESUMEN ---------- */
  function resumen() {
    tipos(); menuTerr();
    var ev = D.ev, now = Date.now(), ult24 = ev.filter(function (e) { return e.ts > now - DIA && e.origen !== "modelo" && e.origen !== "epidemiologia"; });
    var av2 = D.avisos.filter(function (a) { return nivN(a.nivel) >= 2; }), avR = D.avisos.filter(function (a) { return nivN(a.nivel) === 3; });
    var nHoy = 0, nAyer = 0; D.P.forEach(function (p) { if (p[3] === D.ultDia) nHoy++; });
    var di = D.dias.length > 1 ? D.dias[D.dias.length - 2] : null; if (di) D.P.forEach(function (p) { if (p[3] === di) nAyer++; });
    var cp = (D.focos_complejos && D.focos_complejos.complejos) || [], mayor = cp[0];
    var sis7 = D.sis.filter(function (s) { return s.ts > now - 7 * DIA; }), mx = sis7.reduce(function (a, s) { return Math.max(a, s.mag); }, 0);
    var seq = Object.keys(D.sq).filter(function (k) { return D.sq[k].spi3 != null && D.sq[k].spi3 <= -1; });
    var rios = D.cau.filter(function (p) { return (p.nivel || 0) >= 1; });
    var fr = [];
    fr.push(av2.length ? av2.length + " aviso" + (av2.length > 1 ? "s" : "") + " naranja/rojo vigente" + (av2.length > 1 ? "s" : "") + " del SENAMHI" + (avR.length ? " (" + avR.length + " rojo)" : "") : "sin avisos naranja o rojos vigentes del SENAMHI");
    if (!D.focos_puntos) fr.push("focos de calor: datos en preparación"); else if (D.ultDia) fr.push(nHoy + " focos de calor detectados el " + D.ultDia.slice(8) + "/" + D.ultDia.slice(5, 7) + (mayor ? ", el mayor complejo en " + mayor.municipio + " (" + mayor.departamento + ", " + mayor.n + " focos)" : ""));
    fr.push(sis7.length ? sis7.length + " sismos en 7 días (máx. M " + mx.toFixed(1) + ")" : "sin sismos registrados en 7 días");
    if (seq.length) fr.push("déficit de lluvia (SPI-3) en " + seq.join(", ")); if (rios.length) fr.push(rios.length + " río" + (rios.length > 1 ? "s" : "") + " con caudal sobre lo normal");
    $("heroT").textContent = "Hoy: " + fr.join(" · ") + ".";
    var ext = [];
    if (mayor) ext.push("Mayor complejo de focos de calor: " + mayor.municipio + " (" + mayor.departamento + ", " + mayor.n + " focos)");
    if (rios.length) ext.push(rios.length + " río" + (rios.length > 1 ? "s" : "") + " con caudal sobre lo normal: " + rios.map(function (r) { return (r.rio || "") + (r.nombre ? " (" + r.nombre + ")" : ""); }).filter(Boolean).slice(0, 3).join(", "));
    $("parteH").innerHTML = '<div class="hp-eye">Parte de situación · ' + new Date().toLocaleDateString("es-BO", {weekday: "long", day: "numeric", month: "long", timeZone: "America/La_Paz"}) + '</div><div class="grid g4 kp" id="kpis"></div>' + (ext.length ? '<div class="hp-x">' + ext.map(function (f, i) { return '<div class="hp-ln"><i style="background:' + ["#ff8a3d", "#19b8a6"][i] + '"></i>' + S.esc(f.replace(/:\s*$/, "")) + '</div>'; }).join("") + '</div>' : "") + '<div class="hp-f"><a class="btn p" href="triangulacion.html">Ver dónde coinciden las fuentes</a><span class="nota">Triangulación: qué verificar primero</span></div>';
    var nSeqP = ev.filter(function (e) { return e.categoria === "climatológica" && e.origen === "prensa" && e.ts > now - 14 * DIA && /sequ[ií]a/i.test(e.titulo || ""); }).length;   /* el modelo (SPI) y la prensa pueden discrepar: se muestran las dos lecturas */
    $("kpis").innerHTML = kpi("Avisos SENAMHI vigentes", D.avisos.length, av2.length + " naranja/rojo", av2.length ? "#f26a1b" : "#2e9e5b", "shield") +
      kpi("Focos de calor (último día)", nHoy.toLocaleString("es-BO"), di ? (nHoy >= nAyer ? '<span class="up">▲ ' : '<span class="dn">▼ ') + Math.abs(nHoy - nAyer).toLocaleString("es-BO") + "</span> vs. día anterior" : "NASA FIRMS", "#d7263d", "fire") +
      kpi("Sismos en 7 días", sis7.length, sis7.length ? "máxima M " + mx.toFixed(1) : "—", "#8d6e63", "pulse") +
      kpi("Sequía (SPI-3 ≤ −1)", seq.length + " dep.", seq.length ? seq.join(", ") : (nSeqP >= 3 ? "Modelo: sin déficit · prensa: " + nSeqP + " notas sobre sequía (14 d)" : "Sin déficit relevante"), seq.length || nSeqP >= 3 ? "#ef8a3b" : "#2e9e5b", "sun");
    /* prioritarios */
    var pr = [];
    ev.forEach(function (e) {
      var s = 0;
      if (e.origen === "senamhi" && e.nivel >= 2 && ((e.cifras && e.cifras.fin) || "9") >= HOY) s = 100 + e.nivel * 10;
      else if (e.origen === "foco" && e.cifras && e.cifras.detecciones >= 40 && e.ts > now - 2 * DIA) s = 60 + Math.min(30, e.cifras.detecciones / 10);
      else if (e.origen === "caudal") s = 70;
      else if (e.origen === "sismo" && e.cifras && e.cifras.magnitud >= 4.5 && e.ts > now - 7 * DIA) s = 65 + e.cifras.magnitud;
      else if (e.origen === "sequia") s = 50;
      else if (e.origen === "reporte" && e.nivel >= 2 && (e.ts_ult || e.ts) > now - 4 * DIA) s = 90 + e.nivel;
      else if (e.origen === "prensa" && e.nivel >= 2 && (e.ts_ult || e.ts) > now - 3 * DIA) s = 55 + e.nivel + Math.min(8, ((e.medios || []).length || 0) / 2);   /* cuenta la última actividad del hecho, no solo la primera nota; más medios, más arriba */
      if (s) pr.push([s, e]);
    });
    /* un mismo asunto aparece una sola vez: se conserva el registro más reciente (p. ej. el mismo complejo de focos en días distintos) */
    var uniq = {}; pr.forEach(function (p) { var e = p[1], k = e.origen + "|" + String(e.titulo || "").replace(/\(.*?\)/g, "").replace(/\s+/g, " ").trim().toLowerCase() + "|" + (e.lugar || ""); if (!uniq[k] || (e.ts || 0) > (uniq[k][1].ts || 0)) uniq[k] = p; });
    pr = Object.keys(uniq).map(function (k) { return uniq[k]; });
    pr.sort(function (a, b) { return b[0] - a[0] || b[1].ts - a[1].ts; });
    $("prior").innerHTML = pr.slice(0, 6).map(function (p) {
      var e = p[1], c = e.nivel != null ? COLNIV[e.nivel] : (S.COLCAT[e.categoria] || "#999");
      return '<a class="alert" href="' + fichaUrl(e.id) + '" style="--c:' + c + ';color:inherit;text-decoration:none"><div style="flex:1"><div class="t">' + S.esc(e.titulo) + '</div><div class="m">' + S.esc(e.lugar || (e.departamentos || []).join(", ")) + ' · ' + S.fecha(e.ts) + '</div></div><div style="text-align:right;display:flex;gap:4px;flex-direction:column;align-items:flex-end">' + S.badgeNivel(e) + X.confBadge(e) + '</div></a>';
    }).join("") || '<p class="vacio">No hay alertas prioritarias en este momento.</p>';
    /* gráficos */
    var cnt = {"Alta": 0, "Media": 0, "Baja": 0}, ev30 = unico(ev.filter(function (e) { return e.origen !== "modelo" && e.ts > now - 30 * DIA; }));   /* misma base que las tarjetas: 30 días, focos una vez por municipio */
    ev30.forEach(function (e) { if (e.confianza) cnt[e.confianza.nivel]++; });
    if (window.ECO) ECO.pintar({ev30: ev30, conf: cnt, ev: ev});   /* presentación y «Cómo trabaja la sala»: usan la misma base (30 días) que las tarjetas y este gráfico */
    X.chart("chConf", {tooltip: {trigger: "item"}, legend: {bottom: 0}, series: [{type: "pie", radius: ["48%", "72%"], center: ["50%", "44%"], itemStyle: {borderRadius: 6, borderColor: X.css("--card"), borderWidth: 2}, label: {formatter: "{b}\n{c}", color: X.css("--ink")}, data: [{name: "Alta", value: cnt.Alta, itemStyle: {color: "#0b7a53"}}, {name: "Media", value: cnt.Media, itemStyle: {color: "#d9a400"}}, {name: "Baja", value: cnt.Baja, itemStyle: {color: "#8896ab"}}]}]});
    var cats = S.CAT.slice(0, 7), dd = []; for (var i = 30; i >= 1; i--) dd.push(S.diaKey(now - i * DIA));   /* 30 días completos, hasta ayer: el día en curso está incompleto y haría caer las curvas */
    var m = {}, fo = {}; ev.forEach(function (e) { if (e.origen === "modelo") return; var k = S.diaKey(e.ts); if (e.origen === "foco") { fo[k] = (fo[k] || 0) + 1; return; } (m[e.categoria] = m[e.categoria] || {})[k] = (m[e.categoria][k] || 0) + 1; });
    X.chart("chEvol", {tooltip: {trigger: "axis"}, legend: {top: 0, type: "plain", itemWidth: 14, itemGap: 10}, grid: {left: 36, right: 44, top: 62, bottom: 30}, xAxis: {type: "category", data: dd.map(function (k) { return k.slice(5).split("-").reverse().join("/"); }), boundaryGap: false, axisLabel: {interval: 4}}, yAxis: [{type: "value"}, {type: "value", splitLine: {show: false}}],
      series: cats.map(function (c) { return {name: c, type: "line", stack: "t", smooth: .2, symbol: "none", areaStyle: {opacity: .75}, lineStyle: {width: 1}, itemStyle: {color: S.COLCAT[c]}, data: dd.map(function (k) { return (m[c] || {})[k] || 0; })}; })
        .concat([{name: "Focos de calor (municipios por día, eje derecho)", type: "line", yAxisIndex: 1, symbol: "none", smooth: .2, lineStyle: {width: 2, type: "dashed", color: "#f5b700"}, itemStyle: {color: "#f5b700"}, data: dd.map(function (k) { return fo[k] || 0; })}])});
    var h = {}; ev30.forEach(function (e) { (e.departamentos || []).forEach(function (dp) { var k = dp + "|" + e.categoria; h[k] = (h[k] || 0) + 1; }); });
    var oscuro = document.documentElement.getAttribute("data-theme") === "dark";
    var hd = [], hm = 1; S.DEPS.forEach(function (dp, y) { cats.forEach(function (c, x) { var v = h[dp + "|" + c] || 0; hm = Math.max(hm, v); hd.push([x, y, v || null]); }); });
    X.chart("chHeat", {tooltip: {formatter: function (p) { return S.DEPS[p.value[1]] + " · " + cats[p.value[0]] + ": <b>" + (p.value[2] || 0) + "</b>"; }}, grid: {left: 100, right: 14, top: 10, bottom: 70}, xAxis: {type: "category", data: cats, axisLabel: {rotate: 35}, splitArea: {show: true}}, yAxis: {type: "category", data: S.DEPS, inverse: true},
      visualMap: {min: 0, max: hm, calculable: false, orient: "horizontal", left: "center", bottom: 0, itemWidth: 12, itemHeight: 140, inRange: {color: oscuro ? ["#243f5f", "#2a62a4", "#3584d0", "#52a5ee"] : ["#e8f1fb", "#7fb2e5", "#1d6fb8", "#0b3b6e"]}, textStyle: {color: X.css("--mut")}},
      series: [{type: "heatmap", data: hd, label: {show: true, formatter: function (p) { var v = p.value[2]; return v ? "{" + (v > hm * .45 || oscuro ? "w" : "k") + "|" + v + "}" : ""; }, rich: {w: {color: "#fff", fontWeight: 700}, k: {color: "#0b2a4a", fontWeight: 700}}}, itemStyle: {borderColor: X.css("--card"), borderWidth: 2, borderRadius: 4}}]});
    graficosExtra(ev, now);
    /* sankey */
    var fam = {prensa: "Prensa", senamhi: "SENAMHI", sismo: "San Calixto", foco: "NASA FIRMS", epidemiologia: "Epidemiología MSD/OPS", modelo: "Modelos abiertos", gdacs: "GDACS/USGS", usgs: "GDACS/USGS", sequia: "Modelos abiertos", caudal: "Modelos abiertos"}, lk = {}, nodes = {};
    unico(ev.filter(function (e) { return e.ts >= now - 30 * DIA || e.origen === "sequia" || e.origen === "epidemiologia"; })).forEach(function (e) { var a = fam[e.origen] || e.origen, b = e.categoria; lk[a + "|" + b] = (lk[a + "|" + b] || 0) + 1; nodes[a] = 1; nodes[b] = 1; });
    X.chart("chSank", {tooltip: {trigger: "item"}, series: [{type: "sankey", left: 8, right: 90, top: 8, bottom: 8, nodeGap: 10, emphasis: {focus: "adjacency"}, lineStyle: {color: "gradient", curveness: .5, opacity: .45}, label: {color: X.css("--ink"), fontSize: 12},
      data: Object.keys(nodes).map(function (n) { return {name: n, itemStyle: {color: S.COLCAT[n] || "#1d6fb8"}}; }), links: Object.keys(lk).map(function (k) { var p = k.split("|"); return {source: p[0], target: p[1], value: lk[k]}; })}]});
    if ($("chSis")) X.chart("chSis", {tooltip: {formatter: function (p) { var s = p.data[3]; return "<b>M " + p.data[1] + "</b><br>" + s.fecha_local + "<br>" + s.provincia + ", " + s.departamento + "<br>Prof. " + s.prof_km + " km"; }}, grid: {left: 40, right: 14, top: 14, bottom: 60}, xAxis: {type: "time"}, yAxis: {type: "value", name: "Magnitud", min: 2, nameTextStyle: {color: X.css("--mut")}},
      visualMap: {dimension: 2, min: 0, max: 300, orient: "horizontal", left: "center", bottom: 0, itemWidth: 12, itemHeight: 120, text: ["profundo", "superficial"], inRange: {color: ["#d7263d", "#f5b700", "#2a7fd1"]}, textStyle: {color: X.css("--mut")}},
      series: [{type: "scatter", symbolSize: function (v) { return 5 + Math.pow(v[1], 2) * 1.2; }, itemStyle: {opacity: .85, borderColor: "#fff", borderWidth: 1}, data: D.sis.map(function (s) { return [s.ts, s.mag, s.prof_km, s]; })}]});
  }

  /* ---------- MAPA ---------- */
  function estilo(base) {
    var l = [{id: "bg", type: "background", paint: {"background-color": X.css("--soft") || "#f3f6fb"}}], src = {};
    var osc = document.documentElement.getAttribute("data-theme") === "dark";
    if (base) { src.osm = {type: "raster", tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"], tileSize: 256, maxzoom: 18, attribution: "© OpenStreetMap"}; l.push({id: "osm", type: "raster", source: "osm", paint: {"raster-opacity": osc ? .55 : .75, "raster-brightness-max": osc ? .42 : 1, "raster-saturation": osc ? -.4 : 0}}); }
    return {version: 8, sources: src, layers: l};
  }
  function geoCopia(g) { return JSON.parse(JSON.stringify(g || {type: "FeatureCollection", features: []})); }
  function puntosGeo(P, dias) { var s = D.dias.slice(-dias); return {type: "FeatureCollection", features: P.filter(function (p) { return s.indexOf(p[3]) >= 0; }).map(function (p) { return {type: "Feature", properties: {frp: p[2], f: p[3], dep: p[4], mun: p[5]}, geometry: {type: "Point", coordinates: [p[1], p[0]]}}; })}; }
  function nuevoMapa(id, base) {
    var m = new maplibregl.Map({container: id, style: estilo(base !== false), bounds: [[-69.9, -23.1], [-57.2, -9.4]], fitBoundsOptions: {padding: 10}, attributionControl: {compact: true}, preserveDrawingBuffer: true});
    m.addControl(new maplibregl.NavigationControl({showCompass: false}), "top-right"); m.addControl(new maplibregl.ScaleControl({unit: "metric"}), "bottom-left"); return m;
  }
  function capaHeat(m, dias, vis) {
    m.addSource("focos", {type: "geojson", data: puntosGeo(D.P, dias)});
    m.addLayer({id: "heat", type: "heatmap", source: "focos", maxzoom: 11, layout: {visibility: vis ? "visible" : "none"}, paint: {"heatmap-weight": ["interpolate", ["linear"], ["get", "frp"], 0, .25, 30, 1], "heatmap-intensity": ["interpolate", ["linear"], ["zoom"], 3, .35, 6, .7, 9, 1.8], "heatmap-radius": ["interpolate", ["linear"], ["zoom"], 3, 5, 6, 12, 9, 28], "heatmap-opacity": .88,
      "heatmap-color": ["interpolate", ["linear"], ["heatmap-density"], 0, "rgba(255,255,178,0)", .1, "rgba(254,217,118,.55)", .3, "#feb24c", .5, "#fd8d3c", .7, "#f03b20", .9, "#bd0026", 1, "#7a0026"]}});
    m.addLayer({id: "focoPt", type: "circle", source: "focos", minzoom: 8.5, layout: {visibility: vis ? "visible" : "none"}, paint: {"circle-radius": ["interpolate", ["linear"], ["get", "frp"], 0, 3, 40, 8], "circle-color": "#f03b20", "circle-opacity": .8, "circle-stroke-color": "#fff", "circle-stroke-width": 1}});
    m.on("click", "focoPt", function (e) { var p = e.features[0].properties; new maplibregl.Popup().setLngLat(e.lngLat).setHTML('<div class="pop"><b>Foco de calor</b>' + S.esc(p.mun) + ", " + S.esc(p.dep) + "<br>" + S.esc(p.f) + " · FRP " + p.frp + " MW</div>").addTo(m); });
  }
  function popEv(m, capa, fn) { m.on("click", capa, function (e) { new maplibregl.Popup().setLngLat(e.lngLat).setHTML('<div class="pop">' + fn(e.features[0].properties) + '</div>').addTo(m); }); m.on("mouseenter", capa, function () { m.getCanvas().style.cursor = "pointer"; }); m.on("mouseleave", capa, function () { m.getCanvas().style.cursor = ""; }); }
  function depSpi(escala) { var g = geoCopia(D.geoDep); g.features.forEach(function (f) { var v = D.sq[f.properties.n]; f.properties.spi = v ? v["spi" + escala] : null; f.properties.cl = v ? v["clase" + escala] : ""; }); return g; }
  /* ---- Territorio: el mapa parte de lo esencial (departamentos y focos de calor); el resto se añade desde «Capas». Datos solo al pasar el cursor. ---- */
  var NCV = ["#2e9e5b", "#f5b700", "#f26a1b", "#d7263d"], AMB = "#ffb02e", TR_KM = 80, TR_KM_LG = 320;
  function rombo(m) {
    if (m.hasImage("ev-d")) return; var n = 48, c = document.createElement("canvas"), x; c.width = c.height = n; x = c.getContext("2d");
    x.translate(n / 2, n / 2); x.rotate(Math.PI / 4); x.lineWidth = 6; x.strokeStyle = "#fff"; x.strokeRect(-13, -13, 26, 26); x.fillStyle = "#fff"; x.fillRect(-5, -5, 10, 10);
    m.addImage("ev-d", x.getImageData(0, 0, n, n), {pixelRatio: 2, sdf: true});
  }
  function datosRios(m) {
    var tr = [], pt = [];
    D.cau.forEach(function (c, i) {
      var t = HMAP.tramo(c, TR_KM), col = NCV[Math.min(3, c.nivel || 0)];
      if (t) { var t2 = HMAP.tramo(c, TR_KM_LG); if (t2 && t2.coords.length > t.coords.length) tr.push({type: "Feature", geometry: {type: "LineString", coordinates: t2.coords}, properties: {i: i, c: col, rn: t.rio, lg: 1}}); tr.push({type: "Feature", geometry: {type: "LineString", coordinates: t.coords}, properties: {i: i, c: col, rn: t.rio, lg: 0}}); }
      pt.push({type: "Feature", geometry: {type: "Point", coordinates: [t ? t.x : c.lon, t ? t.y : c.lat]}, properties: {i: i, c: col, p: (c.nivel || 0) >= 2 ? 1 : 0, s: 0}});
    });
    HMAP.setData(m, "h-tr", tr); HMAP.setData(m, "h-pt", pt);
  }
  var EVL = ["sis", "comp", "evs", "focoPt"];
  function textoEv(l, p) {
    if (l === "comp") return "<b style='margin:0'>Complejo de focos de calor</b>" + S.esc(p.lugar) + "<br>" + p.n + " detecciones · " + p.frp + " MW<br><i>Detección satelital: no confirma un incendio</i><br>clic para abrir el informe";
    if (l === "sis") return "<b style='margin:0'>Sismo M " + p.mag + "</b>" + S.esc(p.l) + "<br>" + S.esc(p.t) + " · prof. " + p.p + " km<br>clic para abrir el informe";
    if (l === "evs") return "<b style='margin:0'>" + S.esc(p.t) + "</b>" + S.esc(p.c) + (p.l ? " · " + S.esc(p.l) : "") + "<br><i>ubicación aproximada</i><br>clic para abrir el informe";
    return "<b style='margin:0'>Foco de calor</b>" + S.esc(p.mun) + ", " + S.esc(p.dep) + "<br>" + S.esc(p.f) + " · FRP " + p.frp + " MW<br><i>Detección satelital (VIIRS): no confirma un incendio</i>";
  }
  function hoverEv(m) {
    var pop = m._pop, rq = 0, ev = null, mio = false;
    function vivas() { return EVL.filter(function (l) { return m.getLayer(l) && m.getLayoutProperty(l, "visibility") !== "none"; }); }
    function arriba(pt) { var ls = vivas(), fs = ls.length ? m.queryRenderedFeatures(pt, {layers: ls}) : [], i, j; for (i = 0; i < EVL.length; i++) for (j = 0; j < fs.length; j++) if (fs[j].layer.id === EVL[i]) return fs[j]; return null; }
    m.on("mousemove", function (e) {
      ev = e; if (rq) return;
      rq = requestAnimationFrame(function () { rq = 0; if (!ev) return; var f = arriba(ev.point);
        if (f) { mio = true; m.getCanvas().style.cursor = f.layer.id === "focoPt" ? "help" : "pointer"; pop.setLngLat(ev.lngLat).setHTML('<div class="pop">' + textoEv(f.layer.id, f.properties) + '</div>').addTo(m); }
        else if (mio) { mio = false; pop.remove(); m.getCanvas().style.cursor = ""; }
      });
    });
    m.getCanvas().addEventListener("mouseleave", function () { if (mio) { mio = false; pop.remove(); } });
    m.on("click", function (e) { var f = arriba(e.point); if (f && f.properties.id) location.href = fichaUrl(f.properties.id); });
  }
  function mapaGeneral() {
    var m = MAPS.gen = nuevoMapa("mapa", true), lis = 0; controlesTerr(); m._pop = new maplibregl.Popup({closeButton: false, closeOnClick: false, offset: 10, maxWidth: "300px"}); m._evl = EVL.concat(["h-pt-c", "h-tr-l"]);
    function listo() {
      if (++lis < 2) return;
      var mun = geoCopia(D.geoMun), niv = {}; D.avisos.forEach(function (a) { var n = nivN(a.nivel); if (n < 0) return; (a.municipios || []).forEach(function (t) { var k = t; if (niv[k] == null || n > niv[k]) niv[k] = n; }); });
      mun.features.forEach(function (f) { var v = niv[f.properties.n + " (" + f.properties.d + ")"]; f.properties.niv = v == null ? -1 : v; });
      m.addSource("mun", {type: "geojson", data: mun}); m.addSource("dep", {type: "geojson", data: depSpi(3)});
      m.addLayer({id: "mun-fill", type: "fill", source: "mun", layout: {visibility: "none"}, paint: {"fill-color": ["match", ["round", ["get", "niv"]], 0, "#bfe5c9", 1, "#f9dc6b", 2, "#f7a15e", 3, "#e5576a", "rgba(0,0,0,0)"], "fill-opacity": ["case", [">=", ["get", "niv"], 0], .75, 0]}});
      m.addLayer({id: "dep-fill", type: "fill", source: "dep", layout: {visibility: "none"}, paint: {"fill-color": ["step", ["coalesce", ["get", "spi"], 0]].concat(SPICOL), "fill-opacity": .7}});
      HMAP.bajo(m);
      m.addLayer({id: "dep-line", type: "line", source: "dep", layout: {"line-join": "round"}, paint: {"line-color": (document.documentElement.getAttribute("data-theme") === "dark" ? "#efeaff" : "#1d1440"), "line-width": 1.5, "line-opacity": .95}});
      capasMun(m); HMAP.alto(m); rombo(m);
      capaHeat(m, 3, true);
      m.setPaintProperty("focoPt", "circle-radius", ["interpolate", ["linear"], ["get", "frp"], 0, 2.4, 40, 6]); m.setPaintProperty("focoPt", "circle-stroke-width", .8);
      var cp = ((D.focos_complejos && D.focos_complejos.complejos) || []).map(function (c) { return {type: "Feature", properties: {n: c.n, frp: c.frp_mw, lugar: c.municipio + ", " + c.departamento, id: "complejo:" + c.id + ":" + c.departamento}, geometry: {type: "Point", coordinates: [c.lon, c.lat]}}; });
      m.addSource("comp", {type: "geojson", data: {type: "FeatureCollection", features: cp}});
      m.addLayer({id: "comp", type: "circle", source: "comp", paint: {"circle-radius": ["interpolate", ["linear"], ["get", "n"], 8, 7, 120, 20], "circle-color": "rgba(255,176,46,.10)", "circle-stroke-color": AMB, "circle-stroke-width": 1.6}});
      var sis = D.sis.filter(function (z) { return z.ts > Date.now() - 7 * DIA; }).map(function (z) { return {type: "Feature", properties: {mag: z.mag, t: z.fecha_local, l: z.provincia + ", " + z.departamento, p: z.prof_km, id: "sismo:" + z.id, ts: z.ts}, geometry: {type: "Point", coordinates: [z.lon, z.lat]}}; });
      var PC = ["step", ["coalesce", ["get", "p"], 30], "#d7263d", 70, "#f2a41b", 300, "#5b6cff"], MG = ["interpolate", ["linear"], ["get", "mag"], 2, 3.5, 3, 6, 4, 10, 5, 16, 6, 24];
      m.addSource("sis", {type: "geojson", data: {type: "FeatureCollection", features: sis}});
      m.addLayer({id: "sis-g", type: "circle", source: "sis", paint: {"circle-radius": ["*", MG, 2], "circle-color": PC, "circle-opacity": .14, "circle-blur": 1}});
      m.addLayer({id: "sis", type: "circle", source: "sis", paint: {"circle-radius": MG, "circle-color": PC, "circle-opacity": .2, "circle-stroke-color": PC, "circle-stroke-width": 1.8, "circle-stroke-opacity": .95}});
      var evs = D.ev.filter(function (e) { return e.lat != null && ["foco", "sismo", "caudal", "modelo"].indexOf(e.origen) < 0; }).map(function (e) { return {type: "Feature", properties: {t: e.titulo, c: e.categoria, id: e.id, l: e.lugar || "", ts: e.ts}, geometry: {type: "Point", coordinates: [e.lon, e.lat]}}; });
      var col = ["match", ["get", "c"]]; Object.keys(S.COLCAT).forEach(function (k) { col.push(k, S.COLCAT[k]); }); col.push("#9aa7bd");
      m.addSource("evs", {type: "geojson", data: {type: "FeatureCollection", features: evs}});
      m.addLayer({id: "evs", type: "symbol", source: "evs", layout: {"icon-image": "ev-d", "icon-size": ["interpolate", ["linear"], ["zoom"], 4, .5, 9, .8], "icon-allow-overlap": true, "icon-ignore-placement": true}, paint: {"icon-color": col, "icon-halo-color": "rgba(5,13,28,.85)", "icon-halo-width": 1}});
      datosRios(m);
      HMAP.enlaza(m, {
        tip: function (k, i) { var c = D.cau[i]; if (!c) return ""; return '<b style="margin:0">' + S.esc(c.nombre) + ' · ' + S.esc(c.rio) + '</b><span style="color:' + NCV[Math.min(3, c.nivel || 0)] + '">●</span> ' + S.esc(c.estado) + '<br><i>punto de medición del modelo GloFAS; el tramo es indicativo (±' + TR_KM + ' km)</i><br>clic para abrir el informe'; },
        tipLluvia: function () { return ""; },
        clic: function (k, i) { var c = D.cau[i]; if (c) location.href = fichaUrl("caudal:" + c.nombre + ":" + c.hoy); }
      });
      hoverEv(m); ligarCapas(m); leyenda();
      if (VISTA) vivo(m, evs, sis);
    }
    HMAP.carga(listo); m.on("load", listo);
  }
  function vis(m, ids, on) { ids.forEach(function (i) { if (m.getLayer(i)) m.setLayoutProperty(i, "visibility", on ? "visible" : "none"); }); }
  /* Hidrografía del mapa general: cada río se dibuja una sola vez. Sin guiones animados («rayas sobre rayas»), con la red de ríos atenuada
     cuando se ven los tramos monitoreados y con el límite de cuenca fino. Los módulos de hidrología y clima conservan su estilo animado. */
  function limpia(m) {
    vis(m, ["h-rio-fl", "h-tr-fl", "h-ar-fl"], false);
    var mon = $("lRio") && $("lRio").checked;
    if (m.getLayer("h-rio-ab")) m.setPaintProperty("h-rio-ab", "line-opacity", mon ? ["match", ["get", "c"], "A", .35, .28] : ["match", ["get", "c"], "A", .92, .75]);
    if (m.getLayer("h-rio-c")) m.setPaintProperty("h-rio-c", "line-opacity", mon ? .22 : .55);
    if (m.getLayer("h-cu-l")) { m.setPaintProperty("h-cu-l", "line-width", ["interpolate", ["linear"], ["zoom"], 3, 1, 9, 1.8]); m.setPaintProperty("h-cu-l", "line-blur", 0); m.setPaintProperty("h-cu-l", "line-opacity", .5); }
  }
  function ligarCapas(m) {
    var G = {lHeat: ["heat", "focoPt"], lComp: ["comp"], lSis: ["sis-g", "sis"], lEv: ["evs"], lRed: ["h-rio-c", "h-rio-ab", "h-rio-fl", "h-rio-hit", "h-rio-hitc"], lCue: ["h-cu-f", "h-cu-l"], lLag: ["h-lg-f", "h-lg-l"], lRio: ["h-tr-w", "h-tr-k", "h-tr-l", "h-tr-fl", "h-pt-p", "h-pt-c", "h-pt-i"], lBase: ["osm"]};
    vis(m, ["h-ca-f", "h-ca-l", "h-ar-k", "h-ar-l", "h-ar-fl"], false);
    Object.keys(G).forEach(function (id) { var el = $(id); if (!el) return; el.onchange = function () { vis(m, G[id], this.checked); if (id === "lRio") HMAP.vista(this.checked ? "caudal" : "avisos"); limpia(m); leyenda(); }; vis(m, G[id], el.checked); });
    HMAP.vista($("lRio").checked ? "caudal" : "avisos"); limpia(m);
    $("rgDias").max = Math.max(1, D.dias.length || 10);
    $("rgDias").oninput = function () { $("lblDias").textContent = this.value == 1 ? "Último día" : "Últimos " + this.value + " días"; m.getSource("focos").setData(puntosGeo(D.P, +this.value)); };
    [].forEach.call(document.querySelectorAll("input[name=fill]"), function (r) { r.onchange = function () { vis(m, ["mun-fill"], r.value === "avisos" && r.checked); vis(m, ["dep-fill"], r.value === "spi" && r.checked); leyenda(); }; });
  }
  function leyenda() {
    var f = (document.querySelector("input[name=fill]:checked") || {}).value, on = function (i) { return $(i) && $(i).checked; }, h = "", ring = function (c, bg, px) { return '<i style="width:' + (px || 12) + 'px;height:' + (px || 12) + 'px;border:2px solid ' + c + ';background:' + (bg || "transparent") + ';border-radius:50%;box-sizing:border-box"></i>'; };
    if (on("lHeat")) h += '<span><i style="background:linear-gradient(90deg,#feb24c,#f03b20,#7a0026)"></i>Densidad de focos de calor (detección satelital; no confirma un incendio)</span>';
    if (on("lComp")) h += '<span>' + ring(AMB, "rgba(255,176,46,.12)", 14) + 'Complejo: grupo de focos vecinos (tamaño = nº de focos)</span>';
    if (on("lSis")) h += '<span>' + ring("#d7263d", "rgba(215,38,61,.2)", 12) + ring("#f2a41b", "rgba(242,164,27,.2)", 12) + ring("#5b6cff", "rgba(91,108,255,.2)", 12) + 'Sismo: tamaño = magnitud · color = profundidad (rojo &lt; 70 km · ámbar · azul &gt; 300 km)</span>';
    if (on("lRio")) h += '<span><i style="height:4px;width:22px;border-radius:2px;background:linear-gradient(90deg,' + NCV.join(",") + ');vertical-align:2px"></i>Río monitoreado: tramo coloreado y punto de medición (verde normal · amarillo · naranja sobre P90 · rojo &gt; 150 %)</span>';
    if (on("lRed")) h += '<span><i style="height:3px;width:22px;border-radius:2px;background:#5fd0ff;vertical-align:3px"></i>Red de ríos (OpenStreetMap)</span>';
    if (on("lCue")) h += '<span><i style="border:1.5px solid #22b8cf;background:rgba(34,184,207,.2)"></i>Cuenca del Amazonas</span><span><i style="border:1.5px solid #8b8cff;background:rgba(139,140,255,.2)"></i>del Plata</span><span><i style="border:1.5px solid #e0a85c;background:rgba(224,168,92,.2)"></i>Altiplano (endorreica)</span>';
    if (on("lLag")) h += '<span><i style="border:1.5px dashed #46b2ff;background:rgba(70,178,255,.3)"></i>Lagos y salares: contorno de referencia, no la superficie de hoy</span>';
    if (on("lEv")) h += '<span><i style="transform:rotate(45deg) scale(.8);border:2px solid #9aa7bd;border-radius:2px;background:transparent;box-sizing:border-box"></i>Otro evento (color = tipo; ubicación aproximada)</span>';
    if (f === "avisos") h += ["#bfe5c9", "#f9dc6b", "#f7a15e", "#e5576a"].map(function (c, i) { return '<span><i style="background:' + c + '"></i>Aviso ' + S.NIVTXT[i].toLowerCase() + '</span>'; }).join("");
    if (f === "spi") h += SPICLS.map(function (c) { return '<span><i style="background:' + c[1] + '"></i>' + c[0] + '</span>'; }).join("");
    $("legMap").innerHTML = h || '<span>Sin capas de eventos activas: active alguna en «Capas».</span>';
  }
  /* ---------- MAPA EN VIVO (mapa-vivo.html): ¿dónde ocurre algo ahora? Ventana de tiempo, resumen y lista de lo último con ubicación ---------- */
  function vivo(m, evs, sis) {
    var H = 24, sel = $("mvWin"), NOM = {6: "6 horas", 24: "24 horas", 72: "3 días", 168: "7 días"};
    /* La lista y los puntos salen de los HECHOS del motor (un suceso, una fila; solo lo que es de la Sala), no de las notas sueltas.
       Orden: primero los fenómenos naturales, luego salud y luego el resto; dentro de cada grupo, por gravedad. */
    var NAT = {"hidrológica": 1, "meteorológica": 1, "climatológica": 1, "geológica": 1}, EXP = {}, listo = false;
    function grupo(x) { return NAT[x.cat] ? 0 : x.cat === "biológica" ? 1 : 2; }
    function cifras(p) { return [p.fal ? p.fal + (p.fal == 1 ? " fallecido" : " fallecidos") : "", p.her ? p.her + (p.her == 1 ? " herido" : " heridos") : "", p.fam ? p.fam.toLocaleString("es-BO") + " familias" : "", p.m > 1 ? p.m + " medios" : ""].filter(Boolean).join(" · "); }
    function dentro(f) { return f.properties.ts > Date.now() - H * 3600000; }
    function pinta() {
      var fe = evs.filter(dentro), fs = sis.filter(dentro), r = $("rgDias"), mx = fs.reduce(function (a, f) { return Math.max(a, +f.properties.mag || 0); }, 0);
      m.getSource("evs").setData({type: "FeatureCollection", features: fe});
      m.getSource("sis").setData({type: "FeatureCollection", features: fs});
      r.value = Math.min(H <= 24 ? 1 : H <= 72 ? 3 : 7, +r.max); if (r.oninput) r.oninput();   /* los focos de calor se registran por día: 6 h y 24 h = último día */
      var cp = (D.focos_complejos && D.focos_complejos.complejos) || [];
      $("mvK").innerHTML = kpi("Eventos en curso", fe.length, "últimas " + NOM[H], "#2a7fd1", "list") + kpi("Sismos", fs.length, mx ? "el mayor: M " + mx.toFixed(1) : "ninguno en esta ventana", "#d7263d", "pulse") +
        kpi("Complejos de focos de calor", cp.length, "grupos de detecciones vecinas (NASA FIRMS)", "#f26a1b", "fire") + kpi("Avisos del SENAMHI", (D.avisos || []).length, "vigentes, por municipio", "#c98a00", "shield");
      var L = fe.map(function (f) { var p = f.properties; return {t: p.t, l: p.l, ts: p.ts, ini: p.ini, id: p.id, cat: p.c, pr: p.pr, d: cifras(p), col: S.COLCAT[p.c] || "#9aa7bd", c: f.geometry.coordinates}; })
        .concat(fs.map(function (f) { var p = f.properties; return {t: "Sismo M " + (+p.mag).toFixed(1), l: p.l, ts: p.ts, id: p.id, cat: +p.mag >= 4 ? "geológica" : "sismo menor", pr: +p.mag * 10, d: "", col: "#d7263d", c: f.geometry.coordinates}; }))
        .sort(function (a, b) { return grupo(a) - grupo(b) || b.pr - a.pr || b.ts - a.ts; });
      $("mvN").textContent = !listo ? "Cargando…" : L.length ? L.length + " en esta ventana · primero los naturales, por gravedad" : "Ningún evento en esta ventana";
      $("mvLista").innerHTML = L.slice(0, 60).map(function (x) {
        return '<li><button type="button" class="mv-r" data-lon="' + x.c[0] + '" data-lat="' + x.c[1] + '" data-id="' + S.esc(x.id) + '"><i style="background:' + x.col + '"></i><span class="t">' + S.esc(x.t) + '</span>' + (x.d ? '<span class="d">' + x.d + '</span>' : "") + '<span class="s">' + S.esc(x.l) + (x.l ? " · " : "") + (S.viene(x.ini, x.ts) ? "desde el " + S.diaMes(x.ini) + " · última nota " : "") + X.ago(x.ts) + '</span></button></li>';
      }).join("") || '<li class="vacio">Pruebe una ventana más larga: 3 o 7 días.</li>';
    }
    sel.onclick = function (e) {
      var b = e.target.closest("[data-h]"); if (!b) return; H = +b.dataset.h;
      [].forEach.call(sel.querySelectorAll("[data-h]"), function (x) { x.classList.toggle("on", x === b); x.setAttribute("aria-pressed", x === b ? "true" : "false"); });
      pinta();
    };
    $("mvLista").onclick = function (e) {
      var b = e.target.closest(".mv-r"); if (!b) return;
      var c = [+b.dataset.lon, +b.dataset.lat];
      [].forEach.call($("mvLista").querySelectorAll(".mv-r.on"), function (x) { x.classList.remove("on"); }); b.classList.add("on");
      m.flyTo({center: c, zoom: Math.max(m.getZoom(), 8.5), essential: true});
      m._pop.setLngLat(c).setHTML("<b>" + b.querySelector(".t").innerHTML + "</b>" + b.querySelector(".s").innerHTML + "<br><a href='" + (EXP[b.dataset.id] ? "expediente.html?id=" + encodeURIComponent(EXP[b.dataset.id]) : fichaUrl(b.dataset.id)) + "'>Abrir informe →</a>").addTo(m);
    };
    pinta();
    var pide = function (n) { return fetch(n + "?t=" + Date.now(), {cache: "no-store"}).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }); };
    Promise.all([pide("hechos.json"), pide("expedientes_indice.json").catch(function () { return {}; })]).then(function (x) {
      EXP = x[1] || {}; listo = true;
      evs = (x[0].hechos || []).filter(function (h) { return h.la != null && h.lo != null; }).map(function (h) {
        return {type: "Feature", properties: {t: h.ti, c: h.t, id: h.id, l: h.lu || "", ts: h.tu || h.ts, ini: h.ts, pr: h.pr || 0, fal: h.fal || 0, her: h.her || 0, fam: h.fam || 0, m: h.m || 0}, geometry: {type: "Point", coordinates: [h.lo, h.la]}};
      });
      pinta();
    }).catch(function () { listo = true; evs = []; pinta(); $("mvN").textContent = "No se pudieron leer los hechos; recargue la página."; });
    evs = [];
  }
  /* ---------- INCENDIOS ---------- */
  function incendios() {
    if (!D.focos_puntos) { $("t-inc").innerHTML = '<div class="card vacio"><b>Aún no hay datos de focos de calor del módulo nuevo.</b><br>Se generan en la próxima actualización automática (cada 30 minutos). Si pasaron más de 2 horas, revise <a href="fuentes.html">Estado de las fuentes</a>.</div>'; return; }
    var P = D.P, dias = D.dias, pd = {}, dd = {}, mm = {}, tot = 0, frp = 0;
    dias.forEach(function (d) { pd[d] = {n: 0, f: 0}; });
    P.forEach(function (p) { if (!pd[p[3]]) return; pd[p[3]].n++; pd[p[3]].f += p[2] || 0; tot++; frp += p[2] || 0; var k = p[4] + "|" + p[3]; dd[k] = (dd[k] || 0) + 1; var mk = p[5] + " (" + p[4] + ")"; mm[mk] = (mm[mk] || 0) + 1; });
    var cp = ((D.focos_complejos && D.focos_complejos.complejos) || []), u = dias[dias.length - 1], pu = pd[u] || {n: 0, f: 0};
    $("kInc").innerHTML = kpi("Focos del último día", pu.n.toLocaleString("es-BO"), u || "", "#d7263d", "fire") + kpi("Focos en 10 días", tot.toLocaleString("es-BO"), "NASA FIRMS · VIIRS NOAA-21", "#f26a1b", "fire") + kpi("Potencia total (último día)", Math.round(pu.f).toLocaleString("es-BO") + " MW", "FRP: intensidad del fuego", "#c0392b", "pulse") + kpi("Complejos de incendio", cp.length, cp[0] ? "mayor: " + cp[0].municipio + " (" + cp[0].n + ")" : "", "#8d6e63", "map");
    var m = MAPS.inc = nuevoMapa("mapaInc", true); m.on("load", function () { m.addSource("dep", {type: "geojson", data: geoCopia(D.geoDep)}); m.addLayer({id: "dep-line", type: "line", source: "dep", layout: {"line-join": "round"}, paint: {"line-color": (document.documentElement.getAttribute("data-theme") === "dark" ? "#efeaff" : "#1d1440"), "line-width": 1.5, "line-opacity": .95}}); capaHeat(m, 3, true);
      var f = cp.map(function (c) { return {type: "Feature", properties: {n: c.n, lugar: c.municipio + ", " + c.departamento, frp: c.frp_mw, id: "complejo:" + c.id + ":" + c.departamento}, geometry: {type: "Point", coordinates: [c.lon, c.lat]}}; });
      m.addSource("comp", {type: "geojson", data: {type: "FeatureCollection", features: f}}); m.addLayer({id: "comp", type: "circle", source: "comp", paint: {"circle-radius": ["interpolate", ["linear"], ["get", "n"], 8, 7, 120, 20], "circle-color": "rgba(215,38,61,.12)", "circle-stroke-color": "#d7263d", "circle-stroke-width": 2.2}});
      popEv(m, "comp", function (p) { return "<b>Complejo de focos</b>" + S.esc(p.lugar) + "<br>" + p.n + " detecciones · " + p.frp + " MW<br><a href='" + fichaUrl(p.id) + "'>Abrir informe →</a>"; }); });
    $("listaComp").innerHTML = cp.length ? '<table>' + cp.slice(0, 25).map(function (c) { return '<tr><td><a href="' + fichaUrl("complejo:" + c.id + ":" + c.departamento) + '"><b>' + S.esc(c.municipio) + '</b></a><br><span class="nota">' + S.esc(c.departamento) + '</span></td><td style="text-align:right"><b>' + c.n + '</b> focos<br><span class="nota">' + Math.round(c.frp_mw) + ' MW</span></td></tr>'; }).join("") + '</table>' : '<p class="vacio">Sin complejos en el último día.</p>';
    X.chart("chIncDia", {tooltip: {trigger: "axis"}, legend: {top: 0}, grid: {left: 50, right: 50, top: 40, bottom: 30}, xAxis: {type: "category", data: dias.map(function (d) { return d.slice(5); })}, yAxis: [{type: "value", name: "Focos"}, {type: "value", name: "MW", splitLine: {show: false}}],
      series: [{name: "Focos", type: "bar", data: dias.map(function (d) { return pd[d].n; }), itemStyle: {color: "#f26a1b", borderRadius: [4, 4, 0, 0]}}, {name: "Potencia (MW)", type: "line", yAxisIndex: 1, smooth: true, symbolSize: 7, itemStyle: {color: "#7a0026"}, lineStyle: {width: 3}, data: dias.map(function (d) { return Math.round(pd[d].f); })}]});
    var dp = {}; P.forEach(function (p) { dp[p[4]] = (dp[p[4]] || 0) + 1; });
    X.chart("chIncDep", {tooltip: {trigger: "item", formatter: "{b}: {c} ({d}%)"}, series: [{type: "pie", roseType: "radius", radius: ["15%", "72%"], center: ["50%", "52%"], itemStyle: {borderRadius: 5, borderColor: X.css("--card"), borderWidth: 2}, label: {color: X.css("--ink")}, data: Object.keys(dp).sort(function (a, b) { return dp[b] - dp[a]; }).map(function (k) { return {name: k, value: dp[k]}; }), color: ["#c0392b", "#e67e22", "#f1c40f", "#8d6e63", "#2a7fd1", "#16a085", "#8e44ad", "#7f8c8d", "#d35400"]}]});
    var hd = [], hm = 1; S.DEPS.forEach(function (dep, y) { dias.forEach(function (d, x) { var v = dd[dep + "|" + d] || 0; hm = Math.max(hm, v); hd.push([x, y, v]); }); });
    X.chart("chIncHeat", {tooltip: {formatter: function (p) { return S.DEPS[p.value[1]] + " · " + dias[p.value[0]] + ": <b>" + p.value[2] + "</b> focos"; }}, grid: {left: 82, right: 14, top: 10, bottom: 60}, xAxis: {type: "category", data: dias.map(function (d) { return d.slice(5); }), splitArea: {show: true}}, yAxis: {type: "category", data: S.DEPS, inverse: true},
      visualMap: {min: 0, max: hm, orient: "horizontal", left: "center", bottom: 0, itemWidth: 12, itemHeight: 140, inRange: {color: ["#fff5e0", "#fdbf6f", "#f26a1b", "#bd0026", "#5a0019"]}, textStyle: {color: X.css("--mut")}}, series: [{type: "heatmap", data: hd, itemStyle: {borderColor: X.css("--card"), borderWidth: 2, borderRadius: 3}}]});
    var tm = Object.keys(mm).sort(function (a, b) { return mm[b] - mm[a]; }).slice(0, 12).reverse();
    X.chart("chIncMun", {tooltip: {trigger: "axis", axisPointer: {type: "shadow"}}, grid: {left: 150, right: 30, top: 10, bottom: 20}, xAxis: {type: "value"}, yAxis: {type: "category", data: tm, axisLabel: {width: 140, overflow: "truncate"}}, series: [{type: "bar", data: tm.map(function (k) { return mm[k]; }), itemStyle: {borderRadius: [0, 4, 4, 0], color: new echarts.graphic.LinearGradient(0, 0, 1, 0, [{offset: 0, color: "#fdbf6f"}, {offset: 1, color: "#bd0026"}])}, label: {show: true, position: "right", color: X.css("--ink")}}]});
    var pr = D.focos_propension;
    if (pr && pr.dias) {
      var ds = Object.keys(pr.dias).sort(), filas = {}; ds.forEach(function (d) { pr.dias[d].forEach(function (r) { var k = r.departamento + " · " + r.region; (filas[k] = filas[k] || {})[d] = r.propension; }); });
      var cc = function (t) { t = t || ""; return /muy/i.test(t) ? "#d7263d" : /poco/i.test(t) ? "#2e9e5b" : /propensa/i.test(t) ? "#f26a1b" : "#7a8aa3"; };
      $("propCap").innerHTML = 'Boletín del ' + S.esc(pr.boletin) + ' · <a target="_blank" rel="noopener" href="' + S.esc(pr.url) + '">abrir PDF oficial</a>. ' + S.esc((pr.aclaracion || "").slice(0, 200));
      $("propT").innerHTML = '<table><tr><th>Departamento · región</th>' + ds.map(function (d) { return '<th>' + d.slice(5) + '</th>'; }).join("") + '</tr>' + Object.keys(filas).map(function (k) { return '<tr><td><b>' + S.esc(k) + '</b></td>' + ds.map(function (d) { var t = filas[k][d]; return '<td>' + (t ? '<span class="badge" style="background:' + cc(t) + '">' + S.esc(t) + '</span>' : "—") + '</td>'; }).join("") + '</tr>'; }).join("") + '</table>';
    } else $("cProp").style.display = "none";
  }

  /* ---------- SEQUÍAS ---------- */
  var ESC = 3, DEPSEL = null;
  function sequia() {
    var sq = D.sq, deps = Object.keys(sq); if (!deps.length) { $("t-seq").innerHTML = '<div class="card vacio"><b>Aún no hay datos de sequía.</b><br>El índice SPI se calcula una vez al día en la actualización automática; aparecerá aquí tras el próximo ciclo. Si pasaron más de 2 horas, revise <a href="fuentes.html">Estado de las fuentes</a>.</div>'; return; }
    var um = D.sequia.ultimo_mes, peor = deps.slice().sort(function (a, b) { return (sq[a].spi3 == null ? 9 : sq[a].spi3) - (sq[b].spi3 == null ? 9 : sq[b].spi3); })[0], n1 = deps.filter(function (k) { return sq[k].spi3 != null && sq[k].spi3 <= -1; }).length, n2 = deps.filter(function (k) { return sq[k].spi12 != null && sq[k].spi12 <= -1; }).length;
    $("kSeq").innerHTML = kpi("Más seco (SPI-3)", peor, "SPI-3 = " + sq[peor].spi3 + " · " + sq[peor].clase3, spiColor(sq[peor].spi3), "sun") + kpi("Con déficit a 3 meses", n1 + " de " + deps.length, "SPI-3 ≤ −1", "#ef8a3b", "sun") + kpi("Con déficit a 12 meses", n2 + " de " + deps.length, "sequía de largo plazo", "#c0392b", "water") + kpi("Último mes analizado", um, "Referencia " + D.sequia.referencia, "#1d6fb8", "list");
    $("selSpi").innerHTML = '<span class="chips" style="display:inline-flex;margin-left:6px">' + [1, 3, 6, 12].map(function (k) { return '<button class="chip' + (k === ESC ? " on" : "") + '" data-e="' + k + '">SPI-' + k + '</button>'; }).join("") + '</span>';
    $("selDep").innerHTML = deps.map(function (k) { return '<option>' + k + '</option>'; }).join(""); DEPSEL = peor; $("selDep").value = peor;
    $("legSpi").innerHTML = SPICLS.map(function (c) { return '<span><i style="background:' + c[1] + '"></i>' + c[0] + '</span>'; }).join("");
    var m = MAPS.seq = nuevoMapa("mapaSeq", false);
    m.on("load", function () { m.addSource("dep", {type: "geojson", data: depSpi(ESC)}); m.addLayer({id: "dep-fill", type: "fill", source: "dep", paint: {"fill-color": ["step", ["coalesce", ["get", "spi"], 0]].concat(SPICOL), "fill-opacity": .9}}); m.addLayer({id: "dep-line", type: "line", source: "dep", paint: {"line-color": "#4b5a70", "line-width": 1.4}});
      m.on("click", "dep-fill", function (e) { var p = e.features[0].properties; $("selDep").value = p.n; DEPSEL = p.n; trazaSpi(); new maplibregl.Popup().setLngLat(e.lngLat).setHTML('<div class="pop"><b>' + S.esc(p.n) + '</b>SPI-' + ESC + ': ' + p.spi + '<br>' + S.esc(p.cl) + '</div>').addTo(m); }); m.on("mouseenter", "dep-fill", function () { m.getCanvas().style.cursor = "pointer"; }); m.on("mouseleave", "dep-fill", function () { m.getCanvas().style.cursor = ""; }); });
    $("selSpi").onclick = function (e) { var b = e.target.closest("[data-e]"); if (!b) return; ESC = +b.dataset.e; [].forEach.call($("selSpi").querySelectorAll(".chip"), function (c) { c.classList.toggle("on", c === b); }); if (m.getSource("dep")) m.getSource("dep").setData(depSpi(ESC)); };
    $("selDep").onchange = function () { DEPSEL = this.value; trazaSpi(); };
    var mes = mesesAtras(um, 24), hd = []; deps.forEach(function (d, y) { (sq[d].serie_spi1 || []).forEach(function (v) { var x = mes.indexOf(v[0]); if (x >= 0) hd.push([x, y, v[1]]); }); });
    X.chart("chSpiHeat", {tooltip: {formatter: function (p) { return deps[p.value[1]] + " · " + mes[p.value[0]] + ": SPI-1 <b>" + p.value[2] + "</b>"; }}, grid: {left: 84, right: 14, top: 10, bottom: 70}, xAxis: {type: "category", data: mes.map(function (k) { return k.slice(2); }), axisLabel: {interval: 2}}, yAxis: {type: "category", data: deps, inverse: true},
      visualMap: {type: "piecewise", orient: "horizontal", left: "center", bottom: 0, pieces: [{max: -2, color: "#c0392b", label: "≤−2"}, {min: -2, max: -1.5, color: "#ef8a3b", label: "−2…−1,5"}, {min: -1.5, max: -1, color: "#f7c873", label: "−1,5…−1"}, {min: -1, max: 1, color: "#eef1f5", label: "normal"}, {min: 1, max: 1.5, color: "#8fc0e8", label: "1…1,5"}, {min: 1.5, max: 2, color: "#3b82c4", label: "1,5…2"}, {min: 2, color: "#1d4e9c", label: "≥2"}], textStyle: {color: X.css("--mut")}, itemWidth: 14, itemHeight: 10},
      series: [{type: "heatmap", data: hd, itemStyle: {borderColor: X.css("--card"), borderWidth: 1.5, borderRadius: 3}}]});
    X.chart("chPre", {tooltip: {trigger: "axis", axisPointer: {type: "shadow"}}, legend: {top: 0}, grid: {left: 44, right: 12, top: 40, bottom: 60}, xAxis: {type: "category", data: deps, axisLabel: {rotate: 30}}, yAxis: {type: "value", name: "mm"},
      series: [{name: "Lluvia del mes", type: "bar", data: deps.map(function (d) { return {value: sq[d].precip_mes_mm, itemStyle: {color: sq[d].pct_normal != null && sq[d].pct_normal < 70 ? "#ef8a3b" : "#2a7fd1", borderRadius: [4, 4, 0, 0]}}; })}, {name: "Normal 1991–2020", type: "scatter", symbol: "diamond", symbolSize: 13, itemStyle: {color: "#0b3b6e"}, data: deps.map(function (d) { return sq[d].normal_mes_mm; })}]});
    $("tSeq").innerHTML = '<table><tr><th>Departamento</th><th>SPI-1</th><th>SPI-3</th><th>SPI-6</th><th>SPI-12</th><th>Lluvia mes</th><th>% de lo normal</th><th>Estado (SPI-3)</th></tr>' + deps.map(function (d) { var v = sq[d], c = function (x) { return '<td><span class="badge" style="background:' + spiColor(x) + ';color:' + (x != null && Math.abs(x) >= 1 ? "#fff" : "#222") + '">' + (x == null ? "—" : x) + '</span></td>'; }; return '<tr><td><b>' + d + '</b></td>' + c(v.spi1) + c(v.spi3) + c(v.spi6) + c(v.spi12) + '<td>' + v.precip_mes_mm + ' mm</td><td>' + v.pct_normal + ' %</td><td>' + S.esc(v.clase3 || "") + '</td></tr>'; }).join("") + '</table>';
    $("notaSeq").textContent = D.sequia.nota || ""; trazaSpi();
  }
  var chSpi = null;
  function trazaSpi() {
    var v = D.sq[DEPSEL]; if (!v) return; $("depSel").textContent = DEPSEL; var ser = v.serie_spi3 || [], mes = ser.map(function (r) { return r[0]; }), s = ser.map(function (r) { return r[1]; });
    var opt = {tooltip: {trigger: "axis", formatter: function (p) { p = p[0]; return p.axisValue + "<br>SPI-3: <b>" + p.value + "</b>"; }}, grid: {left: 40, right: 56, top: 14, bottom: 30}, xAxis: {type: "category", data: mes.map(function (k) { return k.slice(2); }), boundaryGap: false, axisLabel: {interval: 3}}, yAxis: {type: "value", min: -3.5, max: 3.5},
      visualMap: {show: false, dimension: 1, pieces: [{lte: -2, color: "#c0392b"}, {gt: -2, lte: -1.5, color: "#ef8a3b"}, {gt: -1.5, lte: -1, color: "#d9a400"}, {gt: -1, lt: 1, color: "#5b6b82"}, {gte: 1, lt: 1.5, color: "#5fa8dd"}, {gte: 1.5, color: "#1d4e9c"}]},
      series: [{type: "line", smooth: true, symbolSize: 5, lineStyle: {width: 3}, areaStyle: {opacity: .12}, data: s, markLine: {symbol: "none", silent: true, label: {formatter: "{b}", color: X.css("--mut"), position: "end"}, lineStyle: {type: "dashed", opacity: .7}, data: [{yAxis: -1, name: "Moderada", lineStyle: {color: "#d9a400"}}, {yAxis: -1.5, name: "Severa", lineStyle: {color: "#ef8a3b"}}, {yAxis: -2, name: "Extrema", lineStyle: {color: "#c0392b"}}, {yAxis: 0, lineStyle: {color: "#8896ab", type: "solid"}, label: {show: false}}]}}]};
    if (chSpi) chSpi.dispose(); chSpi = X.chart("chSpi", opt);
  }

  /* ---------- RÍOS ---------- */
  function rios() {
    if (!D.cau.length) { $("rios").innerHTML = '<div class="card vacio" style="grid-column:1/-1">Aún no hay datos de caudales (se calculan una vez al día).</div>'; return; }
    $("rios").innerHTML = D.cau.map(function (c, i) { var col = ["#2a9d8f", "#f5b700", "#f26a1b", "#d7263d"][Math.min(3, c.nivel || 0)]; return '<div class="card"><h2>' + X.ic("water", col) + S.esc(c.rio) + ' · ' + S.esc(c.nombre) + '</h2><div class="cap">' + S.esc(c.departamento) + ' · <span class="badge" style="background:' + col + ';color:' + (c.nivel === 1 ? "#222" : "#fff") + '">' + S.esc(c.estado) + '</span> · máx. 10 d: <b>' + Math.round(c.caudal_max_10d) + '</b> m³/s</div><div class="ch s" id="rio' + i + '"></div></div>'; }).join("");
    D.cau.forEach(function (c, i) { var ix = c.fechas.indexOf(c.hoy);
      X.chart("rio" + i, {tooltip: {trigger: "axis"}, legend: {top: 0, itemWidth: 14, textStyle: {fontSize: 11}}, grid: {left: 46, right: 10, top: 34, bottom: 24}, xAxis: {type: "category", data: c.fechas.map(function (f) { return f.slice(5); }), boundaryGap: false, axisLabel: {interval: 6}}, yAxis: {type: "value", name: "m³/s", scale: true},
        series: [{name: "Caudal", type: "line", smooth: true, symbol: "none", lineStyle: {width: 3, color: "#1d6fb8"}, areaStyle: {color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [{offset: 0, color: "rgba(29,111,184,.35)"}, {offset: 1, color: "rgba(29,111,184,0)"}])}, data: c.caudal_m3s, markLine: ix >= 0 ? {symbol: "none", silent: true, label: {formatter: "hoy", color: X.css("--mut")}, lineStyle: {color: "#8896ab", type: "dashed"}, data: [{xAxis: ix}]} : undefined},
          {name: "Normal (P50)", type: "line", symbol: "none", lineStyle: {type: "dashed", color: "#2a9d8f", width: 2}, data: c.p50}, {name: "Alto (P90)", type: "line", symbol: "none", lineStyle: {type: "dashed", color: "#d7263d", width: 2}, data: c.p90}]}); });
  }

  /* ---------- EVENTOS ---------- */
  var CATSEL = {};
  function eventos() {
    S.DEPS.forEach(function (d) { var o = document.createElement("option"); o.textContent = d; $("fDep").appendChild(o); });
    $("fCat").innerHTML = S.CAT.slice(0, 7).map(function (c) { CATSEL[c] = true; return '<button class="chip on" data-c="' + c + '"><span style="display:inline-block;width:9px;height:9px;border-radius:2px;background:' + S.COLCAT[c] + ';margin-right:6px"></span>' + c + '</button>'; }).join("");
    $("fCat").onclick = function (e) { var b = e.target.closest("[data-c]"); if (!b) return; CATSEL[b.dataset.c] = !CATSEL[b.dataset.c]; b.classList.toggle("on"); pintaEv(); };
    $("fDep").addEventListener("change", function () { llenaMun("fDep", "fMun", "Todos"); });
    ["fPer", "fDep", "fMun", "fOrg", "fConf", "fNiv"].forEach(function (i) { $(i).onchange = pintaEv; }); $("fQ").oninput = pintaEv; pintaEv();
    $("bCsv").onclick = function () { S.descargar("eventos_sala_bolivia.csv", S.csv(FIL), "text/csv"); };
    $("bJson").onclick = function () { S.descargar("eventos_sala_bolivia.json", JSON.stringify(FIL, null, 1), "application/json"); };
    $("bXls").onclick = function () { X.descargarXlsx("eventos_sala_bolivia.xlsx", X.filasXls(FIL), "Eventos"); };
  }
  var FIL = [];
  function pintaEv() {
    var per = +$("fPer").value, dep = $("fDep").value, mun = $("fMun").value, org = $("fOrg").value, cf = $("fConf").value, nv = +$("fNiv").value, q = $("fQ").value.toLowerCase().trim(), now = Date.now();
    FIL = D.ev.filter(function (e) {
      if (per < 400 && e.ts < now - per * DIA) return false; if (dep && (e.departamentos || []).indexOf(dep) < 0) return false;
      if (mun && !(evMun(e) === mun + " (" + dep + ")" || ((e.lugar || "") + " " + e.titulo).toLowerCase().indexOf(mun.toLowerCase()) >= 0)) return false;
      if (org === "of" && !e.oficial) return false; if (org === "prensa" && e.origen !== "prensa") return false; if (org === "modelo" && ["modelo", "foco", "sequia", "caudal", "gdacs", "usgs"].indexOf(e.origen) < 0) return false;
      if (cf === "Alta" && !(e.confianza && e.confianza.nivel === "Alta")) return false; if (cf === "Media" && !(e.confianza && e.confianza.nivel !== "Baja")) return false;
      if (nv >= 0 && !(e.nivel != null && e.nivel >= nv)) return false; if (CATSEL[e.categoria] === false) return false;
      if (q && (e.titulo + " " + (e.lugar || "") + " " + (e.detalle || "")).toLowerCase().indexOf(q) < 0) return false; return true;
    }).sort(function (a, b) { return b.ts - a.ts; });
    $("fN").textContent = FIL.length + " eventos" + (FIL.length > 300 ? " (se muestran los 300 más recientes; la descarga incluye todos)" : "");
    $("tEv").innerHTML = '<tr><th>Fecha</th><th>Tipo</th><th>Evento</th><th>Lugar</th><th>Nivel</th><th>Confianza</th><th>Fuente</th></tr>' + FIL.slice(0, 300).map(function (e) { return '<tr><td style="white-space:nowrap">' + S.fecha(e.ts) + '</td><td>' + X.catChip(e.categoria) + '</td><td><a href="' + fichaUrl(e.id) + '"><b>' + S.esc(e.titulo) + '</b></a>' + (e.subtipo || e.ficha_resumen ? '<div style="font-size:12px;opacity:.75;margin-top:2px">' + S.esc([e.subtipo, e.ficha_resumen, e.n_notas > 1 ? e.n_notas + ' notas' : "", ({verificado: "respaldo oficial verificado", respaldo_probable: "respaldo oficial probable"})[e.acto_oficial] || ""].filter(Boolean).join(" · ")) + '</div>' : "") + '</td><td>' + S.esc(e.lugar || (e.departamentos || []).join(", ")) + '</td><td>' + S.badgeNivel(e) + '</td><td>' + (X.confBadge(e) || "") + '</td><td>' + X.badgeOrigen(e) + '</td></tr>'; }).join("");
  }

  /* ---------- TRÁNSITO ---------- */
  var CONFCOL = SALA.TRI.color, TRF = [];
  function trLista() { return (D.transito && D.transito.hechos) || []; }
  function vict(h) { return (h.fallecidos || 0) + (h.heridos || 0); }
  function trCard(h) {
    var c = h.confianza || {}, cl = {Alta: "ba", Media: "bm", Baja: "bb"}[c.nivel] || "bb";
    var enl = (h.enlaces || []).map(function (e) { return '<li><a href="' + S.esc(S.urlOk(e.url)) + '" target="_blank" rel="noopener">' + S.esc(e.medio || "medio") + '</a> — ' + S.esc(e.titulo) + '</li>'; }).join("");
    return '<details style="border-bottom:1px solid var(--line);padding:9px 2px"><summary style="cursor:pointer;list-style:none"><div style="display:flex;gap:8px;justify-content:space-between;align-items:flex-start"><b style="font-size:13.5px">' + S.esc(h.titulo) + '</b><span class="badge ' + cl + '">' + "Confianza " + (c.nivel || "Baja").toLowerCase() + '</span></div>' +
      '<div class="nota" style="margin-top:3px">' + S.fecha(h.ts) + ' · ' + S.esc(h.lugar || h.departamento || "sin ubicar") + ' · ' + S.esc(h.tipo || "") + ' · ' + h.n_medios + ' medio(s)' + (vict(h) ? ' · <b>' + h.fallecidos + ' fallecidos, ' + h.heridos + ' heridos</b>' : '') + '</div></summary>' +
      '<div class="nota" style="margin:8px 0 4px">' + S.esc(c.razon || "") + '</div><ul style="margin:4px 0 4px 18px;font-size:12.5px">' + enl + '</ul></details>';
  }
  function transito() {
    var T = trLista(), now = Date.now(), r = (D.transito && D.transito.resumen) || {};
    var t30 = T.filter(function (h) { return h.ts > now - 30 * DIA; });
    $("kTra").innerHTML = kpi("Hechos en 24 h", r.hechos_24h || 0, "prensa boliviana, preliminar", "#d7263d", "shield") + kpi("Hechos en 7 días", r.hechos_7d || 0, (r.alta_7d || 0) + " con confianza alta", "#f26a1b", "list") +
      kpi("Fallecidos (7 días)", r.fallecidos_7d || 0, "máximo reportado por hecho", "#8d6e63", "pulse") + kpi("Heridos (7 días)", r.heridos_7d || 0, "máximo reportado por hecho", "#1d6fb8", "pulse");
    $("listaTra").innerHTML = T.length ? T.slice(0, 40).map(trCard).join("") : '<p class="nota">Sin hechos de tránsito registrados todavía.</p>';
    var m = MAPS.tra = nuevoMapa("mapaTra", true);
    m.on("load", function () {
      m.addSource("dep", {type: "geojson", data: geoCopia(D.geoDep)}); m.addLayer({id: "dep-line", type: "line", source: "dep", layout: {"line-join": "round"}, paint: {"line-color": (document.documentElement.getAttribute("data-theme") === "dark" ? "#efeaff" : "#1d1440"), "line-width": 1.5, "line-opacity": .95}});
      var f = T.filter(function (h) { return h.lat != null; }).map(function (h) { return {type: "Feature", properties: {t: h.titulo, l: h.lugar, v: vict(h), c: h.confianza.nivel, n: h.n_medios, f: S.fecha(h.ts)}, geometry: {type: "Point", coordinates: [h.lon, h.lat]}}; });
      m.addSource("tra", {type: "geojson", data: {type: "FeatureCollection", features: f}});
      m.addLayer({id: "traHeat", type: "heatmap", source: "tra", maxzoom: 7, paint: {"heatmap-weight": ["interpolate", ["linear"], ["get", "v"], 0, .4, 10, 1], "heatmap-radius": 28, "heatmap-opacity": .55, "heatmap-color": ["interpolate", ["linear"], ["heatmap-density"], 0, "rgba(255,255,255,0)", .3, "#fdd49e", .6, "#fc8d59", 1, "#b30000"]}});
      m.addLayer({id: "traPt", type: "circle", source: "tra", paint: {"circle-radius": ["interpolate", ["linear"], ["get", "v"], 0, 6, 10, 12, 30, 20], "circle-color": ["match", ["get", "c"], "Alta", CONFCOL.Alta, "Media", CONFCOL.Media, CONFCOL.Baja], "circle-opacity": .9, "circle-stroke-color": "#fff", "circle-stroke-width": 1.5}});
      popEv(m, "traPt", function (p) { return "<b>" + S.esc(p.t) + "</b>" + S.esc(p.l) + "<br>" + p.f + " · " + p.n + " medio(s) · confianza " + p.c.toLowerCase() + (p.v ? "<br>" + p.v + " víctimas reportadas" : ""); });
    });
    var dias = []; for (var i = 29; i >= 0; i--) dias.push(S.diaKey(now - i * DIA)), 0;
    var nd = {}, vd = {}; dias.forEach(function (d) { nd[d] = 0; vd[d] = 0; });
    t30.forEach(function (h) { var k = S.diaKey(h.ts); if (k in nd) { nd[k]++; vd[k] += vict(h); } });
    X.chart("chTraDia", {tooltip: {trigger: "axis"}, legend: {top: 0}, grid: {left: 40, right: 40, top: 40, bottom: 30}, xAxis: {type: "category", data: dias.map(function (d) { return d.slice(5); })}, yAxis: [{type: "value", minInterval: 1}, {type: "value", minInterval: 1}],
      series: [{name: "Hechos", type: "bar", data: dias.map(function (d) { return nd[d]; }), itemStyle: {color: "#d7263d", borderRadius: [4, 4, 0, 0]}}, {name: "Víctimas", type: "line", yAxisIndex: 1, smooth: true, data: dias.map(function (d) { return vd[d]; }), itemStyle: {color: "#1d6fb8"}}]});
    var dp = {}; S.DEPS.forEach(function (d) { dp[d] = [0, 0]; }); t30.forEach(function (h) { if (dp[h.departamento]) { dp[h.departamento][0] += h.fallecidos; dp[h.departamento][1] += h.heridos; } });
    var ds = S.DEPS.slice().sort(function (a, b) { return (dp[a][0] + dp[a][1]) - (dp[b][0] + dp[b][1]); });
    X.chart("chTraDep", {tooltip: {trigger: "axis", axisPointer: {type: "shadow"}}, legend: {top: 0}, grid: {left: 90, right: 20, top: 36, bottom: 20}, xAxis: {type: "value", minInterval: 1}, yAxis: {type: "category", data: ds},
      series: [{name: "Fallecidos", type: "bar", stack: "v", data: ds.map(function (d) { return dp[d][0]; }), itemStyle: {color: "#7a1f2b"}}, {name: "Heridos", type: "bar", stack: "v", data: ds.map(function (d) { return dp[d][1]; }), itemStyle: {color: "#f26a1b"}}]});
    function cuenta(k) { var o = {}; t30.forEach(function (h) { var v = h[k] || "No precisado"; o[v] = (o[v] || 0) + 1; }); return Object.keys(o).map(function (n) { return {name: n, value: o[n]}; }); }
    X.chart("chTraTipo", {tooltip: {trigger: "item"}, legend: {show: false}, series: [{type: "pie", roseType: "radius", radius: ["18%", "70%"], itemStyle: {borderRadius: 5, borderColor: "#fff", borderWidth: 2}, label: {formatter: "{b}\n{c}"}, data: cuenta("tipo")}]});
    X.chart("chTraVeh", {tooltip: {}, series: [{type: "treemap", roam: false, nodeClick: false, breadcrumb: {show: false}, label: {formatter: "{b}\n{c}"}, data: cuenta("vehiculo")}]});
    var cf = {Alta: 0, Media: 0, Baja: 0}; t30.forEach(function (h) { cf[h.confianza.nivel]++; });
    X.chart("chTraConf", {tooltip: {trigger: "item"}, legend: {show: false}, series: [{type: "pie", radius: ["45%", "72%"], label: {formatter: "{b}: {c}"}, data: ["Alta", "Media", "Baja"].map(function (k) { return {name: k, value: cf[k], itemStyle: {color: CONFCOL[k]}}; })}]});
    S.DEPS.forEach(function (d) { var o = document.createElement("option"); o.textContent = d; $("tDep").appendChild(o); });
    ["tPer", "tDep", "tConf"].forEach(function (i) { $(i).onchange = pintaTra; }); pintaTra();
    $("tCsv").onclick = function () { S.descargar("transito_sala_bolivia.csv", "﻿" + [["fecha", "titulo", "tipo", "vehiculo", "departamento", "lugar", "lat", "lon", "fallecidos", "heridos", "confianza", "medios", "notas"].join(",")].concat(TRF.map(function (h) { return [S.fecha(h.ts), h.titulo, h.tipo, h.vehiculo, h.departamento, h.lugar, h.lat == null ? "" : h.lat, h.lon == null ? "" : h.lon, h.fallecidos, h.heridos, h.confianza.nivel, h.medios.join("; "), h.n_notas].map(function (v) { v = String(v == null ? "" : v); return '"' + v.replace(/"/g, '""') + '"'; }).join(","); })).join("\n"), "text/csv"); };
    $("tJson").onclick = function () { S.descargar("transito_sala_bolivia.json", JSON.stringify(TRF, null, 1), "application/json"); };
    $("tXls").onclick = function () { X.descargarXlsx("transito_sala_bolivia.xlsx", TRF.map(function (h) { return {"Fecha (La Paz)": S.fecha(h.ts), Título: h.titulo, Tipo: h.tipo, Vehículo: h.vehiculo, Departamento: h.departamento, Lugar: h.lugar, Latitud: h.lat, Longitud: h.lon, Fallecidos: h.fallecidos, Heridos: h.heridos, Confianza: h.confianza.nivel, Medios: h.medios.join("; "), Notas: h.n_notas, Enlaces: h.enlaces.map(function (e) { return e.url; }).join(" | ")}; }), "Tránsito"); };
  }
  function pintaTra() {
    var per = +$("tPer").value, dep = $("tDep").value, cf = $("tConf").value, now = Date.now();
    TRF = trLista().filter(function (h) { return (per >= 400 || h.ts > now - per * DIA) && (!dep || h.departamento === dep) && (!cf || h.confianza.nivel === "Alta" || (cf === "Media" && h.confianza.nivel === "Media")); });
    $("tN").textContent = TRF.length + " hechos";
    $("tTra").innerHTML = '<tr><th>Fecha</th><th>Hecho</th><th>Lugar</th><th>Tipo</th><th>Vehículo</th><th>Fallec.</th><th>Heridos</th><th>Confianza</th><th>Medios</th></tr>' + TRF.map(function (h) { var cl = {Alta: "ba", Media: "bm", Baja: "bb"}[h.confianza.nivel]; return '<tr><td style="white-space:nowrap">' + S.fecha(h.ts) + '</td><td><b>' + S.esc(h.titulo) + '</b></td><td>' + S.esc(h.lugar || h.departamento) + '</td><td>' + S.esc(h.tipo) + '</td><td>' + S.esc(h.vehiculo) + '</td><td>' + h.fallecidos + '</td><td>' + h.heridos + '</td><td><span class="badge ' + cl + '">' + h.confianza.nivel + '</span></td><td title="' + S.esc(h.medios.join(", ")) + '">' + h.n_medios + '</td></tr>'; }).join("");
  }

  /* ---------- REPORTES PDF ---------- */
  var TIPOREP = {alerta: "Alerta inmediata", diario: "Reporte diario", semanal: "Reporte semanal", mensual: "Reporte mensual", solicitud: "Por solicitud", hecho: "Informe de un hecho", sismos: "Sismo", brote: "Brote / OPS-OMS", evento: "Evento", otro: "Otros"}, REPSEL = "";
  function limpiaTit(t) { return String(t || "").replace(/:[a-z_]+:/g, "").replace(/<!channel>/g, "").replace(/\s+/g, " ").trim(); }
  function reportes() {
    S.cargar("reportes/lista.json").then(function (L) {
      function clave(x) { var m = /^(\d\d)\/(\d\d) (\d\d:\d\d)/.exec(x.titulo || ""); if (m) return new Date().getFullYear() + "-" + m[2] + "-" + m[1] + "T" + m[3]; var f = x.fecha || ""; return f.length === 10 ? f + "T07:00" : f; }
      L.sort(function (a, b) { return clave(b).localeCompare(clave(a)); });
      var G = {prog: ["Programados", ["diario", "semanal", "mensual", "anual"]], alerta: ["Alertas inmediatas", ["alerta"]], pedido: ["A pedido", ["solicitud", "hecho", "brote", "evento", "sismos", "otro"]]}, SEL = REPSEL && G[REPSEL] ? REPSEL : "prog";
      function n(g) { return L.filter(function (x) { return G[g][1].indexOf(x.tipo) >= 0; }).length; }
      function fila(x) { return '<a class="rep-i" href="reportes/' + S.esc(x.archivo) + '" target="_blank" rel="noopener">' + X.ic("doc") + '<span class="rep-f">' + S.esc((clave(x) || "").replace("T", " ").slice(0, 16)) + '</span><span class="rep-t">' + S.esc(limpiaTit(x.titulo)) + '</span></a>'; }
      function col(titulo, tipo, vacio, nota) {
        var Q = L.filter(function (x) { return x.tipo === tipo; });
        return '<div class="card rep-c"><h2>' + titulo + ' <small>' + Q.length + '</small></h2><div class="cap">' + nota + '</div>' + (Q.length ? Q.slice(0, 10).map(fila).join("") + (Q.length > 10 ? '<div class="nota" style="margin-top:6px">Más antiguos: <a href="reportes/index.html" target="_blank" rel="noopener">índice completo</a></div>' : "") : '<p class="vacio">' + vacio + '</p>') + '</div>';
      }
      function pinta() {
        $("rChips").innerHTML = Object.keys(G).map(function (k) { return '<button class="chip' + (k === SEL ? " on" : "") + '" data-r="' + k + '">' + G[k][0] + ' (' + (k === "prog" ? n(k) : n(k)) + ')</button>'; }).join("");
        if (SEL === "prog") $("repOut").innerHTML = '<div class="grid g2">' + col("Diarios", "diario", "Aún no hay.", "Se generan cada día a las 07:00.") + col("Semanales", "semanal", "Aún no hay.", "Consolidado de la semana.") + col("Mensuales", "mensual", "Aún no hay.", "Consolidado del mes.") + col("Anuales", "anual", "Aún no se genera ningún informe anual. Está previsto publicarlo al cierre del año.", "Consolidado del año.") + '</div>';
        else { var F = L.filter(function (x) { return G[SEL][1].indexOf(x.tipo) >= 0; }); $("repOut").innerHTML = '<div class="card"><div class="nota" style="margin-bottom:6px">' + F.length + ' boletines (los más recientes primero)</div>' + F.slice(0, 200).map(fila).join("") + '</div>'; }
      }
      $("rChips").onclick = function (e) { var b = e.target.closest("[data-r]"); if (!b) return; SEL = REPSEL = b.dataset.r; pinta(); };
      pinta();
    }).catch(function () { $("repOut").innerHTML = '<p class="vacio">Aún no hay reportes generados.</p>'; });
  }

  /* ---------- DATOS ---------- */
  function datosTab() {
    var A = [["Todos los eventos (base unificada)", "Sismos, avisos SENAMHI, focos, sequía, ríos, brotes y prensa, con nivel de confianza.", [["CSV", "datos/eventos_unificados.csv"], ["JSON", "eventos_unificados.json"]]],
      ["Hechos de tránsito y accidentes", "Un registro por accidente, con medios, cifras y confianza.", [["CSV", "datos/transito_hechos.csv"], ["JSON", "transito.json"]]],
      ["Libro Excel completo", "Varias hojas: eventos, hechos, sismos, focos y metadatos.", [["Excel", "datos/datos_bolivia.xlsx"]]],
      ["Mapa de hechos (GIS)", "Capa para QGIS / ArcGIS / Google Earth.", [["GeoJSON", "datos/hechos.geojson"]]],
      ["Hechos de prensa agrupados", "Notas del mismo hecho unidas (cifras = máximo reportado).", [["CSV", "datos/hechos_agrupados.csv"], ["JSON", "datos/hechos_agrupados.json"]]],
      ["Histórico de eventos", "Registro acumulado para análisis de series de tiempo.", [["CSV", "datos/historico_eventos.csv"]]],
      ["Sismos (San Calixto)", "Historial de sismos registrados en Bolivia.", [["CSV", "datos/sismos_historico.csv"]]],
      ["Focos de calor por día", "Detecciones satelitales NASA FIRMS por día.", [["CSV", "datos/focos_detectados_diario.csv"]]],
      ["Diccionario de datos y metadatos", "Qué significa cada columna, fuentes y advertencias.", [["Diccionario CSV", "datos/diccionario_datos.csv"], ["Metadatos", "datos/metadatos.json"]]]];
    $("gDat").innerHTML = A.map(function (a) { return '<div class="card"><h2>' + S.esc(a[0]) + '</h2><div class="cap">' + S.esc(a[1]) + '</div><div style="display:flex;gap:8px;flex-wrap:wrap">' + a[2].map(function (f) { return '<a class="btn" href="' + f[1] + '" download>' + X.ic("dl") + f[0] + '</a>'; }).join("") + '</div></div>'; }).join("");
  }
  function pie() {
    var t = D.eventos_unificados && D.eventos_unificados.generado; $("foot").innerHTML = '<span><i class="dot"></i> Base de datos conectada' + (t ? " · actualizada " + X.ago(t) : "") + '</span><span>' + (D.ev || []).length + ' registros en la base · ' + trLista().length + ' hechos de tránsito</span>';
  }

  function graficosExtra(ev, now) {
    var util = ev.filter(function (e) { return e.origen !== "modelo" && e.origen !== "foco"; }), k;
    var cal = {}; util.forEach(function (e) { if (e.ts > now - 120 * DIA) { k = S.diaKey(e.ts); cal[k] = (cal[k] || 0) + 1; } });
    var cd = Object.keys(cal).map(function (x) { return [x, cal[x]]; }), mx = Math.max.apply(null, [1].concat(cd.map(function (x) { return x[1]; })));
    X.chart("chCal", {tooltip: {formatter: function (p) { return p.value[0] + ": <b>" + p.value[1] + "</b> eventos"; }}, visualMap: {min: 0, max: mx, show: false, inRange: {color: [X.css("--soft"), "#1d6fb8", "#d7263d"]}}, calendar: {range: [S.diaKey(now - 120 * DIA), S.diaKey(now)], cellSize: ["auto", 16], top: 28, left: 30, right: 10, itemStyle: {borderWidth: 2, borderColor: X.css("--card"), color: X.css("--soft")}, splitLine: {show: false}, dayLabel: {color: X.css("--mut"), firstDay: 1, nameMap: ["D", "L", "M", "M", "J", "V", "S"]}, monthLabel: {color: X.css("--mut"), nameMap: ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]}, yearLabel: {show: false}}, series: [{type: "heatmap", coordinateSystem: "calendar", data: cd}]});
    var mm = {}; util.filter(function (e) { return e.origen === "prensa" && e.ts > now - 30 * DIA; }).forEach(function (e) { (e.medios && e.medios.length ? e.medios : [e.fuente]).forEach(function (m) { if (m) { m = m.replace(/ - .*/, ""); mm[m] = (mm[m] || 0) + 1; } }); });
    var mk = Object.keys(mm).sort(function (a, b) { return mm[a] - mm[b]; }).slice(-10);
    X.chart("chMed", {tooltip: {trigger: "axis", axisPointer: {type: "shadow"}}, grid: {left: 120, right: 24, top: 8, bottom: 18}, xAxis: {type: "value", minInterval: 1}, yAxis: {type: "category", data: mk, axisLabel: {width: 110, overflow: "truncate"}}, series: [{type: "bar", data: mk.map(function (m) { return mm[m]; }), itemStyle: {color: "#0aa3a3", borderRadius: [0, 5, 5, 0]}, label: {show: true, position: "right"}}]});
    var mu = {}; util.forEach(function (e) { if (e.ts > now - 30 * DIA && e.lat != null) { var q = munDe(e.lat, e.lon); if (q) { var n = q.n + " · " + q.d; mu[n] = (mu[n] || 0) + 1; } } });
    var uk = Object.keys(mu).sort(function (a, b) { return mu[a] - mu[b]; }).slice(-10);
    X.chart("chMun", {tooltip: {trigger: "axis", axisPointer: {type: "shadow"}}, grid: {left: 200, right: 30, top: 8, bottom: 18}, xAxis: {type: "value", minInterval: 1}, yAxis: {type: "category", data: uk.length ? uk : ["Sin eventos ubicados"], axisLabel: {width: 190, overflow: "truncate"}}, series: [{type: "bar", data: uk.map(function (m) { return mu[m]; }), itemStyle: {color: "#ef6c00", borderRadius: [0, 5, 5, 0]}, label: {show: true, position: "right"}}]});
    var hij = {}; util.forEach(function (e) { if (e.ts > now - 30 * DIA) { var o = S.ORIGEN[e.origen] || e.origen; hij[e.categoria] = hij[e.categoria] || {}; hij[e.categoria][o] = (hij[e.categoria][o] || 0) + 1; } });
    X.chart("chSun", {tooltip: {trigger: "item"}, series: [{type: "sunburst", radius: ["14%", "92%"], sort: null, itemStyle: {borderColor: X.css("--card"), borderWidth: 2, borderRadius: 4}, label: {rotate: "radial", fontSize: 10, minAngle: 8},
      data: Object.keys(hij).map(function (c) { return {name: c, itemStyle: {color: S.COLCAT[c]}, children: Object.keys(hij[c]).map(function (o) { return {name: o.replace(/ \(.*\)/, ""), value: hij[c][o]}; })}; })}]});
  }

  /* ---------- MUNICIPIOS (punto en polígono) ---------- */
  var MUNIDX = null;
  function munIdx() {
    if (MUNIDX) return MUNIDX;
    MUNIDX = ((D.geoMun && D.geoMun.features) || []).map(function (f) {
      var g = f.geometry, polys = g.type === "Polygon" ? [g.coordinates] : g.coordinates, b = [180, 90, -180, -90];
      polys.forEach(function (p) { p[0].forEach(function (c) { b[0] = Math.min(b[0], c[0]); b[1] = Math.min(b[1], c[1]); b[2] = Math.max(b[2], c[0]); b[3] = Math.max(b[3], c[1]); }); });
      return {n: f.properties.n, d: f.properties.d, b: b, p: polys};
    });
    return MUNIDX;
  }
  function enAnillo(x, y, r) { var d = false; for (var i = 0, j = r.length - 1; i < r.length; j = i++) { var xi = r[i][0], yi = r[i][1], xj = r[j][0], yj = r[j][1]; if (((yi > y) !== (yj > y)) && (x < (xj - xi) * (y - yi) / (yj - yi) + xi)) d = !d; } return d; }
  function munDe(lat, lon) {
    var I = munIdx();
    for (var k = 0; k < I.length; k++) {
      var m = I[k]; if (lon < m.b[0] || lon > m.b[2] || lat < m.b[1] || lat > m.b[3]) continue;
      for (var q = 0; q < m.p.length; q++) { var p = m.p[q]; if (enAnillo(lon, lat, p[0]) && !p.slice(1).some(function (h) { return enAnillo(lon, lat, h); })) return m; }
    }
    return null;
  }
  var EMC = {};
  function evMun(e) { if (EMC[e.id] === undefined) { var m = e.lat != null ? munDe(e.lat, e.lon) : null; EMC[e.id] = m ? m.n + " (" + m.d + ")" : ""; } return EMC[e.id]; }
  function munDeDep(dep) { return munIdx().filter(function (m) { return m.d === dep; }).map(function (m) { return m.n; }).sort(function (a, b) { return a.localeCompare(b, "es"); }); }
  function llenaMun(selDep, selMun, todos) {
    var dep = $(selDep).value, s = $(selMun); s.innerHTML = '<option value="">' + (todos || "Todos los municipios") + '</option>';
    if (!dep) { s.disabled = true; return; }
    munDeDep(dep).forEach(function (n) { var o = document.createElement("option"); o.textContent = n; s.appendChild(o); }); s.disabled = false;
  }
  function boxTerr(dep, mun) {
    var b = [180, 90, -180, -90];
    munIdx().forEach(function (m) { if (m.d === dep && (!mun || m.n === mun)) { b[0] = Math.min(b[0], m.b[0]); b[1] = Math.min(b[1], m.b[1]); b[2] = Math.max(b[2], m.b[2]); b[3] = Math.max(b[3], m.b[3]); } });
    return b[0] > b[2] ? null : b;
  }
  function irTerritorio(dep, mun) {
    var m = MAPS.gen; if (!m) return;
    if (m.getLayer("mun-sel")) { var f = dep ? (mun ? ["all", ["==", ["get", "d"], dep], ["==", ["get", "n"], mun]] : ["==", ["get", "d"], dep]) : ["==", ["get", "n"], "__ninguno__"]; m.setFilter("mun-sel", f); m.setFilter("mun-sel-l", f); }
    if (!dep) { m.fitBounds([[-69.9, -23.1], [-57.2, -9.4]], {padding: 10}); $("munPanel").style.display = "none"; return; }
    var b = boxTerr(dep, mun); if (b) m.fitBounds([[b[0], b[1]], [b[2], b[3]]], {padding: 40, maxZoom: mun ? 10 : 7.5});
    panelTerr(dep, mun);
  }
  function panelTerr(dep, mun) {
    var now = Date.now(), nom = mun ? mun + " (" + dep + ")" : "Departamento de " + dep, clave = mun ? nom : null;
    var d3 = D.dias.slice(-3), f3 = 0, f10 = 0; D.P.forEach(function (p) { if (p[4] === dep && (!mun || p[5] === mun)) { f10++; if (d3.indexOf(p[3]) >= 0) f3++; } });
    var av = D.avisos.filter(function (a) { return mun ? (a.municipios || []).indexOf(clave) >= 0 : (a.departamentos || []).indexOf(dep) >= 0; });
    var evs = D.ev.filter(function (e) {
      if (e.origen === "modelo" || e.origen === "foco" || e.ts < now - 30 * DIA) return false;
      if (mun) return evMun(e) === clave || ((e.lugar || "") + " " + e.titulo).toLowerCase().indexOf(mun.toLowerCase()) >= 0;
      return (e.departamentos || []).indexOf(dep) >= 0;
    }).sort(function (a, b) { return b.ts - a.ts; });
    var sq = D.sq[dep], spi = sq && sq.spi3 != null ? sq.spi3 : null;
    var h = '<div class="card" style="border-top:4px solid var(--brand2)"><h2>' + X.ic("map") + S.esc(nom) + '</h2><div class="grid g4" style="margin:10px 0">' +
      '<div class="mini"><b>' + f3 + '</b><span>focos de calor (3 días)</span></div><div class="mini"><b>' + f10 + '</b><span>focos (' + D.dias.length + ' días)</span></div>' +
      '<div class="mini"><b>' + av.length + '</b><span>avisos SENAMHI vigentes</span></div><div class="mini"><b>' + (mun ? "—" : (spi == null ? "—" : spi.toFixed(2))) + '</b><span>' + (mun ? "sequía: ver departamento" : "sequía SPI-3") + '</span></div></div>';
    h += '<div class="mb-g" style="margin:6px 0"><a class="btn p s" href="' + (mun ? 'municipio.html?d=' + encodeURIComponent(dep) + '&m=' + encodeURIComponent(mun) : 'departamento.html?d=' + encodeURIComponent(dep)) + '">Ver perfil de riesgo ' + (mun ? 'del municipio' : 'del departamento') + ' →</a></div>';
    h += '<div class="cap"><b>' + evs.length + ' evento(s)</b> registrados en 30 días' + (mun ? " (ubicados por coordenadas o por el texto de la nota)" : "") + '</div>';
    h += evs.slice(0, 12).map(function (e) { return '<a class="alert" href="' + fichaUrl(e.id) + '" style="--c:' + (S.COLCAT[e.categoria] || "#999") + ';color:inherit;text-decoration:none"><div style="flex:1"><div class="t">' + S.esc(e.titulo) + '</div><div class="m">' + S.fecha(e.ts) + ' · ' + S.esc(e.categoria) + ' · ' + S.esc(S.ORIGEN[e.origen] || e.origen) + '</div></div>' + X.confBadge(e) + '</a>'; }).join("") || '<p class="nota">Sin eventos registrados en este territorio en los últimos 30 días.</p>';
    $("munPanel").innerHTML = h + '</div>'; $("munPanel").style.display = "";
  }
  function controlesTerr() {
    S.DEPS.forEach(function (d) { var o = document.createElement("option"); o.textContent = d; $("mDep").appendChild(o); });
    $("mDep").onchange = function () { llenaMun("mDep", "mMun"); irTerritorio(this.value, ""); };
    $("mMun").onchange = function () { irTerritorio($("mDep").value, this.value); };
  }
  function capasMun(m) {
    m.addLayer({id: "mun-hit", type: "fill", source: "mun", paint: {"fill-color": "#000", "fill-opacity": 0.001}});
    m.addLayer({id: "mun-line", type: "line", source: "mun", paint: {"line-color": (document.documentElement.getAttribute("data-theme") === "dark" ? "#c4b8f0" : "#3b2d6b"), "line-width": ["interpolate", ["linear"], ["zoom"], 3, .55, 7, .8, 11, 1.2], "line-opacity": ["interpolate", ["linear"], ["zoom"], 3, .5, 7, .75, 11, .9]}});
    m.addLayer({id: "mun-sel", type: "fill", source: "mun", filter: ["==", ["get", "n"], "__ninguno__"], paint: {"fill-color": "#1d6fb8", "fill-opacity": 0.16}});
    m.addLayer({id: "mun-sel-l", type: "line", source: "mun", filter: ["==", ["get", "n"], "__ninguno__"], paint: {"line-color": "#0b3b6e", "line-width": 2.4}});
    var pop = new maplibregl.Popup({closeButton: false, closeOnClick: false, offset: 8});
    m.on("mousemove", "mun-hit", function (e) { var ls = (m._evl || []).filter(function (l) { return m.getLayer(l) && m.getLayoutProperty(l, "visibility") !== "none"; }); if (ls.length && m.queryRenderedFeatures(e.point, {layers: ls}).length) { pop.remove(); return; } var p = e.features[0].properties; m.getCanvas().style.cursor = "pointer"; pop.setLngLat(e.lngLat).setHTML('<div class="pop"><b style="margin:0">' + S.esc(p.n) + '</b>' + S.esc(p.d) + ' · clic para ver detalle</div>').addTo(m); });
    m.on("mouseleave", "mun-hit", function () { m.getCanvas().style.cursor = ""; pop.remove(); });
    m.on("click", "mun-hit", function (e) {
      var capas = (m._evl || ["comp", "sis", "evs", "focoPt"]).filter(function (c) { return m.getLayer(c) && m.getLayoutProperty(c, "visibility") !== "none"; });
      if (capas.length && m.queryRenderedFeatures(e.point, {layers: capas}).length) return;
      var p = e.features[0].properties; $("mDep").value = p.d; llenaMun("mDep", "mMun"); $("mMun").value = p.n; irTerritorio(p.d, p.n);
    });
  }

  /* ---------- TIPOS DE EVENTO (Resumen) ---------- */
  var TIPDEF = {
    "geológica": {n: "Geológica", ej: "Sismos, deslizamientos, actividad volcánica", fu: "San Calixto · USGS · prensa", ic: "mount"},
    "meteorológica": {n: "Meteorológica", ej: "Tormentas, granizo, heladas, vientos, olas de calor o frío", fu: "SENAMHI · modelo Open-Meteo · prensa", ic: "sun"},
    "hidrológica": {n: "Hidrológica", ej: "Inundaciones, desbordes, crecidas, riadas", fu: "SENAMHI · GloFAS · prensa", ic: "water"},
    "climatológica": {n: "Climatológica", ej: "Sequía, incendios forestales, El Niño / La Niña", fu: "NASA FIRMS · SPI · prensa", ic: "fire"},
    "biológica": {n: "Biológica (salud)", ej: "Brotes, epidemias, zoonosis, intoxicaciones", fu: "Min. Salud · OPS/OMS · prensa", ic: "virus"},
    "tecnológica": {n: "Tecnológica", ej: "Derrames, explosiones, incendios de edificios, colapsos", fu: "Prensa", ic: "bolt"},
    "antropogénica": {n: "Antropogénica", ej: "Accidentes de tránsito, conflictos, bloqueos", fu: "Prensa · GDELT", ic: "car"}
  };
  /* los focos de calor llegan como un registro por municipio y día: se cuentan una vez por municipio para no inflar las tarjetas */
  function unico(A) { return X.unico(A); }   /* compartido con el menú superior (s2.js) */
  function tipos() {
    var now = Date.now(), tr7 = ((D.transito && D.transito.resumen) || {}).hechos_7d || 0;
    $("tipos").innerHTML = S.CAT.slice(0, 7).map(function (c) {
      var df = TIPDEF[c], col = S.COLCAT[c], L = X.listaTipo(D.ev, c, now), R = X.resumenTipo(L, now);   /* el menú superior usa estas mismas funciones: los números coinciden */
      var n24 = R.n24, mx = R.mx;
      var of = L.filter(function (e) { return e.origen !== "foco" && (e.oficial || ["senamhi", "sismo", "epidemiologia"].indexOf(e.origen) >= 0); }).length;
      var sat = L.filter(function (e) { return e.origen === "foco"; }).length;
      var extra = c === "antropogénica" ? tr7 + ' hechos de tránsito en 7 días' : sat ? of + ' oficial · ' + sat + ' municipios con focos de calor (satélite) · ' + (L.length - of - sat) + ' prensa' : of + ' de fuente oficial · ' + (L.length - of) + ' prensa/satélite';
      return '<button class="tipo" data-c="' + c + '" style="--c:' + col + '" data-tip="Abrir el módulo de amenazas ' + c + 's: mapa, gráficos e informes"><div class="tipo-top"><span class="tipo-ic">' + (window.ICT && ICT[c] || X.ic(df.ic)) + '</span><span class="tipo-n">' + L.length + '</span></div>' +
        '<div class="tipo-t">' + df.n + '</div><div class="tipo-ej">' + df.ej + '</div><div class="tipo-m"><span class="pill">' + n24 + ' en 24 h</span>' + (mx >= 0 ? '<span class="pill nv" style="--nv:' + COLNIV[Math.min(3, Math.floor(mx))] + '">nivel máx. ' + S.NIVTXT[Math.min(3, Math.floor(mx))].toLowerCase() + '</span>' : '') + '<span class="tipo-go">Abrir ' + X.ic("arrow") + '</span></div>' +
        '<div class="tipo-f">' + (L.length ? extra : 'Sin eventos en 30 días') + '<br><span>Fuentes: ' + df.fu + '</span></div></button>';
    }).join("") + (function () {
      var L = unico(D.ev.filter(function (e) { return e.origen !== "modelo" && e.ts > now - 30 * DIA; })), ok = L.filter(function (e) { return e.confianza && e.confianza.nivel !== "Baja"; }).length;
      return '<button class="tipo" data-c="__todos__" style="--c:#0b3b6e" data-tip="Abrir la tabla con todos los eventos"><div class="tipo-top"><span class="tipo-ic">' + (window.ICT && ICT.__todos__ || X.ic("list")) + '</span><span class="tipo-n">' + L.length + '</span></div><div class="tipo-t">Todos los eventos</div>' +
        '<div class="tipo-ej">Base unificada de todas las fuentes, con triangulación</div><div class="tipo-m"><span class="pill">' + ok + ' con confianza media o alta</span><span class="tipo-go">Abrir ' + X.ic("arrow") + '</span></div><div class="tipo-f">' + (D.transito ? trLista().length + ' hechos de tránsito unidos por medios' : '') + '<br><span>Tabla descargable en CSV, Excel y JSON</span></div></button>';
    })();
    $("tipos").onclick = function (e) { var b = e.target.closest(".tipo"); if (!b) return; if (b.dataset.c !== "__todos__") { location.href = "modulo.html?t=" + encodeURIComponent(b.dataset.c); return; } irEventos(b.dataset.c); };
  }
  function irEventos(c) {
    mostrar("ev"); S.CAT.slice(0, 7).forEach(function (k) { CATSEL[k] = c === "__todos__" || k === c; });
    [].forEach.call(document.querySelectorAll("#fCat .chip"), function (b) { b.classList.toggle("on", c === "__todos__" || b.dataset.c === c); });
    $("fPer").value = "30"; pintaEv(); window.scrollTo(0, 0);
  }

  /* ---------- SALUD (eventos biológicos) ---------- */
  function salud() {
    var now = Date.now(), O = D.epidemio_oficial || {}, intl = O.internacional || [], bol = (O.boletines || []).slice().sort(function (a, b) { return b.semana - a.semana; });
    var B = D.ev.filter(function (e) { return e.categoria === "biológica" && !e.internacional && (e.origen === "prensa" || (e.origen === "epidemiologia" && /Bolivia/.test(e.titulo))); }).sort(function (a, b) { return b.ts - a.ts; });
    var b30 = B.filter(function (e) { return e.origen === "prensa" && e.ts > now - 30 * DIA; }), i30 = intl.filter(function (x) { return Date.parse(x.fecha) > now - 30 * DIA; });
    $("kSal").innerHTML = kpi("Eventos de salud en Bolivia", b30.length, "prensa, últimos 30 días", "#8e24aa", "virus") + kpi("Alertas OPS/OMS", i30.length, "últimos 30 días", "#1d6fb8", "info") +
      kpi("Último boletín MSyD", bol[0] ? "SE " + bol[0].semana : "—", bol[0] ? S.esc(bol[0].periodo) : "sin boletín", "#0aa3a3", "doc") + kpi("Con confianza media o alta", b30.filter(function (e) { return e.confianza && e.confianza.nivel !== "Baja"; }).length, "varios medios coinciden", "#2e9e5b", "shield");
    $("listaSal").innerHTML = B.slice(0, 40).map(function (e) { return '<a class="alert" href="' + fichaUrl(e.id) + '" style="--c:#8e24aa;color:inherit;text-decoration:none"><div style="flex:1"><div class="t">' + S.esc(e.titulo) + '</div><div class="m">' + S.fecha(e.ts) + ' · ' + S.esc(e.lugar || (e.departamentos || []).join(", ") || "Bolivia") + ' · ' + S.esc(S.ORIGEN[e.origen] || e.origen) + '</div></div>' + X.confBadge(e) + '</a>'; }).join("") || '<p class="vacio">Sin eventos de salud registrados.</p>';
    $("listaOms").innerHTML = intl.slice(0, 24).map(function (x) { return '<div style="border-bottom:1px solid var(--line);padding:8px 2px"><a href="' + S.esc(S.urlOk(x.url)) + '" target="_blank" rel="noopener"><b>' + S.esc(x.titulo) + '</b></a><div class="nota">' + S.esc(x.fuente) + ' · ' + S.esc(x.fecha) + '</div></div>'; }).join("") || '<p class="vacio">Sin alertas.</p>';
    var ENF = [["Dengue", /dengue/i], ["Chikungunya", /chikungunya/i], ["Ébola", /ebola/i], ["Sarampión", /sarampi|measles/i], ["Influenza / gripe", /influenza|gripe|h5n1|ah5/i], ["Coxsackie / mano-pie-boca", /coxsackie/i], ["Rabia", /rabia/i], ["Fiebre amarilla", /fiebre amarilla|yellow fever/i], ["Tosferina", /tosferina|coqueluche|pertussis/i],
      ["Difteria", /difteria/i], ["Mpox", /mpox/i], ["Malaria", /malaria|paludismo/i], ["Miasis", /miasis/i], ["Intoxicación", /intoxicaci/i], ["COVID / respiratorias", /covid|respiratori|coronavirus/i], ["Fiebre aftosa / animal", /aftosa|aviar|brucel|zoono/i]];
    var cnt = {}, txt = B.filter(function (e) { return e.ts > now - 90 * DIA; }).map(function (e) { return e.titulo; }).concat(intl.map(function (x) { return x.titulo; }));
    txt.forEach(function (t) { ENF.forEach(function (p) { if (p[1].test(t)) cnt[p[0]] = (cnt[p[0]] || 0) + 1; }); });
    var ks = Object.keys(cnt).sort(function (a, b) { return cnt[a] - cnt[b]; });
    X.chart("chSalEnf", {tooltip: {trigger: "axis", axisPointer: {type: "shadow"}}, grid: {left: 150, right: 24, top: 10, bottom: 20}, xAxis: {type: "value", minInterval: 1}, yAxis: {type: "category", data: ks.length ? ks : ["Sin menciones"]},
      series: [{type: "bar", data: ks.map(function (k) { return {value: cnt[k], itemStyle: {color: "#8e24aa", borderRadius: [0, 5, 5, 0]}}; }), label: {show: true, position: "right"}}]});
    $("boletinSal").innerHTML = bol[0] ? '<div class="nota" style="margin-bottom:6px">Semana epidemiológica ' + bol[0].semana + ' · ' + S.esc(bol[0].periodo) + ' · <a href="' + S.esc(S.urlOk(bol[0].url)) + '" target="_blank" rel="noopener">abrir boletín</a></div><ul style="margin:0 0 0 18px;font-size:13px">' + (bol[0].frases || []).slice(0, 8).map(function (f) { return '<li style="margin-bottom:5px">' + S.esc(f) + '</li>'; }).join("") + '</ul>' : '<p class="vacio">Sin boletín leído todavía.</p>';
  }

  /* ---------- ayudas: los recuadros explicativos quedan plegados; botones con globo de ayuda ---------- */
  var TIPS = {"#bCsv": "Descargar los eventos filtrados en CSV (Excel)", "#bXls": "Descargar los eventos filtrados como libro de Excel", "#bJson": "Descargar los eventos filtrados en JSON", "#tCsv": "Descargar los hechos de tránsito filtrados en CSV", "#tXls": "Descargar los hechos de tránsito en Excel", "#tJson": "Descargar los hechos de tránsito en JSON",
    "#rUlt": "Abrir el último reporte diario en PDF", "#mDep": "Elegir un departamento: el mapa se acerca y se resume lo que ocurre allí", "#mMun": "Elegir un municipio para ver sus eventos, focos de calor y avisos", "#fMun": "Filtrar por municipio (según coordenadas o texto de la nota)", "#fCat": "Active o desactive tipos de evento",
    "#lHeat": "Zonas con más focos de calor detectados por satélite", "#lComp": "Grupos de focos vecinos que forman un incendio", "#rgDias": "Cuántos días de focos de calor mostrar", "#fConf": "Confianza = cuántas fuentes independientes coinciden", "#fNiv": "Nivel preliminar de gravedad (no es una alerta oficial)"};
  function ayudas() {
    Object.keys(TIPS).forEach(function (q) { [].forEach.call(document.querySelectorAll(q), function (el) { el.setAttribute("data-tip", TIPS[q]); }); });
    [].forEach.call(document.querySelectorAll("a.btn[href='informes.html']"), function (el) { el.setAttribute("data-tip", "Crear un informe PDF de un hecho concreto"); });
    [].forEach.call(document.querySelectorAll(".callout"), function (c) {
      var d = document.createElement("details"); d.className = "ayuda"; d.innerHTML = "<summary>" + X.ic("info") + (VISTA ? "Cómo usar esta página" : "Qué muestra esta pestaña") + "</summary><div class='ayuda-c'>" + c.querySelector("div").innerHTML + "</div>"; c.replaceWith(d);
    });
    [].forEach.call(document.querySelectorAll(".foot a"), function (a) { a.setAttribute("data-tip", a.textContent.indexOf("Descargar") >= 0 ? "Ir a la pestaña Datos" : a.textContent.indexOf("PDF") >= 0 ? "Ir a Reportes PDF" : "Crear un informe específico"); });
  }


  /* ---------- "Lo que más se mueve": los 3 tipos con más actividad inusual, con la gráfica que mejor los describe ---------- */
  var HOTW = 0;
  function interes() {
    var ev = D.ev.filter(function (e) { return e.origen !== "modelo" && e.categoria && e.categoria !== "otra"; }), now = Date.now(), cats = S.CAT.slice(0, 7);
    function vic(e) { var c = e.cifras || {}; return (c.fallecidos || 0) + (c.heridos || 0); }
    var hist = (now - ev.reduce(function (a, e) { return Math.min(a, e.ts || now); }, now)) / DIA;
    function evalua(cat, W) {
      var E = ev.filter(function (e) { return e.categoria === cat; }), raw = E.filter(function (e) { return e.ts > now - W * DIA; }), en = unico(raw), prev = unico(E.filter(function (e) { return e.ts <= now - W * DIA && e.ts > now - 2 * W * DIA; })).length;   /* mismo criterio que las tarjetas: un municipio con focos cuenta una vez */
      var ok = hist >= 2 * W && prev >= 2, ratio = ok ? Math.min(6, (en.length + 1) / (prev + 1)) : null, nv = en.reduce(function (a, e) { return Math.max(a, e.nivel != null ? e.nivel : 0); }, 0), v = en.reduce(function (a, e) { return a + vic(e); }, 0);
      var score = en.length ? 1.5 * (ratio ? Math.log2(ratio) : 0) + .8 * nv + .6 * Math.log2(1 + v) + .2 * Math.log2(1 + en.length) : -9;
      return {cat: cat, W: W, en: en, raw: raw, sat: en.filter(function (e) { return e.origen === "foco"; }).length, ratio: ratio, nv: nv, v: v, score: score};
    }
    var VENT = hist >= 60 ? [1, 7, 30] : [1, 7];
    var R = cats.map(function (c) { return HOTW ? evalua(c, HOTW) : VENT.map(function (w) { return evalua(c, w); }).sort(function (a, b) { return b.score - a.score; })[0]; }).filter(function (o) { return o.en.length; }).sort(function (a, b) { return b.score - a.score; }).slice(0, 3);
    var WT = {1: "24 h", 7: "7 días", 30: "30 días"}, NIVT = ["", "amarilla", "naranja", "roja"], SEC = {"geológica": ["Magnitud máx.", "M"], "climatológica": ["Focos detectados", ""], "tecnológica": ["Víctimas", ""], "antropogénica": ["Víctimas", ""]};
    $("hotN").textContent = HOTW ? "Ventana fija: " + WT[HOTW] + "." : "Cada tipo se muestra en la ventana (24 h o 7 días; 30 días cuando hay historial) donde más destaca. Comparación con el período anterior.";
    [].forEach.call($("hotW").children, function (b) { b.classList.toggle("on", +b.dataset.w === HOTW); });
    $("hot").innerHTML = R.length ? R.map(function (o, i) { return '<div class="card hot-c" style="--c:' + (S.COLCAT[o.cat] || "#888") + '"><div class="hot-h"><span class="hot-k">' + o.cat + '</span><span class="hot-w">' + WT[o.W] + '</span></div><div class="hot-m"><b>' + o.en.length + '</b> evento' + (o.en.length > 1 ? "s" : "") + (o.sat ? " (" + o.sat + " municipios con focos)" : "") + (o.ratio == null ? "" : o.ratio >= 1.4 ? ' · <span class="up">▲ ' + o.ratio.toFixed(1).replace(".", ",") + '× el período anterior</span>' : o.ratio <= .7 ? ' · <span class="dn">▼ menos que el período anterior</span>' : " · similar al período anterior") + (o.nv >= 1 ? ' · nivel máx. ' + NIVT[o.nv] : "") + (o.v ? " · " + o.v + " víctimas" : "") + '</div><div class="ch s" id="hot' + i + '"></div><div class="hot-l" id="hotL' + i + '"></div><a class="hot-a" href="modulo.html?t=' + encodeURIComponent(o.cat) + '">Abrir módulo ' + o.cat + ' →</a></div>'; }).join("") : '<p class="vacio">Sin actividad registrada en la ventana elegida.</p>';
    R.forEach(function (o, i) {
      var col = S.COLCAT[o.cat] || "#888", hrs = o.W === 1, nb = hrs ? 24 : o.W, lab = [], bars = [], ln = [], sec = SEC[o.cat] || ["Nivel máx.", ""], i0 = now - o.W * DIA, nomB = o.cat === "climatológica" ? "Eventos (sin focos)" : "Eventos";
      for (var b = 0; b < nb; b++) { bars.push(0); ln.push(0); if (hrs) { var d = new Date(i0 + (b + 1) * 36e5); lab.push(("0" + new Date(d.getTime() - 4 * 36e5 + d.getTimezoneOffset() * 6e4).getHours()).slice(-2) + " h"); } else lab.push(S.diaKey(now - (nb - b) * DIA).slice(5).split("-").reverse().join("/")); }   /* días completos, hasta ayer */
      var bk = function (e) { return hrs ? Math.min(23, Math.floor((e.ts - i0) / 36e5)) : lab.indexOf(S.diaKey(e.ts).slice(5).split("-").reverse().join("/")); };
      o.en.forEach(function (e) {
        if (e.origen === "foco") return; var b = bk(e); if (b < 0) return;
        bars[b]++; var c = e.cifras || {};
        if (o.cat === "geológica") ln[b] = Math.max(ln[b], c.magnitud || 0); else if (o.cat === "climatológica") return; else if (sec[0] === "Víctimas") ln[b] += vic(e); else ln[b] = Math.max(ln[b], e.nivel || 0);
      });
      if (o.cat === "climatológica") o.raw.forEach(function (e) { var b = bk(e); if (b >= 0) ln[b] += (e.cifras || {}).detecciones || 0; });   /* focos detectados por día: todos los registros diarios */
      var hoyN = hrs ? -1 : o.en.filter(function (e) { return e.origen !== "foco" && S.diaKey(e.ts) === S.diaKey(now); }).length;
      X.chart("hot" + i, {tooltip: {trigger: "axis"}, legend: {top: 0, data: [nomB, sec[0]]}, grid: {left: 34, right: 40, top: 34, bottom: 24}, xAxis: {type: "category", data: lab, axisLabel: {interval: hrs ? 3 : (nb > 10 ? 4 : 0)}}, yAxis: [{type: "value", minInterval: 1}, {type: "value", splitLine: {show: false}, minInterval: sec[0] === "Nivel máx." ? 1 : undefined, max: sec[0] === "Nivel máx." ? 3 : undefined}], series: [{name: nomB, type: "bar", data: bars, itemStyle: {color: col, borderRadius: [3, 3, 0, 0]}}, {name: sec[0], type: "line", yAxisIndex: 1, data: ln, smooth: true, symbol: "circle", symbolSize: 5, lineStyle: {width: 2, color: "#f5b700"}, itemStyle: {color: "#f5b700"}}]});
      if (hoyN >= 0) { var nt = document.createElement("div"); nt.className = "cap"; nt.style.cssText = "font-size:11px;margin:-2px 0 8px"; nt.textContent = "Días completos hasta ayer · hoy, en curso: " + hoyN + (hoyN === 1 ? " evento" : " eventos"); $("hot" + i).insertAdjacentElement("afterend", nt); }
      var seen = {}, top = o.en.slice().sort(function (a, b) { return (b.nivel || 0) - (a.nivel || 0) || vic(b) - vic(a) || b.ts - a.ts; }).filter(function (e) { var k = String(e.titulo || "").replace(/\(.*?\)/g, "").trim().toLowerCase().slice(0, 50); if (seen[k]) return false; seen[k] = 1; return true; }).slice(0, 3);
      $("hotL" + i).innerHTML = top.map(function (e) { return '<a href="' + fichaUrl(e.id) + '" title="' + S.esc(e.titulo) + '">' + S.esc(e.titulo.length > 78 ? e.titulo.slice(0, 76) + "…" : e.titulo) + '</a>'; }).join("");
    });
  }
  if ($("hotW")) $("hotW").onclick = function (e) { var b = e.target.closest("[data-w]"); if (!b) return; HOTW = +b.dataset.w; interes(); };

  /* ---------- Ir a un territorio (menú) y pestañas de «Panorama general» ---------- */
  function menuTerr() {
    var d = $("tDepSel"), m = $("tMunSel"), go = $("tGo"); if (!d || d.dataset.ok) return; d.dataset.ok = 1;
    var deps = S.DEPS.slice().sort(function (a, b) { return a.localeCompare(b, "es"); });
    deps.forEach(function (x) { var o = document.createElement("option"); o.value = o.textContent = x; d.appendChild(o); });
    function url() { return d.value ? (m.value ? "municipio.html?d=" + encodeURIComponent(d.value) + "&m=" + encodeURIComponent(m.value) : "departamento.html?d=" + encodeURIComponent(d.value)) : null; }
    function est() { go.disabled = !d.value; go.textContent = m.value ? "Ver perfil de riesgo del municipio" : d.value ? "Ver perfil de riesgo del departamento" : "Ver perfil de riesgo"; }
    d.onchange = function () { llenaMun("tDepSel", "tMunSel", "Todo el departamento"); est(); };
    m.onchange = est; go.onclick = function () { var u = url(); if (u) location.href = u; }; est();
  }
  var PANT = $("panT");
  if (PANT) PANT.onclick = function (e) {
    var b = e.target.closest("[data-p]"); if (!b) return;
    [].forEach.call(PANT.querySelectorAll(".chip"), function (c) { c.classList.toggle("on", c === b); });
    [].forEach.call(document.querySelectorAll(".pan"), function (p) { p.hidden = p.dataset.p !== b.dataset.p; });
    setTimeout(function () { X.resizeAll(); }, 30);
  };

  /* ---------- pestañas ---------- */
  function mostrar(t) {
    TABS.forEach(function (x) { var el = x[4] ? null : $("t-" + x[0]); if (el) el.style.display = x[0] === t ? "" : "none"; });
    if (D && !INIT[t]) { INIT[t] = 1; ({res: resumen, map: mapaGeneral, sal: salud, inc: incendios, seq: sequia, rio: rios, ev: eventos, tra: transito, rep: reportes, dat: datosTab}[t])(); }
    setTimeout(function () { X.resizeAll(); for (var k in MAPS) try { MAPS[k].resize(); } catch (e) {} }, 40);
    if (!VISTA) history.replaceState(null, "", "#" + t);
  }
  window.addEventListener("hashchange", function () { var h = location.hash.slice(1); if (VISTA) return; if (h === "map") { location.replace("mapa-vivo.html"); return; } if (TABS.some(function (t) { return !t[4] && t[0] === h; })) { mostrar(h); window.scrollTo(0, 0); } });
  function guiaVivo() {
    X.tour([
      {t: "Ventana de tiempo", x: "Elija cuánto mirar hacia atrás: <b>6 horas, 24 horas, 3 o 7 días</b>. El mapa, el resumen y la lista se ajustan a esa ventana.", sel: "#mvWin"},
      {t: "Capas", x: "Active o apague avisos del SENAMHI, focos de calor, sismos, ríos y otros eventos. La leyenda, bajo las capas, explica lo que se ve.", sel: "#layers"},
      {t: "Eventos en curso", x: "Cada fila es un suceso ubicado en el mapa: primero los fenómenos naturales, por gravedad. Toque una para acercarse y abrir su informe.", sel: "#mvLista"}
    ]);
  }
  window.SALA_GUIA = VISTA ? guiaVivo : guia;
  function guia() {
    X.tour([
      {t: "Menú principal", x: "Cinco áreas de trabajo: <b>Hoy</b> (qué pasa ahora), <b>Amenazas</b> (un tipo de evento a fondo), <b>Territorio</b> (un lugar), <b>Informes</b> y <b>Datos y fuentes</b>. Cada menú dice para qué sirve cada opción. <b>Buscar</b> (Ctrl+K) llega a cualquier cosa: «sismo», «dengue», «El Alto».", sel: ".hdr .nv", antes: function () { mostrar("res"); }},
      {t: "Apariencia", x: "Cambie el <b>tema</b> (oscuro o claro), el <b>estilo de los botones</b> (cristal, relieve 3D o plano), el <b>fondo animado</b> y el <b>movimiento</b>.", sel: "#btnAp"},
      {t: "Tipos de evento", x: "Las 7 tarjetas son los tipos de evento de la Ley 602; cada una abre su módulo con mapa, gráficos, registro e informes. La octava reúne <b>todos</b> los eventos.", sel: "#tipos"},
      {t: "Alertas prioritarias", x: "Toque una alerta para abrir su informe, con mapa, tablas y PDF. La etiqueta de <b>confianza</b> indica cuántas fuentes independientes la respaldan.", sel: "#cAlertas"},
      {t: "Tabla de eventos", x: "Filtre por tipo, departamento y municipio, y descargue en CSV, Excel o JSON.", sel: "#fCat", antes: function () { mostrar("ev"); }},
      {t: "Boletines PDF", x: "Archivo de los informes automáticos: alertas inmediatas, diarios (07:00), semanales, mensuales y reportes preliminares de eventos.", sel: "#tRep", antes: function () { mostrar("rep"); }}
    ]);
  }
  X.datos(function (n, t) { var el = $("cargaEstado"); if (el) el.textContent = "Cargando los datos de la Sala… " + n + " de " + t + " archivos"; }).then(function (d) {
    D = d; derivar(); pie();
    if (VISTA) { mostrar(VISTA); ayudas(); return; }
    var h = (location.hash || "#res").slice(1); if (h === "map") { location.replace("mapa-vivo.html"); return; }
    mostrar(TABS.some(function (t) { return !t[4] && t[0] === h; }) ? h : "res"); try { interes(); } catch (e) { console.error("interes", e); }
    ayudas();
  }).catch(function (e) { $("heroT").textContent = "No se pudieron cargar los datos: " + e.message; });
})();
