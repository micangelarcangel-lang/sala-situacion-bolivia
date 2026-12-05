/* MAPAZ: herramientas comunes de mapa para los módulos de amenaza.
   Mapa base con respaldo y aviso si falla, infraestructura (OpenStreetMap vía HOT/HDX; cobertura incompleta) y exposición por radio
   (población dentro del radio, establecimientos de salud, bomberos/rescate y policía).
   Población: si existe poblacion_malla.json (poblacion_malla.py: WorldPop ~1 km repartida y reescalada al total INE de cada municipio) se cuentan las celdas
   cuyo centro cae dentro del radio; si no, se usa el método anterior (municipios cuyo centro cae dentro del radio, total INE). */
var MAPAZ = (function () {
  var S = SALA, X = S2, T, A, INF = [];
  var INFN = {hosp: "Hospital (por nombre)", cli: "Centro, puesto o clínica", cons: "Consultorio", bom: "Bomberos", res: "Rescate", pol: "Policía"};
  function esc(s) { return S.esc(s == null ? "" : String(s)); }
  function fmt(n, d) { return d ? (n == null ? "—" : Number(n).toFixed(d).replace(".", ",")) : A.fmt(n); }
  function fmtP(n) { return n >= 1e6 ? fmt(n / 1e6, 1) + " M" : A.fmt(n); }
  function hav(a, b, c, d) { var r = Math.PI / 180, dl = (c - a) * r, dn = (d - b) * r, q = Math.sin(dl / 2) * Math.sin(dl / 2) + Math.cos(a * r) * Math.cos(c * r) * Math.sin(dn / 2) * Math.sin(dn / 2); return 12742 * Math.asin(Math.sqrt(q)); }
  function circulo(lat, lon, km) { var o = [], i, r = Math.PI / 180; for (i = 0; i <= 64; i++) { var a = i / 64 * 2 * Math.PI, dl = km / 111.32 * Math.cos(a), dn = km / (111.32 * Math.cos(lat * r)) * Math.sin(a); o.push([lon + dn, lat + dl]); } return o; }
  function fc(f) { return {type: "FeatureCollection", features: f}; }
  function cen(m) { if (!m._c) m._c = A.cenPoly(m.f.geometry); return m._c; }

  /* Nivel de atención ESTIMADO por el nombre y la ubicación (OpenStreetMap no trae el nivel oficial del SNIS): 3 = tercer nivel / instituto de alta complejidad
     (solo en capitales de departamento y El Alto, salvo que el nombre lo diga), 2 = hospital, 1 = centro, puesto, policlínico, consultorio o clínica. */
  var CAPM = ["nuestra senora de la paz", "la paz", "el alto", "montero", "santa cruz de la sierra", "cochabamba", "sucre", "oruro", "potosi", "tarija", "trinidad", "cobija"];
  function sinAc(s) { return String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase(); }
  var RX_N3 = /instituto (?:nacional|boliviano|oncolog|oftalmolog|de gastro|gastroenterolog|de neuro|de torax|de rehabil)|hospital de clinicas|hospital obrero|hospital japones|hospital (?:del |de )?ninos?\b|hospital universitario|hospital de la mujer|hospital geriatrico|\bhode\b|seguro social universitario|hospital viedma|hospital san juan de dios|hospital del norte|hospital del sur|hospital materno infantil$|hospital (?:regional|central)\b/;
  function nivelSalud(nombre, mun) {
    var t = sinAc(nombre), cap = CAPM.indexOf(sinAc(mun)) >= 0;
    if (/(?:3er|tercer)\.? ?nivel/.test(t)) return 3;
    if (/(?:2do|segundo)\.? ?nivel/.test(t)) return 2;
    if (/(?:1er|primer)\.? ?nivel/.test(t)) return 1;
    if (/microhospital|hospitalito|\bposta\b|puesto|^p\.? ?s\.?\b|^c\.? ?s\.?\b|centro de salud|centro salud|consultorio|policonsultorio|policlinico|cimfa|\bcais\b|c\.a\.i\.s|rehabilitacion/.test(t)) return 1;
    if (RX_N3.test(t) && cap) return 3;
    if (/caja nacional de salud|\bcns\b/.test(t) && cap && /hospital|regional|central/.test(t)) return 3;
    if (/hospital|\bhospi/.test(t)) return 2;
    if (/clinica/.test(t)) return 1;
    return 1;
  }
  var NVN = {3: "Tercer nivel / instituto (estimado)", 2: "Hospital, segundo nivel (estimado)", 1: "Primer nivel: centro, puesto, policlínico o clínica (estimado)"};
  function iniciar(t) {
    T = t; A = TERR.api; INF = []; cargaMalla();
    T.est.forEach(function (p) { var nv = nivelSalud(p[2], p[7]); INF.push({lat: p[0], lon: p[1], n: p[2] || "(sin nombre)", k: nv >= 2 || (/hospital/i.test(p[2] || "") && nv !== 1) ? "hosp" : p[3] === "consultorio" ? "cons" : "cli", nv: nv, op: p[4] || "", esp: p[5] || "", dep: p[6] || "", mun: p[7] || ""}); });
    T.emer.forEach(function (p) { INF.push({lat: p[0], lon: p[1], n: p[2] || "(sin nombre)", k: p[3] === "bomberos" ? "bom" : p[3] === "rescate" ? "res" : "pol", nv: 0, op: "", esp: "", dep: p[4] || "", mun: p[5] || ""}); });
  }
  function cerca(lat, lon, km) { var o = []; INF.forEach(function (p) { var d = hav(lat, lon, p.lat, p.lon); if (d <= km) o.push({p: p, d: d}); }); o.sort(function (a, b) { return a.d - b.d; }); return o; }

  /* ---------- malla de población ~1 km ---------- */
  var MG = null, MGE = "pend", MGI = false, MGL = [];
  var PAL = [["#e6dcff", "< 10"], ["#c9b8ff", "10–50"], ["#a68cff", "50–250"], ["#8461f0", "250–1 000"], ["#6338d6", "1 000–5 000"], ["#3f1fa3", "> 5 000"]];
  function malla(fn) { if (MGE !== "pend") fn(); else MGL.push(fn); }
  function hayMalla() { return !!MG; }
  function cargaMalla() {
    if (MGI) return; MGI = true;
    fetch("poblacion_malla.json").then(function (r) { if (!r.ok) throw new Error("sin malla"); return r.json(); }).then(function (j) {
      var g = j.grid, n = j.p.length, nc = g.nc, F = 0, i, r, c, row = new Int32Array(n), lat = new Float64Array(n), lon = new Float64Array(n), rs = new Int32Array(g.nr + 2), k = 0;
      for (i = 0; i < n; i++) { F += j.i[i]; r = Math.floor(F / nc); c = F - r * nc; row[i] = r; lat[i] = g.lat0 - (r + .5) * g.d; lon[i] = g.lon0 + (c + .5) * g.d; }
      for (r = 0; r <= g.nr + 1; r++) { while (k < n && row[k] < r) k++; rs[r] = k; }
      MG = {meta: j.meta, g: g, n: n, lat: lat, lon: lon, m: Int32Array.from(j.m), p: Int32Array.from(j.p), rs: rs, munis: j.munis}; MGE = "ok";
    }).catch(function () { MG = null; MGE = "no"; }).then(function () { var f = MGL.splice(0); f.forEach(function (fn) { try { fn(); } catch (e) { console.warn("MAPAZ malla " + e.message); } }); });
  }
  /* celdas cuyo centro está a ≤ km del punto (recorre solo las filas de latitud necesarias) */
  function celdas(lat, lon, km) {
    var g = MG.g, dl = km / 111.32, dn = dl / Math.cos(lat * Math.PI / 180) * 1.02, r1 = Math.max(0, Math.floor((g.lat0 - lat - dl) / g.d) - 1), r2 = Math.min(g.nr - 1, Math.ceil((g.lat0 - lat + dl) / g.d) + 1), ci = [], cd = [], i, d;
    for (i = r1 <= r2 ? MG.rs[r1] : 0; r1 <= r2 && i < MG.rs[r2 + 1]; i++) { if (Math.abs(MG.lon[i] - lon) > dn) continue; d = hav(lat, lon, MG.lat[i], MG.lon[i]); if (d <= km) { ci.push(i); cd.push(d); } }
    return {ci: ci, cd: cd};
  }
  function ring0(radios) { return radios.map(function (r) { return {km: r, n: 0, pob: 0, sd: 0, hosp: 0, cli: 0, cons: 0, bom: 0, pol: 0}; }); }
  function expoMalla(lat, lon, radios, km) {
    var c = celdas(lat, lon, km), mm = {}, R = ring0(radios), j, k, e, mi, p, d, mu = [];
    for (j = 0; j < c.ci.length; j++) {
      mi = MG.m[c.ci[j]]; p = MG.p[c.ci[j]]; d = c.cd[j]; e = mm[mi] || (mm[mi] = {pr: 0, d: 1e9, la: 0, lo: 0, rg: radios.map(function () { return 0; })});
      e.pr += p; e.la += MG.lat[c.ci[j]] * p; e.lo += MG.lon[c.ci[j]] * p; if (d < e.d) e.d = d;
      for (k = 0; k < radios.length; k++) if (d <= radios[k]) { R[k].pob += p; e.rg[k] += p; }
    }
    Object.keys(mm).forEach(function (q) { var m = T.M[MG.munis[q]]; if (m) mu.push({m: m, d: mm[q].d, pr: mm[q].pr, rg: mm[q].rg, la: mm[q].pr ? mm[q].la / mm[q].pr : null, lo: mm[q].pr ? mm[q].lo / mm[q].pr : null}); });
    var ya = T.donde ? T.donde(lat, lon) : null;
    if (ya) { var h = mu.filter(function (x) { return x.m === ya; })[0]; if (h) h.en = true; else mu.push({m: ya, d: 0, pr: 0, rg: radios.map(function () { return 0; }), en: true}); }
    mu.sort(function (a, b) { return a.d - b.d; });
    R.forEach(function (o, q) { mu.forEach(function (x) { if (x.rg[q] > 0 || x.en) o.n++; }); });
    T.lista.forEach(function (m) { if (m.pob == null) { var c0 = cen(m), d0 = hav(lat, lon, c0[1], c0[0]); R.forEach(function (o) { if (d0 <= o.km) o.sd++; }); } });
    return {mu: mu, R: R, grid: true, km: km, cel: c};
  }
  function expoMun(lat, lon, radios, km) {
    var mu = []; T.lista.forEach(function (m) { var c = cen(m), d = hav(lat, lon, c[1], c[0]); if (d <= km) mu.push({m: m, d: d}); });
    var ya = T.donde ? T.donde(lat, lon) : null;
    if (ya) { var h = mu.filter(function (x) { return x.m === ya; })[0]; if (h) h.en = true; else { var c0 = cen(ya); mu.push({m: ya, d: hav(lat, lon, c0[1], c0[0]), en: true}); } }
    mu.sort(function (a, b) { return a.d - b.d; });
    var R = ring0(radios); R.forEach(function (o) { mu.forEach(function (x) { if (x.d <= o.km || x.en) { o.n++; if (x.m.pob == null) o.sd++; else o.pob += x.m.pob; } }); });
    return {mu: mu, R: R};
  }
  /* exposición alrededor de un punto: radios en km; km = radio máximo de búsqueda */
  function expo(lat, lon, radios, km) {
    var E = MG ? expoMalla(lat, lon, radios, km) : expoMun(lat, lon, radios, km), C = cerca(lat, lon, km);
    E.R.forEach(function (o) { C.forEach(function (x) { if (x.d <= o.km) { var k = x.p.k === "res" ? "bom" : x.p.k; o[k]++; } }); });
    E.C = C; E.lat = lat; E.lon = lon; return E;
  }
  /* celdas de un municipio (para dibujar dónde vive la gente dentro de él); null si no hay malla */
  function mallaMun(key) {
    if (!MG) return null; var q = MG.munis.indexOf(key); if (q < 0) return null;
    var ci = [], pob = 0, i; for (i = 0; i < MG.n; i++) if (MG.m[i] === q) { ci.push(i); pob += MG.p[i]; }
    return {grid: true, cel: {ci: ci, cd: ci.map(function () { return 0; })}, pob: pob, n: ci.length, anio: MG.meta.anio_ine};
  }
  function popX(x, E) { return E && E.grid ? x.pr : x.m.pob; }
  function habX(x, E) { var v = popX(x, E); return v != null ? fmtP(v) : "s/d"; }
  function cabHab(E) { return E && E.grid ? "En el radio" : "Hab."; }
  /* municipios principales: el del punto primero, luego por habitantes (dentro del radio si hay malla) */
  function principales(E, n) { return E.mu.slice().sort(function (a, b) { return (b.en ? 1 : 0) - (a.en ? 1 : 0) || (popX(b, E) || 0) - (popX(a, E) || 0); }).slice(0, n); }
  function notaPob(E) {
    var R = E.R[E.R.length - 1], sd = R.sd ? ' ' + R.sd + ' municipio(s) sin dato de población.' : '';
    if (E.grid) return 'Población = celdas de ~1 km cuyo centro cae dentro del radio (malla WorldPop repartida dentro de cada municipio y reescalada a su total INE ' + esc(MG.meta.anio_ine) + '). «Distancia» = a la celda habitada más cercana del municipio. Establecimientos y servicios: OpenStreetMap, cobertura incompleta.' + sd;
    return 'Población = municipios cuyo centro cae dentro del radio, más el municipio donde está el punto (estimación INE; se cuenta el municipio entero). Establecimientos y servicios: OpenStreetMap, cobertura incompleta.' + sd;
  }
  /* rampa de la superficie de población: densidad en hab./km² (escala logarítmica) */
  var RAMPA = [[0, [78, 64, 176, .0]], [.3, [78, 64, 176, .34]], [1, [96, 78, 214, .5]], [2, [150, 96, 236, .66]], [3, [226, 112, 214, .8]], [4, [255, 214, 240, .94]]];
  var RAMPAL = [["1", 0], ["10", 1], ["100", 2], ["1 mil", 3], ["10 mil", 4]];
  function colRampa(l) {
    var i, a, b, t; if (l <= 0) return [0, 0, 0, 0]; if (l >= 4) return RAMPA[5][1].slice();
    for (i = 1; i < RAMPA.length; i++) if (l <= RAMPA[i][0]) { a = RAMPA[i - 1]; b = RAMPA[i]; t = (l - a[0]) / (b[0] - a[0]); return [0, 1, 2, 3].map(function (k) { return a[1][k] + (b[1][k] - a[1][k]) * t; }); }
    return RAMPA[RAMPA.length - 1][1].slice();
  }
  function leyendaPob(celdas) {
    if (celdas === false || !MG) return '<div class="glg"><b>Población del municipio</b><div><span class="gesc">' + [["#c9b8ff", "< 1 mil"], ["#a68cff", "1–5 mil"], ["#8461f0", "5–20 mil"], ["#6338d6", "20–100 mil"], ["#3f1fa3", "> 100 mil"]].map(function (x) { return '<span><i style="background:' + x[0] + '"></i>' + x[1] + '</span>'; }).join("") + '</span></div></div>';
    var gr = RAMPAL.map(function (x) { var c = colRampa(x[1] + .001); return "rgba(" + c.slice(0, 3).map(Math.round).join(",") + "," + Math.max(.55, c[3]).toFixed(2) + ")"; });
    return '<div class="glg"><b>Densidad de población</b><div><span class="gpop" style="background:linear-gradient(90deg,' + gr.join(",") + ')"></span><span class="gpopt">' + RAMPAL.map(function (x) { return '<i>' + x[0] + '</i>'; }).join("") + '</span><small>hab./km² · superficie suavizada de la malla WorldPop (~1 km) reescalada al total INE de cada municipio. Pase el cursor para ver la cifra.</small></div></div>';
  }
  /* superficie continua de densidad: la malla se suma en un raster de ~1 km en proyección Mercator, se suaviza (gaussiana) y se pinta con la rampa;
     así no hay celdas cuadradas y el área sigue siendo la del dato (la suma se conserva). Se construye una sola vez. */
  var PS = null;
  function superficie() {
    if (PS || !MG) return PS;
    var lo0 = -70.3, lo1 = -56.3, la0 = -23.3, la1 = -8.4, W = 1400, D = Math.PI / 180, my = function (la) { return Math.log(Math.tan(Math.PI / 4 + la * D / 2)); };
    var y1 = my(la1), y0 = my(la0), wx = (lo1 - lo0) * D, hy = y1 - y0, H = Math.round(W * hy / wx), px = wx / W, A = new Float32Array(W * H), B = new Float32Array(W * H), i, c, r, k, v;
    for (i = 0; i < MG.n; i++) { c = Math.floor((MG.lon[i] - lo0) / (lo1 - lo0) * W); r = Math.floor((y1 - my(MG.lat[i])) / hy * H); if (c >= 0 && c < W && r >= 0 && r < H) A[r * W + c] += MG.p[i]; }
    var sg = 1.7, K = [], sum = 0, R = 4, j; for (k = -R; k <= R; k++) { v = Math.exp(-k * k / (2 * sg * sg)); K.push(v); sum += v; } K = K.map(function (x) { return x / sum; });
    for (r = 0; r < H; r++) for (c = 0; c < W; c++) { v = 0; for (k = -R; k <= R; k++) { j = c + k; if (j >= 0 && j < W) v += A[r * W + j] * K[k + R]; } B[r * W + c] = v; }
    for (r = 0; r < H; r++) for (c = 0; c < W; c++) { v = 0; for (k = -R; k <= R; k++) { j = r + k; if (j >= 0 && j < H) v += B[j * W + c] * K[k + R]; } A[r * W + c] = v; }
    var cv = document.createElement("canvas"); cv.width = W; cv.height = H; var cx = cv.getContext("2d"), im = cx.createImageData(W, H), d = im.data, lut = [], q, lat, lado, dens;
    for (q = 0; q <= 400; q++) lut.push(colRampa(q / 100));
    for (r = 0; r < H; r++) {
      lat = (2 * Math.atan(Math.exp(y1 - (r + .5) / H * hy)) - Math.PI / 2) / D; lado = px * 6371 * Math.cos(lat * D); lado = lado * lado;
      for (c = 0; c < W; c++) { dens = A[r * W + c] / lado; q = dens > 0 ? Math.max(0, Math.min(400, Math.round(Math.log10(dens) * 100))) : 0; if (dens <= 0.01) q = 0; var col = lut[q], o = (r * W + c) * 4; d[o] = col[0]; d[o + 1] = col[1]; d[o + 2] = col[2]; d[o + 3] = Math.round(col[3] * 255); }
    }
    cx.putImageData(im, 0, 0);
    PS = {url: cv.toDataURL("image/png"), coords: [[lo0, la1], [lo1, la1], [lo1, la0], [lo0, la0]]};
    return PS;
  }
  /* texto al pasar el cursor por los anillos de distancia: el radio más pequeño que contiene el punto (cifras acumuladas desde el centro) */
  function textoAnillo(map, ll) {
    var E = map._E; if (!E || !E.R || !E.R.length || E.lat == null) return "";
    var d = hav(E.lat, E.lon, ll.lat, ll.lng), R = E.R.slice().sort(function (a, b) { return a.km - b.km; }), r = null, i;
    for (i = 0; i < R.length; i++) if (d <= R[i].km) { r = R[i]; break; }
    if (!r) return "";
    var ref = typeof map._ref === "function" ? map._ref() : (map._ref || "del punto");
    return '<b style="margin:0">Radio de ≤ ' + r.km + ' km ' + esc(ref) + '</b>' + (r.pob ? fmtP(r.pob) + ' hab. (malla)' : 'sin población en la malla') + ' · ' + (r.hosp + r.cli + r.cons) + ' est. de salud · ' + r.bom + ' bomberos · ' + r.pol + ' policía<br><i>servicios: OpenStreetMap, cobertura incompleta</i>';
  }
  /* capa de la superficie (se dibuja bajo los contornos); evitar = capas del módulo que tienen su propia ventanita al pasar el cursor */
  function capaMalla(map, evitar) {
    if (map.getSource("pgi")) return;
    var pp = new maplibregl.Popup({closeButton: false, closeOnClick: false, offset: 12, maxWidth: "270px"}), otras = ["inf-s", "inf-s2", "inf-s1", "inf-e", "inf-p"].concat(evitar || []), rq = 0, ev = null;
    function pon() {
      if (map.getSource("pgi") || !MG) return;
      var S = superficie(); if (!S) return;
      map.addSource("pgi", {type: "image", url: S.url, coordinates: S.coords});
      var antes = map.getLayer("ex-l") ? "ex-l" : undefined;
      map.addLayer({id: "pg-f", type: "raster", source: "pgi", layout: {visibility: map._pobOn === false ? "none" : "visible"}, paint: {"raster-opacity": ["interpolate", ["linear"], ["zoom"], 5, .9, 9, .72, 12, .46], "raster-resampling": "linear", "raster-fade-duration": 0}}, antes);
    }
    malla(function () { setTimeout(pon, 0); });
    map.on("mousemove", function (e) {
      ev = e; if (rq) return;
      rq = requestAnimationFrame(function () {
        rq = 0; var e2 = ev; if (!e2) return;
        var ls = otras.filter(function (id) { return map.getLayer(id); });
        if (ls.length && map.queryRenderedFeatures(e2.point, {layers: ls}).length) { pp.remove(); return; }
        var ll = e2.lngLat, h = textoAnillo(map, ll), pv = MG && map.getLayer("pg-f") && map.getLayoutProperty("pg-f", "visibility") !== "none";
        if (pv) {
          var mpp = 78271.517 * Math.cos(ll.lat * Math.PI / 180) / Math.pow(2, map.getZoom()), km = Math.max(1.5, Math.min(40, 16 * mpp / 1000)), c = celdas(ll.lat, ll.lng, km), n = 0, i;
          for (i = 0; i < c.ci.length; i++) n += MG.p[c.ci[i]];
          if (n) { var mu = T.donde ? T.donde(ll.lat, ll.lng) : null, dn = n / (Math.PI * km * km); h += (h ? '<hr style="border:0;border-top:1px solid rgba(255,255,255,.18);margin:6px 0">' : '') + '<b style="margin:0">≈ ' + fmtP(n) + ' hab.</b>a ≤ ' + (km < 10 ? km.toFixed(1).replace(".", ",") : Math.round(km)) + ' km del cursor · ' + fmt(dn, dn < 10 ? 1 : 0) + ' hab./km²' + (mu ? ' · ' + esc(mu.n) : '') + '<br><i>estimación WorldPop reescalada al total INE</i>'; }
        }
        if (!h) { pp.remove(); return; }
        pp.setLngLat(ll).setHTML('<div class="pop">' + h + '</div>').addTo(map);
      });
    });
    map.getCanvas().addEventListener("mouseleave", function () { pp.remove(); });
  }
  function pintaMalla(map) {
    if (!map || !map._ok) return;
    if (map.getLayer("ex-f")) map.setPaintProperty("ex-f", "fill-opacity", MG ? .07 : .5);
  }
  function primero(C, ks) { for (var i = 0; i < C.length; i++) if (ks.indexOf(C[i].p.k) >= 0) return C[i]; return null; }
  function filaR(t, f) { return '<tr><td>' + t + '</td>' + f.map(function (v) { return '<td style="text-align:right">' + v + '</td>'; }).join("") + '</tr>'; }
  function tablaAn(R) {
    return '<table class="xt2 gfi-t"><tr><td></td>' + R.map(function (r) { return '<td style="text-align:right"><b>≤ ' + r.km + ' km</b></td>'; }).join("") + '</tr>' +
      filaR("Municipios", R.map(function (r) { return r.n; })) + filaR(MG ? "Población (malla)" : "Población (est.)", R.map(function (r) { return r.n ? fmtP(r.pob) : "—"; })) +
      filaR(ico("hosp") + 'Hospitales', R.map(function (r) { return r.hosp; })) + filaR(ico("cli") + 'Centros, puestos, clínicas', R.map(function (r) { return r.cli; })) + filaR(ico("cons") + 'Consultorios', R.map(function (r) { return r.cons; })) +
      filaR(ico("bom") + 'Bomberos y rescate', R.map(function (r) { return r.bom; })) + filaR(ico("pol") + 'Policía', R.map(function (r) { return r.pol; })) + '</table>';
  }
  function legendaInfra() { return leyendaPob() + legInfra(true, true); }

  /* ---------- pronóstico de modelo (Open-Meteo, consultado desde el navegador): lo comparten Meteorológica e Hidrológica ----------
     ~270 puntos (9 capitales + una rejilla de 1° dentro de Bolivia), 7 días: tx, tn (°C), pp (mm), ra (ráfaga km/h). Caché de 1 h en el navegador. */
  var CAPS = [["La Paz", -16.50, -68.15, "La Paz"], ["Santa Cruz", -17.78, -63.18, "Santa Cruz"], ["Cochabamba", -17.39, -66.16, "Cochabamba"], ["Oruro", -17.97, -67.11, "Oruro"], ["Potosí", -19.58, -65.75, "Potosí"], ["Sucre", -19.04, -65.26, "Chuquisaca"], ["Tarija", -21.53, -64.73, "Tarija"], ["Trinidad", -14.83, -64.90, "Beni"], ["Cobija", -11.02, -68.77, "Pando"]];
  var PRON = {estado: "idle", pts: [], dias: [], msg: "", t: 0}, PRONL = [];
  function rejilla() {
    var P = [], la, lo; T.lista.forEach(function (m) { cen(m); });
    for (la = -22.5; la <= -9.5; la += 1) for (lo = -69.5; lo <= -57.5; lo += 1) {
      var ok = !!T.donde(la, lo); if (!ok) for (var i = 0; i < T.lista.length; i++) { var c = T.lista[i]._c; if (Math.abs(c[1] - la) < 1 && Math.abs(c[0] - lo) < 1 && hav(la, lo, c[1], c[0]) <= 70) { ok = true; break; } }
      if (ok && !CAPS.some(function (c) { return hav(la, lo, c[1], c[2]) < 70; })) P.push([la, lo]);
    }
    return P;
  }
  function puntosPron() { var P = CAPS.map(function (c) { return {n: c[0], lat: c[1], lon: c[2], dep: c[3], cap: 1}; }); rejilla().forEach(function (g) { P.push({n: null, lat: g[0], lon: g[1], cap: 0}); }); return P; }
  function nombrePunto(p) { if (p.n) return p.n; var m = T.donde(p.lat, p.lon); if (!m) { var b = null, bd = 1e9; T.lista.forEach(function (z) { var c = cen(z), d = hav(p.lat, p.lon, c[1], c[0]); if (d < bd) { bd = d; b = z; } }); return b ? "cerca de " + b.n : "punto del modelo"; } return m.n; }
  function pron(fn, forzar) {
    if (fn) PRONL.push(fn);
    var fin = function () { PRONL.splice(0).forEach(function (f) { try { f(PRON); } catch (e) { console.error(e); } }); };
    if (PRON.estado === "cargando") return;
    if (PRON.estado === "ok" && !forzar) { fin(); return; }
    PRON.estado = "cargando"; PRON.msg = "";
    var KEY = "sala_pron_v1", ahora = Date.now();
    try { var c = !forzar && JSON.parse(localStorage.getItem(KEY) || "null"); if (c && ahora - c.t < 60 * 6e4 && c.pts && c.pts.length) { PRON.pts = c.pts; PRON.dias = c.dias; PRON.t = c.t; PRON.estado = "ok"; fin(); return; } } catch (e) {}
    var P = puntosPron(), u = "https://api.open-meteo.com/v1/forecast?latitude=" + P.map(function (g) { return g.lat; }).join(",") + "&longitude=" + P.map(function (g) { return g.lon; }).join(",") + "&daily=temperature_2m_max,temperature_2m_min,precipitation_sum,wind_gusts_10m_max&timezone=America%2FLa_Paz&forecast_days=7";
    fetch(u).then(function (r) { if (!r.ok) throw new Error(r.status === 429 ? "el servicio limitó las consultas (error 429); reintente en unos minutos" : "el servicio respondió " + r.status); return r.json(); }).then(function (j) {
      var arr = Array.isArray(j) ? j : [j], rd = function (v) { return (v || []).map(function (x) { return x == null ? null : Math.round(x * 10) / 10; }); };
      P.forEach(function (p, i) { var d = (arr[i] || {}).daily || {}; p.tx = rd(d.temperature_2m_max); p.tn = rd(d.temperature_2m_min); p.pp = rd(d.precipitation_sum); p.ra = rd(d.wind_gusts_10m_max); });
      PRON.pts = P.filter(function (p) { return p.tx.length; }); PRON.dias = ((arr[0] || {}).daily || {}).time || []; PRON.t = Date.now(); PRON.estado = PRON.pts.length ? "ok" : "error"; if (!PRON.pts.length) PRON.msg = "respuesta vacía";
      try { if (PRON.pts.length) localStorage.setItem(KEY, JSON.stringify({t: PRON.t, pts: PRON.pts, dias: PRON.dias})); } catch (e) {}
      fin();
    }).catch(function (e) { PRON.estado = "error"; PRON.msg = (e && e.message && !/failed to fetch|networkerror|load failed/i.test(e.message)) ? e.message : "sin conexión con Open-Meteo (red o bloqueo del navegador)"; fin(); });
  }


  /* estado de la lista oficial del SENAMHI: cuándo se leyó y cuál fue el último aviso, para que «0 vigentes» no parezca un error del sistema */
  function notaAvisos(D, lista, hoy) {
    var meta = (D && D.senamhi_alertas) || {}, t = Date.parse(meta.actualizado || ""), h = t ? Math.max(0, Math.round((Date.now() - t) / 36e5)) : null, ult = null, n30 = 0;
    var d30 = new Date(Date.parse(hoy + "T12:00:00") - 30 * 864e5).toISOString().slice(0, 10);
    (lista || []).forEach(function (a) { if (!ult || (a.publicada || "") > (ult.publicada || "")) ult = a; if ((a.fin || "") >= d30) n30++; });
    var f = function (x) { return new Date(x + "T12:00:00").toLocaleDateString("es-BO", {day: "numeric", month: "short"}).replace(/\./g, ""); };
    var hace = ult ? Math.max(0, Math.round((Date.parse(hoy + "T12:00:00") - Date.parse(ult.fin + "T12:00:00")) / 864e5)) : 0;
    return '<b>No hay avisos vigentes hoy en la lista oficial del SENAMHI.</b>' + (ult ? ' Último aviso: N° ' + esc(ult.numero || "") + ' · ' + esc(ult.fenomeno || String(ult.titulo || "").replace(/^[^—]*—\s*/, "")) + ' · ' + (ult.inicio === ult.fin ? f(ult.inicio) : f(ult.inicio) + " – " + f(ult.fin)) + ' (terminó hace ' + hace + ' d). Hubo ' + n30 + ' en los últimos 30 días; por eso el mapa parte de «30 días».' : '') +
      (h != null ? ' <i>Lista leída hace ' + (h < 1 ? 'menos de 1' : h) + ' h' + (h >= 4 ? ': la actualización automática se demora y un aviso emitido en las últimas horas puede no aparecer aún' : '') + '.</i>' : '');
  }
  /* ---------- iconos: cada clase tiene forma y color propios (los peligros son círculos o triángulos; los servicios, formas con glifo) ---------- */
  function estrella(r1, r2, cy) { var p = [], k, a; cy = cy == null ? 24 : cy; for (k = 0; k < 10; k++) { a = (-90 + 36 * k) * Math.PI / 180; p.push((24 + (k % 2 ? r2 : r1) * Math.cos(a)).toFixed(1) + " " + (cy + (k % 2 ? r2 : r1) * Math.sin(a)).toFixed(1)); } return "M" + p.join("L") + "Z"; }
  /* transforma un trazado con comandos absolutos M/L/C/Z: escala s alrededor de (24, 24) y lo lleva a centro vertical cy */
  function xf(d, s, cy) { var par = 0; return d.replace(/[MLCZ]|-?\d*\.?\d+/g, function (t) { if (/[MLCZ]/.test(t)) { par = 0; return t; } var v = parseFloat(t), o = (par++ % 2 === 0) ? (v - 24) * s + 24 : (v - 24) * s + cy; return o.toFixed(2); }); }
  var PIN = "M24 46.5C24 46.5 8.5 31 8.5 19.5A15.5 15.5 0 0 1 39.5 19.5C39.5 31 24 46.5 24 46.5Z";
  var CRUZ = "M21.1 10.2h5.8v6.9h6.9v5.8h-6.9v6.9h-5.8v-6.9h-6.9v-5.8h6.9Z", CRUZ_P = "M21.6 12.6h4.8v5.1h5.1v4.8h-5.1v5.1h-4.8v-5.1h-5.1v-4.8h5.1Z";
  var LLAMA = "M25 9C25.5 15 33 19 33 28C33 35 28.5 39 24 39C19.5 39 15 35 15 28C15 23.5 17.5 20.5 20 17.5C20.5 21 22 22.5 23.5 23C22.5 18.5 22.5 13 25 9Z";
  var TRI = "M24 4.5L44.2 40.3Q45.6 43 42.4 43H5.6Q2.4 43 3.8 40.3Z";
  /* señal de «caída de rocas»: ladera y tres piedras */
  var ROCAS = "M11.5 38.6L36.5 38.6L11.5 26.8ZM19.6 18.8a2.7 2.7 0 1 1 0 5.4a2.7 2.7 0 1 1 0-5.4ZM27 21.8a3.1 3.1 0 1 1 0 6.2a3.1 3.1 0 1 1 0-6.2ZM20.4 27.6a2.2 2.2 0 1 1 0 4.4a2.2 2.2 0 1 1 0-4.4Z";
  var RR = "M14 6H34Q42 6 42 14V34Q42 42 34 42H14Q6 42 6 34V14Q6 6 14 6Z";
  var HEX = "M24 3L43 13.5V34.5L24 45L5 34.5V13.5Z";
  /* banda ondulada de 4 unidades de alto, centrada en y0 (glifo de agua) */
  function onda(y0) { var a = [], b = [], i, x, y; for (i = 0; i <= 16; i++) { x = 10 + i * 1.75; y = y0 + 2.4 * Math.sin((x - 10) / 28 * Math.PI * 3); a.push(x.toFixed(1) + " " + y.toFixed(1)); b.unshift(x.toFixed(1) + " " + (y + 4).toFixed(1)); } return "M" + a.concat(b).join("L") + "Z"; }
  /* peligros tecnológicos: formas que no usa ningún otro tipo (rombo, casa, octágono, gota, escudo) */
  var ROMBO = "M24 3L45 24L24 45L3 24Z", CASA = "M24 3L44 17V42Q44 45 41 45H7Q4 45 4 42V17Z", OCTO = "M16 3H32L45 16V32L32 45H16L3 32V16Z";
  var GOTA = "M24 3C24 3 8 22 8 31.5A16 16 0 0 0 40 31.5C40 22 24 3 24 3Z", ESCUDO = "M6 7H42V26Q42 39 24 46Q6 39 6 26Z";
  function engranaje(cx, cy, r1, r2, n) { var p = [], h = [], k, a, t = Math.PI / n; for (k = 0; k < n; k++) { a = k * 2 * t - Math.PI / 2; [[-.5, r1], [-.28, r2], [.28, r2], [.5, r1]].forEach(function (q) { p.push((cx + q[1] * Math.cos(a + q[0] * t * 1.6)).toFixed(1) + " " + (cy + q[1] * Math.sin(a + q[0] * t * 1.6)).toFixed(1)); }); }
    for (k = 11; k >= 0; k--) { a = k * Math.PI / 6; h.push((cx + 3.6 * Math.cos(a)).toFixed(1) + " " + (cy + 3.6 * Math.sin(a)).toFixed(1)); }
    return "M" + p.join("L") + "ZM" + h.join("L") + "Z"; }
  function rafaga(cx, cy, r1, r2, n) { var p = [], k, a, r; for (k = 0; k < n * 2; k++) { a = (k * Math.PI / n) - Math.PI / 2 + .18; r = k % 2 ? r2 : r1 * (k % 4 === 0 ? 1 : .86); p.push((cx + r * Math.cos(a)).toFixed(1) + " " + (cy + r * Math.sin(a)).toFixed(1)); } return "M" + p.join("L") + "Z"; }
  var STAD = "M15 11H33A13 13 0 0 1 33 37H15A13 13 0 0 1 15 11Z";
  var PENT = "M24 3.5L44.5 18.5L36.7 43H11.3L3.5 18.5Z", PENTI = "M6 6H42V28L24 45L6 28Z", TRII = "M24 44L3.8 7.7Q2.4 5 5.6 5H42.4Q45.6 5 44.2 7.7Z", CIRC = "M24 3a21 21 0 1 1 0 42a21 21 0 1 1 0-42Z";
  var SOL = "M24 14a6 6 0 1 1 0 12a6 6 0 1 1 0-12ZM22.6 7.5h2.8v4h-2.8ZM22.6 28.5h2.8v4h-2.8ZM10.5 18.6h4v2.8h-4ZM33.5 18.6h4v2.8h-4Z";
  var VIRUS = "M24 15.5a8.5 8.5 0 1 1 0 17a8.5 8.5 0 1 1 0-17ZM22.4 7h3.2v6h-3.2ZM22.4 35h3.2v6h-3.2ZM7 22.4h6v3.2H7ZM35 22.4h6v3.2h-6Z";
  var ONDAS = "M24 12.5a11.5 11.5 0 1 1 0 23a11.5 11.5 0 1 1 0-23ZM24 17.5a6.5 6.5 0 1 0 0 13a6.5 6.5 0 1 0 0-13ZM24 21.8a2.2 2.2 0 1 1 0 4.4a2.2 2.2 0 1 1 0-4.4Z";
  var GRIETA = "M11 13H23L20 21L26.5 25.5L21 35H11ZM28 13H37V35H27L31.5 26L25.5 21.5Z", ADMIRA = "M21.4 17h5.2l-.9 11.4h-3.4ZM24 31.2a2.5 2.5 0 1 1 0 5a2.5 2.5 0 1 1 0-5Z";
  var ICO = {
    s3: {f: "#1b8a4e", d: PIN, g: CRUZ, gc: "#fff", n: "Hospital de tercer nivel o instituto", pin: 1, w: 4.4},
    hosp: {f: "#1b8a4e", d: PIN, g: CRUZ, gc: "#fff", n: "Hospital (segundo nivel)", pin: 1, w: 3.4},
    cli: {f: "#2fae6c", d: PIN, g: CRUZ_P, gc: "#fff", n: "Centro de salud, puesto o clínica", pin: 1, w: 2.8},
    cons: {f: "#a7dcbf", d: PIN, g: CRUZ_P, gc: "#fff", n: "Consultorio", pin: 1, w: 2.4},
    bom: {f: "#b3261e", d: PIN, g: xf(LLAMA, .62, 19.5), gc: "#fff", n: "Bomberos / rescate", pin: 1, w: 3.4},
    pol: {f: "#1d4ed8", d: PIN, g: estrella(8.4, 3.6, 19.5), gc: "#fff", n: "Policía", pin: 1, w: 3.2},
    sen: {f: "#8e63ff", d: RR, g: "M14 33h6V22h-6ZM21 33h6V13h-6ZM28 33h6V19h-6Z", gc: "#fff", n: "Sensor / estación de aire (PM2,5)"},
    exp: {f: "#d9480f", d: ROMBO, g: rafaga(24, 24, 15, 6.2, 7), gc: "#fff", n: "Explosión o fuga de gas", w: 3.4},
    inc: {f: "#c2255c", d: CASA, g: xf(LLAMA, .8, 28), gc: "#fff", n: "Incendio de edificio o instalación", w: 3.4},
    col: {f: "#5f6b7a", d: OCTO, g: GRIETA, gc: "#fff", n: "Colapso de estructura", w: 3.4},
    dre: {f: "#0b7285", d: GOTA, g: ADMIRA, gc: "#fff", n: "Derrame o contaminación", w: 3.4},
    ind: {f: "#9c6b00", d: ESCUDO, g: engranaje(24, 24, 11.5, 14.5, 8), gc: "#fff", n: "Accidente industrial o minero", w: 3.4},
    der: {f: "#8a4b1f", d: TRI, g: ROCAS, gc: "#fff", n: "Derrumbe / deslizamiento", w: 3.6},
    /* fenómenos meteorológicos: hexágonos (forma que no usa ningún otro tipo de hecho) con un glifo y un color por fenómeno */
    vie: {f: "#0f8b8d", d: HEX, g: "M15 15h16a2 2 0 0 1 0 4H15a2 2 0 0 1 0-4ZM13 22h22a2 2 0 0 1 0 4H13a2 2 0 0 1 0-4ZM18 29h10a2 2 0 0 1 0 4H18a2 2 0 0 1 0-4Z", gc: "#fff", n: "Viento"},
    llu: {f: "#2563eb", d: HEX, g: "M27.5 7.5L14 26.5h8.2L19.5 40.5L34 20.5h-9Z", gc: "#fff", n: "Lluvia con tormenta eléctrica"},
    fri: {f: "#7c3aed", d: HEX, g: "M19 12a3 3 0 0 1 6 0v14.2a7 7 0 1 1-6 0ZM30 16h9l-4.5 8Z", gc: "#fff", n: "Descenso de temperatura / helada"},
    cal: {f: "#db2777", d: HEX, g: "M24 17.5a6.5 6.5 0 1 1 0 13a6.5 6.5 0 1 1 0-13ZM34.5 22.1L40 22.1L40 25.9L34.5 25.9ZM32.8 30.1L36.7 34L34 36.7L30.1 32.8ZM25.9 34.5L25.9 40L22.1 40L22.1 34.5ZM17.9 32.8L14 36.7L11.3 34L15.2 30.1ZM13.5 25.9L8 25.9L8 22.1L13.5 22.1ZM15.2 17.9L11.3 14L14 11.3L17.9 15.2ZM22.1 13.5L22.1 8L25.9 8L25.9 13.5ZM30.1 15.2L34 11.3L36.7 14L32.8 17.9Z", gc: "#fff", n: "Ascenso de temperatura / calor"},
    gra: {f: "#475569", d: HEX, g: "M17 14.5a4.5 4.5 0 1 1 0 9a4.5 4.5 0 1 1 0-9ZM31 14.5a4.5 4.5 0 1 1 0 9a4.5 4.5 0 1 1 0-9ZM24 25.5a4.5 4.5 0 1 1 0 9a4.5 4.5 0 1 1 0-9Z", gc: "#fff", n: "Granizada"},
    nev: {f: "#38bdf8", d: HEX, g: "M9.5 22.1L38.5 22.1L38.5 25.9L9.5 25.9ZM18.4 10.5L32.9 35.6L29.6 37.5L15.1 12.4ZM32.9 12.4L18.4 37.5L15.1 35.6L29.6 10.5Z", gc: "#0c4a6e", n: "Nevada"},
    otr: {f: "#64748b", d: HEX, g: "M21.2 12h5.6l-1 17h-3.6ZM24 31.4a3 3 0 1 1 0 6a3 3 0 1 1 0-6Z", gc: "#fff", n: "Otro fenómeno"},
    fle: {f: "#0f8b8d", d: "M24 3L41 28H29.5V45H18.5V28H7Z", g: "", gc: "#fff", n: "Dirección del viento"},
    ola: {f: "#0369a1", d: HEX, g: onda(13) + onda(22) + onda(31), gc: "#fff", n: "Aviso hidrológico"},
    /* hechos de los demás peligros (motor de hechos): cada familia con su forma — pentágono (fuego), pentágono invertido (sequía), cuadrado redondeado (brote),
       triángulo invertido (accidente, bloqueo o conflicto) y círculo con ondas (sismo) */
    fue: {f: "#e8590c", d: PENT, g: xf(LLAMA, .8, 27), gc: "#fff", n: "Incendio forestal o quema", w: 3.4},
    seq: {f: "#b7791f", d: PENTI, g: SOL, gc: "#fff", n: "Sequía", w: 3.4},
    bio: {f: "#7b2cbf", d: RR, g: VIRUS, gc: "#fff", n: "Brote o alerta epidemiológica", w: 3.4},
    tra: {f: "#e11d48", d: TRII, g: ADMIRA, gc: "#fff", n: "Accidente, bloqueo o conflicto", w: 3.4},
    inu: {f: "#0369a1", d: STAD, g: onda(19) + onda(29), gc: "#fff", n: "Inundación o crecida ocurrida", w: 3.4},
    sis: {f: "#a21caf", d: CIRC, g: ONDAS, gc: "#fff", n: "Sismo", w: 3.4}
  };
  /* color mezclado con blanco ("w") o negro ("b") en proporción t */
  function mez(h, c, t) { var n = parseInt(h.slice(1), 16), v = [n >> 16, (n >> 8) & 255, n & 255], d = c === "w" ? 255 : 0; return "rgb(" + v.map(function (x) { return Math.round(x + (d - x) * t); }).join(",") + ")"; }
  /* color del aro de cada clase (más vivo que el relleno, para leerse sobre vidrio oscuro) */
  var ARO = {sen: "#b79cff", s3: "#34d17a", hosp: "#34d17a", cli: "#5ee0a0", cons: "#a7e8c7", bom: "#ff6b5e", pol: "#6b9bff", der: "#f5a33a", exp: "#ff8a4c", inc: "#ff5d8f", col: "#9aa7b8", dre: "#2fc6dd", ind: "#f0b429", vie: "#2bd4d6", llu: "#6b97ff", fri: "#b197fc", cal: "#ff6fb0", gra: "#a3b1c6", nev: "#8fdcff", otr: "#a3b1c6", fle: "#2bd4d6", ola: "#3fb8f5"};
  ARO.fue = "#ff922b"; ARO.seq = "#e0a63b"; ARO.bio = "#c084fc"; ARO.tra = "#fb7185"; ARO.sis = "#e879f9"; ARO.inu = "#38bdf8";
  function aro(k) { return ARO[k] || ICO[k].f; }
  /* dibuja un ícono en un contexto 2D (figura de 48 u con 6 u de margen): cuerpo de vidrio oscuro, brillo superior, aro de color con halo y glifo blanco */
  function pinta(g, k, s) {
    var I = ICO[k], p = new Path2D(I.d), q = new Path2D(I.g), gr, c = aro(k);
    g.save(); g.scale(s, s); g.translate(6, I.pin ? 2 : 6); g.lineJoin = "round"; g.lineCap = "round";
    g.save(); g.shadowColor = c; g.shadowBlur = 5 * s; g.fillStyle = "rgba(8,16,32,.92)"; g.fill(p); g.restore();
    gr = g.createLinearGradient(0, 3, 0, 45); gr.addColorStop(0, "rgba(36,62,104,.95)"); gr.addColorStop(1, "rgba(7,15,30,.97)"); g.fillStyle = gr; g.fill(p);
    g.save(); g.clip(p); gr = g.createLinearGradient(0, 2, 0, 26); gr.addColorStop(0, "rgba(255,255,255,.26)"); gr.addColorStop(1, "rgba(255,255,255,0)"); g.fillStyle = gr; g.fillRect(0, 0, 48, 28); g.restore();
    g.strokeStyle = c; g.lineWidth = I.w || 3; g.stroke(p);
    g.save(); g.shadowColor = "rgba(0,0,0,.5)"; g.shadowBlur = 1.2 * s; g.shadowOffsetY = .6 * s; g.fillStyle = "#fff"; g.fill(q); g.restore();
    g.restore();
  }
  function icono(map, k) {
    if (map.hasImage("i-" + k)) return;
    var dpr = window.devicePixelRatio || 1, s = dpr >= 1.5 ? 3 : 2, c = document.createElement("canvas"), pin = !!ICO[k].pin; c.width = 60 * s; c.height = (pin ? 52 : 60) * s;
    pinta(c.getContext("2d"), k, s);
    map.addImage("i-" + k, c.getContext("2d").getImageData(0, 0, c.width, c.height), {pixelRatio: s * 2});
  }
  function iconos(map) { Object.keys(ICO).forEach(function (k) { icono(map, k); }); }
  /* el mismo dibujo, en SVG, para leyendas y tablas (el brillo usa un degradado compartido) */
  function defsSvg() {
    if (document.getElementById("mz-defs")) return;
    var d = document.createElement("div"); d.id = "mz-defs"; d.setAttribute("aria-hidden", "true"); d.style.cssText = "position:absolute;width:0;height:0;overflow:hidden";
    d.innerHTML = '<svg width="0" height="0"><defs><linearGradient id="mz-gd" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#243e68"/><stop offset="1" stop-color="#070f1e"/></linearGradient><linearGradient id="mz-gl" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".38"/><stop offset=".6" stop-color="#fff" stop-opacity="0"/></linearGradient></defs></svg>';
    (document.body || document.documentElement).appendChild(d);
  }
  function ico(k, px) {
    var I = ICO[k]; defsSvg();
    return '<svg class="gs" viewBox="-4 -4 56 56" width="' + (px || 16) + '" height="' + (px || 16) + '" aria-hidden="true"><path d="' + I.d + '" fill="url(#mz-gd)" stroke="' + aro(k) + '" stroke-width="' + ((I.w || 3) + .4) + '" stroke-linejoin="round"/><path d="' + I.d + '" fill="url(#mz-gl)"/><path d="' + I.g + '" fill="#fff"/></svg>';
  }
  var BASES = function (osc) { return {
    osm: {t: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"], a: "© colaboradores de OpenStreetMap", z: 19, p: osc ? {"raster-brightness-max": .82, "raster-saturation": -.2} : {}},
    calles2: {t: ["https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}"], a: "© Esri, HERE, Garmin, OpenStreetMap", z: 19, p: osc ? {"raster-brightness-max": .82, "raster-saturation": -.2} : {}},
    topo: {t: ["https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}"], a: "© Esri, HERE, Garmin, OSM", z: 17, p: {}},
    sat: {t: ["https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"], a: "Imagen © Esri, Maxar", z: 17, p: {}}}; };
  /* «calles» = mapa vectorial de OpenFreeMap (base_vec.js): se redibuja nítido a cada acercamiento, con ríos, caminos y nombres.
     Si no carga, cae a OpenStreetMap en imagen («osm»), luego a Esri y por último a relieve; ninguno necesita clave. */
  var VEC = typeof BASEVEC !== "undefined", VIDS = VEC ? BASEVEC.capas(true).map(function (l) { return l.id; }) : [];
  var BK = ["osm", "calles2", "topo", "sat"], SIG = {calles: "osm"}, ALIAS = {osm: "calles", calles2: "calles"};
  function estiloBase(osc) {
    var B = BASES(osc), src = {}, lay = [{id: "bg", type: "background", paint: {"background-color": X.css("--soft") || "#e6ebf2"}}];
    BK.forEach(function (k) { src["b-" + k] = {type: "raster", tiles: B[k].t, tileSize: 256, maxzoom: B[k].z, attribution: B[k].a}; lay.push({id: "b-" + k, type: "raster", source: "b-" + k, paint: B[k].p, layout: {visibility: !VEC && k === "osm" ? "visible" : "none"}}); });
    var st = {version: 8, glyphs: VEC ? BASEVEC.glyphs : "https://tiles.openfreemap.org/fonts/{fontstack}/{range}.pbf", sources: src, layers: lay};
    if (VEC) {
      src.ofm = BASEVEC.fuente;
      BASEVEC.capas(osc).forEach(function (l) { l.layout = l.layout || {}; l.layout.visibility = "visible"; lay.push(l); });
    }
    return st;
  }
  /* id: calles (vectorial) · osm · calles2 · topo · sat · none */
  function baseVis(map, id) {
    BK.forEach(function (k) { map.setLayoutProperty("b-" + k, "visibility", k === id || (!VEC && id === "calles" && k === "osm") ? "visible" : "none"); });
    if (VEC) { VIDS.forEach(function (l) { if (map.getLayer(l)) map.setLayoutProperty(l, "visibility", id === "calles" ? "visible" : "none"); }); map._bvNo = id !== "calles"; if (id === "calles") bvAplica(map); }
  }
  /* ríos y carreteras de la base vectorial: el usuario los activa o apaga desde «Capas» (como los límites). El módulo que dibuja sus propios ríos/vías
     (viasBase/riosBase) sigue pudiendo reemplazarlos; la base solo se ve si el mapa base es «calles». */
  var BVU = {};
  var BVG = {"bv-rios": ["rio", "arroyo", "t-rio", "t-arroyo"], "bv-vias": ["via-min", "via-sec-c", "via-sec", "via-pri-c", "via-pri", "via-aut-c", "via-aut", "riel-c", "riel", "sendero", "t-via", "t-via-menor"]};
  function bvAplica(map) {
    if (!VEC || !map || !map.getLayer) return; var u = BVU;
    Object.keys(BVG).forEach(function (k) { BVG[k].forEach(function (i) {
      var id = BASEVEC.pre + i; if (!map.getLayer(id)) return;
      var tem = k === "bv-vias" && map._viasTem && /^via-(sec|pri|aut)/.test(i);
      map.setLayoutProperty(id, "visibility", !map._bvNo && u[k] !== false && !tem ? "visible" : "none");
    }); });
  }
  /* botones de mapa base + aviso + respaldo en cadena (vectorial → OpenStreetMap → Esri → relieve); o = {av: id del aviso, tool: selector de la barra, msg: qué se muestra igual} */
  function baseControl(map, o) {
    var av = document.getElementById(o.av), st = {act: "calles", ok: {}, err: {}};
    function botones() { return [].slice.call(document.querySelectorAll(o.tool + " button[data-b]")); }
    function pon(id) { st.act = id; baseVis(map, id); botones().forEach(function (z) { z.classList.toggle("on", z.dataset.b === (ALIAS[id] || id)); }); if (id === "none" || st.ok[id] || !st.err[id]) av.hidden = true; }
    /* sinTesela = falló el descriptor de la fuente (TileJSON) y no una tesela suelta: no hay nada más que esperar */
    function fallo(id, sinTesela) {
      if (id !== st.act || st.ok[id]) return; st.err[id] = (st.err[id] || 0) + 1; if (st.err[id] < (sinTesela ? 1 : 4)) return;
      var sig = SIG[id]; if (sig && !st.err[sig]) { pon(sig); return; }
      av.hidden = false; av.innerHTML = 'No se pudo cargar el mapa base (sin conexión con el servidor de mapas o bloqueo de la red). <b>' + (o.msg || "Los municipios y las capas del módulo se muestran igual.") + '</b> <button class="xlink" type="button" id="' + o.av + 'R">Reintentar</button>';
      document.getElementById(o.av + "R").onclick = function () { st.err = {}; st.ok = {}; av.hidden = true; pon("calles"); };
    }
    var idDe = function (e) { var s = e && e.sourceId; return s === "ofm" ? "calles" : s && s.indexOf("b-") === 0 ? s.slice(2) : null; };
    function sinVec() { if (!VEC || !map.getSource("ofm")) return; try { VIDS.forEach(function (l) { if (map.getLayer(l)) map.removeLayer(l); }); map.removeSource("ofm"); } catch (x) { console.warn("MAPAZ " + x.message); } }
    map.on("error", function (e) { var id = idDe(e); if (id) { if (id === "calles" && !e.tile) sinVec(); fallo(id, id === "calles" && !e.tile); } else if (e && e.error) console.warn("MAPAZ " + e.error.message); });
    map.on("data", function (e) { var id = e.tile ? idDe(e) : null; if (id) { st.ok[id] = 1; if (id === st.act) av.hidden = true; } });
    botones().forEach(function (b) { b.onclick = function () { if (b.dataset.b === "none") { baseVis(map, "none"); botones().forEach(function (z) { z.classList.toggle("on", z === b); }); st.act = "none"; av.hidden = true; } else { st.err[b.dataset.b] = 0; pon(b.dataset.b); } }; });
    return {pon: pon, st: st};
  }

  /* límites con jerarquía visual y trazos propios (nada más en el mapa va punteado):
     país = sólida gruesa con halo (la dibuja la base) · departamento = sólida media · municipio = sólida fina. Las tres coinciden porque salen de una sola topología (geo_coherente.py).
     Los ríos son celestes sin trazo, los caminos grises con borde y el ferrocarril «escalerilla»: ver base_vec.js y la leyenda de líneas.
     Requiere las fuentes «dep» y «mun». Los ids «m-l» y «d-l» son los que alternan los paneles de capas. */
  function limites(map, osc) {
    var pais = (T.D || {}).geoPais;
    if (VEC) { BASEVEC.limites(map, osc, undefined, pais); return; }
    var z = function (a, b, c) { return ["interpolate", ["linear"], ["zoom"], 3, a, 7, b, 11, c]; }, K = {limDep: osc ? "#efeaff" : "#1d1440", limMun: osc ? "#c4b8f0" : "#3b2d6b"};
    if (!map.getLayer("m-l")) map.addLayer({id: "m-l", type: "line", source: "mun", paint: {"line-color": K.limMun, "line-width": z(.55, .8, 1.2), "line-opacity": z(.5, .75, .9)}});
    if (!map.getLayer("d-l")) map.addLayer({id: "d-l", type: "line", source: "dep", layout: {"line-join": "round"}, paint: {"line-color": K.limDep, "line-width": z(1.3, 1.9, 2.6), "line-opacity": 1}});
    if (pais && !map.getSource("pais")) map.addSource("pais", {type: "geojson", data: pais});
    if (map.getSource("pais") && !map.getLayer("p-l")) {
      map.addLayer({id: "p-h", type: "line", source: "pais", layout: {"line-cap": "round", "line-join": "round"}, paint: {"line-color": osc ? "rgba(5,10,20,.7)" : "rgba(255,255,255,.75)", "line-width": ["interpolate", ["linear"], ["zoom"], 3, 3.4, 10, 5.6, 16, 9]}});
      map.addLayer({id: "p-l", type: "line", source: "pais", layout: {"line-cap": "round", "line-join": "round"}, paint: {"line-color": osc ? "#f3efff" : "#241a47", "line-width": ["interpolate", ["linear"], ["zoom"], 3, 1.5, 10, 2.8, 16, 4.8]}});
    }
  }
  /* leyenda de líneas (bajo los botones de zoom, plegable): cada trazo del mapa con su significado, con los mismos colores del estilo */
  function leyendaLineas(map, osc) {
    if (map._leyL || typeof maplibregl === "undefined") return;
    var K = VEC ? BASEVEC.colores(osc) : null; if (!K) return;
    if (!document.getElementById("mz-leg-css")) { var st = document.createElement("style"); st.id = "mz-leg-css"; st.textContent = ".mz-leg{font:11.5px/1.25 var(--font,system-ui,sans-serif);background:var(--card,#fff);color:var(--ink,#10233d);border:1px solid var(--line,rgba(120,130,150,.35));border-radius:8px;box-shadow:0 2px 8px rgba(0,0,0,.25);padding:0;margin:6px 10px 0 0!important;max-width:176px;float:right;clear:both}.mz-leg summary{cursor:pointer;padding:5px 9px;font-weight:600;list-style:none;display:flex;justify-content:space-between;gap:8px}.mz-leg summary::-webkit-details-marker{display:none}.mz-leg summary:after{content:'\\25BE';opacity:.6}.mz-leg[open] summary:after{content:'\\25B4'}.mz-leg ul{padding:0 9px 6px!important}"; document.head.appendChild(st); }
    var ctl = {onAdd: function () { var d = document.createElement("details"); d.className = "maplibregl-ctrl mz-leg"; d.open = window.innerWidth > 760; d.innerHTML = "<summary>Líneas del mapa</summary>" + BASEVEC.leyenda(osc); return d; }, onRemove: function () {}};
    map._leyL = ctl; map.addControl(ctl, "top-right");
  }
  /* o: {id, av, tool, bajo(map), alto(map), listo(map), refInfra} */
  var MAPAZ_ULT = null;
  function crear(o) {
    var osc = document.documentElement.getAttribute("data-theme") === "dark", av = document.getElementById(o.av), tool = o.tool;
    var map = new maplibregl.Map({container: o.id, style: estiloBase(osc), bounds: [[-70.2, -23.2], [-56.8, -8.8]], fitBoundsOptions: {padding: 10}, attributionControl: {compact: true}});
    map.addControl(new maplibregl.NavigationControl({showCompass: false}), "top-right"); map.addControl(new maplibregl.ScaleControl({unit: "metric"}), "bottom-right");
    var pop = new maplibregl.Popup({closeButton: false, closeOnClick: false, offset: 10, maxWidth: "300px"}); map._pop = pop;
    map._bc = baseControl(map, {av: o.av, tool: tool}); map._ref = o.refInfra; MAPAZ_ULT = map;
    var arrancado = false;
    function arranca() {
      if (arrancado) return; arrancado = true;
      iconos(map);
      map.addSource("dep", {type: "geojson", data: fc(T.D.geoDep.features)}); map.addSource("mun", {type: "geojson", data: fc(((T.D.geoMun || {}).features) || [])});
      map.addSource("ex", {type: "geojson", data: fc([])}); map.addSource("an", {type: "geojson", data: fc([])});
      map.addLayer({id: "d-f", type: "fill", source: "dep", paint: {"fill-color": "#ffffff", "fill-opacity": osc ? .05 : .03}});
      LUGAR.capa(map);
      if (o.bajo) o.bajo(map);
      map.addLayer({id: "ex-f", type: "fill", source: "ex", paint: {"fill-color": ["case", ["<", ["get", "pob"], 0], "#9aa3b2", ["step", ["get", "pob"], "#c9b8ff", 1000, "#a68cff", 5000, "#8461f0", 20000, "#6338d6", 100000, "#3f1fa3"]], "fill-opacity": .14}});
      capaMalla(map, o.evitar);
      map.addLayer({id: "ex-l", type: "line", source: "ex", paint: {"line-color": osc ? "#ffffff" : "#25165c", "line-width": 1.1, "line-opacity": .75}});
      limites(map, osc); leyendaLineas(map, osc);
      map.addLayer({id: "an-f", type: "fill", source: "an", paint: {"fill-color": "#f26a1b", "fill-opacity": ["match", ["get", "r"], 10, .16, 25, .12, 50, .09, .06]}});
      map.addLayer({id: "an-l", type: "line", source: "an", paint: {"line-color": "#f26a1b", "line-width": 1.6, "line-dasharray": [3, 2]}});
      if (o.alto) o.alto(map);
      capasInfra(map, {ref: o.refInfra});
      map._ok = 1; if (o.listo) o.listo(map);
    }
    map.on("load", arranca);
    /* respaldo: si una fuente del mapa base nunca termina (red bloqueada), 'load' no llega; con el estilo ya leído se dibujan igual las capas del módulo */
    var t0 = setInterval(function () { if (arrancado) { clearInterval(t0); return; } if (map.style && map.style._loaded && !map.getSource("ofm")) { clearInterval(t0); arranca(); } }, 400);
    setTimeout(function () { clearInterval(t0); if (!arrancado && map.style && map.style._loaded) arranca(); }, 9000);
    return map;
  }
  /* ---------- infraestructura: sin agrupar, clasificada por nivel y por escala del mapa ----------
     País: solo tercer nivel e institutos · departamento (zoom ≥ 6,5): + hospitales · municipio (zoom ≥ 9,5): + centros y puestos de salud, bomberos y rescate (≥ 8), policía (≥ 10).
     Los íconos que chocan se esconden (los de mayor prioridad ganan), así nunca se amontonan. */
  var SAL = ["hosp", "cli", "cons"], EME = ["bom", "res", "pol"], INFL = ["inf-s", "inf-s2", "inf-s1", "inf-e", "inf-p"];
  function grupoInf(k) { return EME.indexOf(k) >= 0 ? "e" : "s"; }
  function prioInf(p) { return p.k === "bom" || p.k === "res" ? 1 : p.k === "pol" ? 4 : p.nv === 3 ? 0 : p.nv === 2 ? 2 : 3; }
  function infoFeat(x) { return {type: "Feature", geometry: {type: "Point", coordinates: [x.p.lon, x.p.lat]}, properties: {k: x.p.k, g: grupoInf(x.p.k), nv: x.p.nv || 0, pr: prioInf(x.p), n: x.p.n, d: +x.d.toFixed(1), op: x.p.op, m: x.p.mun, e: x.p.esp}}; }
  function infRefresca(map) {
    if (!map || !map._ok || !map.getSource("inf")) return;
    var on = map._infOn || {s: true, e: true};
    map.getSource("inf").setData(fc((map._infF || []).filter(function (f) { return on[f.properties.g]; })));
  }
  function infData(map, feats) { if (!map) return; map._infF = feats || []; infRefresca(map); }
  function capasInfra(map, o) {
    map._ref = map._ref || o.ref;
    map._ref = o.ref || map._ref; var pop = map._pop || new maplibregl.Popup({closeButton: false, closeOnClick: false, offset: 10, maxWidth: "300px"});
    var tam = function (a, b) { return ["interpolate", ["linear"], ["zoom"], 4, a, 8, (a + b) / 2, 13, b]; };
    var lay = function (id, minz, filtro, img, a, b) { map.addLayer({id: id, type: "symbol", source: "inf", minzoom: minz, filter: filtro, layout: {"icon-image": img, "icon-size": tam(a, b), "icon-anchor": "bottom", "icon-allow-overlap": false, "icon-ignore-placement": false, "icon-padding": 4, "symbol-sort-key": ["get", "pr"]}}); };
    var sal = ["==", ["get", "g"], "s"], nv = function (n) { return ["==", ["get", "nv"], n]; };
    map.addSource("inf", {type: "geojson", data: fc([])});
    lay("inf-s", 0, ["all", sal, nv(3)], "i-s3", .62, 1.05);
    lay("inf-s2", 6.5, ["all", sal, nv(2)], "i-hosp", .5, .86);
    lay("inf-s1", 9.5, ["all", sal, nv(1)], ["match", ["get", "k"], "cons", "i-cons", "i-cli"], .46, .74);
    lay("inf-e", 8, ["all", ["==", ["get", "g"], "e"], ["!=", ["get", "k"], "pol"]], "i-bom", .5, .86);
    lay("inf-p", 10, ["all", ["==", ["get", "g"], "e"], ["==", ["get", "k"], "pol"]], "i-pol", .46, .78);
    INFL.forEach(function (L) {
      map.on("mousemove", L, function (e) {
        var p = e.features[0].properties, r = typeof o.ref === "function" ? o.ref() : (o.ref || "del punto"), niv = +p.nv ? NVN[+p.nv] : "";
        map.getCanvas().style.cursor = "help";
        pop.setLngLat(e.lngLat).setHTML('<div class="pop"><b style="margin:0">' + esc(p.n) + '</b>' + esc(INFN[p.k]) + (niv ? '<br>' + esc(niv) : '') + (p.e && p.e !== "general" ? ' · ' + esc(p.e) : '') + (p.op ? ' · ' + esc(p.op) : '') + (+p.d >= 0 ? '<br>a ' + fmt(+p.d, 1) + ' km ' + esc(r) : '') + (p.m ? (+p.d >= 0 ? ' · ' : '<br>') + esc(p.m) : '') + '<br><i>OpenStreetMap: cobertura incompleta' + (niv ? '; nivel estimado por el nombre' : '') + '</i></div>').addTo(map);
      });
      map.on("mouseleave", L, function () { pop.remove(); map.getCanvas().style.cursor = ""; });
    });
  }
  /* leyenda de infraestructura por nivel (sal / eme = qué grupos están encendidos) */
  function legInfra(sal, eme) {
    var it = function (k, t) { return '<span class="gic">' + ico(k, 20) + t + '</span>'; };
    return '<div class="glg"><b>Infraestructura (OpenStreetMap)</b><div>' +
      (sal ? it("s3", "Tercer nivel e institutos") + it("hosp", "Hospital (2.º nivel)") + it("cli", "Centro de salud / puesto") : "") + (eme ? it("bom", "Bomberos / rescate") + it("pol", "Policía") : "") +
      '<small>Se muestra por escala: <b>país</b> = tercer nivel · <b>departamento</b> (acercar) = + hospitales · <b>municipio</b> (acercar más) = + centros de salud' + (eme ? ', bomberos y policía' : '') + '. El nivel se estima por el nombre (no es el registro oficial del SNIS).</small></div></div>';
  }
  /* escala real de un píxel de satélite: círculo cuyo diámetro mide `m` metros sobre el terreno (a la latitud de Bolivia), nunca menor que `min` px.
     Devuelve la expresión de radio para circle-radius: crece al acercar (cada zoom duplica el tamaño) y no se pierde al alejar. */
  function radioEscala(m, min) {
    var st = [], z, mpp, r;
    for (z = 4; z <= 19; z++) { mpp = 156543.03 * Math.cos(16 * Math.PI / 180) / Math.pow(2, z); r = (m / 2) / mpp; st.push(z, typeof min === "number" ? Math.max(min, r) : ["max", min, r]); }
    return ["interpolate", ["exponential", 2], ["zoom"]].concat(st);
  }

  /* todos los establecimientos y servicios (para el contexto nacional, sin distancia): d = -1 */
  function infTodos(filtro) { return INF.filter(function (p) { return !filtro || filtro(p); }).map(function (p) { return {p: p, d: -1}; }); }
  /* ---------- panel «Capas» dentro del mapa: se parte de la base temática y se añade contexto a pedido ----------
     grupos = [{t, items: [{id, t, on, sw (color del interruptor), v (vista en la que aplica; omitir = siempre)}]}]
     cb(id, activo) se llama al cambiar; devuelve {get, set, vista, abre}. */
  function panelCapas(host, grupos, cb, o) {
    o = o || {}; var E = {}, vista = o.vista || null, ab = o.abierto != null ? o.abierto : (window.innerWidth > 760), SVG = '<svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"><path d="M12 3 3 8l9 5 9-5-9-5Z"/><path d="m3 12.5 9 5 9-5"/><path d="m3 17 9 5 9-5" opacity=".55"/></svg>';
    if (VEC && !grupos._bv) {                                           /* ríos y carreteras opcionales en todos los módulos, junto a departamentos y municipios */
      grupos._bv = 1; var base = grupos.filter(function (g) { return /^Base/.test(g.t); })[0];
      var bvi = [{id: "bv-rios", t: "Ríos y arroyos (mapa base)", on: true, sw: "#38c8ff", h: "Red hídrica del mapa base (OpenStreetMap)"}, {id: "bv-vias", t: "Carreteras y ferrocarril (mapa base)", on: true, sw: "#8b95a7", h: "Red vial del mapa base (OpenStreetMap)"}];
      var propios = grupos.some(function (g) { return g.items.some(function (i) { return i.id === "rio"; }); });      /* el módulo ya ofrece su propia red de ríos: no se repite el botón */
      if (propios) bvi = bvi.filter(function (i) { return i.id !== "bv-rios"; });
      if (base) base.items = base.items.concat(bvi); else grupos.unshift({t: "Mapa base", items: bvi});
    }
    grupos.forEach(function (g) { g.items.forEach(function (i) { E[i.id] = !!i.on; }); });
    function ok(i) { return !i.v || ("|" + i.v + "|").indexOf("|" + vista + "|") >= 0; }
    function pinta() {
      var n = 0; grupos.forEach(function (g) { g.items.forEach(function (i) { if (ok(i) && E[i.id]) n++; }); });
      host.className = "mzc"; host.innerHTML = '<button type="button" class="mzc-h" aria-expanded="' + ab + '">' + SVG + '<b>Capas</b><span class="mzc-n">' + n + ' activas</span><i class="mzc-c' + (ab ? " on" : "") + '"></i></button><div class="mzc-b"' + (ab ? "" : " hidden") + '>' +
        grupos.map(function (g) { var it = g.items.filter(ok); return it.length ? '<div class="mzc-g"><div class="mzc-t">' + g.t + '</div>' + it.map(function (i) { return '<label class="mzc-i" title="' + esc(i.h || i.t) + '"><input type="checkbox" data-c="' + i.id + '"' + (E[i.id] ? " checked" : "") + '><span class="mzc-s" style="--sw:' + (i.sw || "#5fd0ff") + '"></span><span>' + i.t + '</span></label>'; }).join("") + '</div>' : ""; }).join("") + '</div>';
      var mp = o.mapa && o.mapa(); if (mp) mp._padL = ab && window.innerWidth > 900 ? host.offsetWidth + 14 : 0;
      host.querySelector(".mzc-h").onclick = function () { ab = !ab; pinta(); };
      [].forEach.call(host.querySelectorAll("input[data-c]"), function (x) { x.onchange = function () { E[x.dataset.c] = x.checked; pinta(); if (BVG[x.dataset.c]) vis((o.mapa && o.mapa()) || MAPAZ_ULT, x.dataset.c, x.checked); cb(x.dataset.c, x.checked); }; });
    }
    pinta();
    return {get: function (id) { return !!E[id] && (function () { var r = false; grupos.forEach(function (g) { g.items.forEach(function (i) { if (i.id === id && ok(i)) r = true; }); }); return r; })(); }, raw: function (id) { return !!E[id]; },
      set: function (id, on) { E[id] = !!on; pinta(); }, vista: function (v) { vista = v; pinta(); }, abre: function (a) { ab = !!a; pinta(); }};
  }
  /* si el módulo dibuja su propia red hídrica o vial, la base no repite esos trazos (era «raya sobre raya») */
  function riosBase(map, tematicos) {
    if (!VEC || !map.getLayer) return; var o = BASEVEC.opRios(!!tematicos);
    if (map.getLayer(BASEVEC.pre + "rio")) map.setPaintProperty(BASEVEC.pre + "rio", "line-opacity", o.rio);
    if (map.getLayer(BASEVEC.pre + "arroyo")) map.setPaintProperty(BASEVEC.pre + "arroyo", "line-opacity", o.arroyo);
  }
  function viasBase(map, tematicas) {
    if (!VEC) return; map._viasTem = !!tematicas; bvAplica(map);
  }
  function vis(map, id, on) {
    if (!map) return;
    if (id === "vc-l") viasBase(map, on);
    if (BVG[id]) { BVU[id] = !!on; bvAplica(map); return; }
    if (id === "inf-s" || id === "inf-e") { var q = id === "inf-s" ? "s" : "e"; map._infOn = map._infOn || {s: true, e: true}; if (map._infOn[q] !== !!on) { map._infOn[q] = !!on; infRefresca(map); } return; }
    if (map.getLayer(id)) map.setLayoutProperty(id, "visibility", on ? "visible" : "none");
    if (id === "ex-f") { map._pobOn = !!on; if (map.getLayer("pg-f")) map.setLayoutProperty("pg-f", "visibility", on ? "visible" : "none"); }
  }
  /* dibuja la selección: exposición (municipios), anillos e infraestructura */
  function selec(map, E, radios) {
    if (!map || !map._ok) return;
    map._E = E || null;
    map.getSource("ex").setData(fc(E ? E.mu.map(function (x) { return {type: "Feature", geometry: x.m.f.geometry, properties: {pob: x.m.pob == null ? -1 : x.m.pob, n: x.m.n}}; }) : []));
    map.getSource("an").setData(fc(E ? radios.slice().sort(function (a, b) { return b - a; }).map(function (r) { return {type: "Feature", geometry: {type: "Polygon", coordinates: [circulo(E.lat, E.lon, r)]}, properties: {r: r}}; }) : []));
    infData(map, E ? E.C.map(infoFeat) : []);
    pintaMalla(map, E);
  }
  return {iniciar: iniciar, crear: crear, iconos: iconos, ico: ico, ICO: ICO, pinta: pinta, estiloBase: estiloBase, limites: limites, bvAplica: bvAplica, leyendaLineas: leyendaLineas, riosBase: riosBase, viasBase: viasBase, legInfra: legInfra, notaAvisos: notaAvisos, INFL: INFL, nivelSalud: nivelSalud, NVN: NVN, baseVis: baseVis, baseControl: baseControl, capasInfra: capasInfra, infData: infData, infoFeat: infoFeat, radioEscala: radioEscala, SIG: SIG, ALIAS: ALIAS, expo: expo, malla: malla, mallaMun: mallaMun, hayMalla: hayMalla, capaMalla: capaMalla, pintaMalla: pintaMalla, leyendaPob: leyendaPob, notaPob: notaPob, principales: principales, habX: habX, cabHab: cabHab, cerca: cerca, primero: primero, tablaAn: tablaAn, legendaInfra: legendaInfra, selec: selec, vis: vis, hav: hav, circulo: circulo, fc: fc, cen: cen, fmtP: fmtP, fmt: fmt, esc: esc, pron: pron, PRON: PRON, panelCapas: panelCapas, infTodos: infTodos, MG: function () { return MG; }, CAPS: CAPS, nombrePunto: nombrePunto};
})();
