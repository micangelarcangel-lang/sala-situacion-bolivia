/* Utilidades compartidas: formato, mapa SVG, gráficos SVG, carga de datos */
var SALA = (function () {
  var DEPS = ["La Paz", "Cochabamba", "Santa Cruz", "Oruro", "Potosí", "Chuquisaca", "Tarija", "Beni", "Pando"];
  var CAT = ["geológica", "meteorológica", "hidrológica", "climatológica", "biológica", "tecnológica", "antropogénica", "otra"];
  var COLCAT = {"geológica": "#8d6e63", "meteorológica": "#1e88e5", "hidrológica": "#00897b", "climatológica": "#ef6c00", "biológica": "#8e24aa", "tecnológica": "#546e7a", "antropogénica": "#c62828", "otra": "#9e9e9e"};
  var ORIGEN = {eonet: "NASA EONET (satélite)", prensa: "Prensa", reporte: "Reporte oficial (Ministerio de Salud y Deportes)", senamhi: "SENAMHI (oficial)", sismo: "Observatorio San Calixto (oficial)", foco: "NASA FIRMS (satélite)", epidemiologia: "Epidemiología (MSD, OPS/OMS)", modelo: "Modelo meteorológico (pronóstico)", gdacs: "GDACS (ONU/UE)", usgs: "USGS (oficial)"};
  var NIVTXT = ["Verde", "Amarilla", "Naranja", "Roja"];
  function esc(t) { return String(t == null ? "" : t).replace(/[&<>"]/g, function (c) { return {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]; }); }
  function fecha(ms, solo) {
    try { return new Date(ms).toLocaleString("es-BO", {timeZone: "America/La_Paz", day: "2-digit", month: "2-digit", year: "numeric", hour: solo ? undefined : "2-digit", minute: solo ? undefined : "2-digit", hour12: false}); }
    catch (e) { return new Date(ms).toISOString(); }
  }
  function diaKey(ms) { try { return new Date(ms).toLocaleDateString("en-CA", {timeZone: "America/La_Paz"}); } catch (e) { return new Date(ms).toISOString().slice(0, 10); } }
  /* Cuándo es un hecho. La hora de la última nota que lo menciona no es la del hecho: si viene de antes, se dice desde cuándo. */
  function diaMes(ms) { try { return new Date(ms).toLocaleDateString("es-BO", {day: "numeric", month: "short", timeZone: "America/La_Paz"}).replace(".", ""); } catch (e) { return new Date(ms).toISOString().slice(5, 10); } }
  function hace(ms) { var h = (Date.now() - ms) / 36e5; return h < 1 ? "hace menos de 1 h" : h < 48 ? "hace " + Math.round(h) + " h" : "hace " + Math.round(h / 24) + " días"; }
  function viene(ini, ult) { return !!ini && (ult || ini) - ini > 20 * 36e5; }
  function cuando(ini, ult) { return viene(ini, ult) ? "desde el " + diaMes(ini) + " · última nota " + hace(ult) : hace(ult || ini); }
  function badgeNivel(e) {
    if (e.nivel === null || e.nivel === undefined) return '<span class="badge bn">Sin nivel</span>';
    return '<span class="badge b' + e.nivel + '">' + NIVTXT[e.nivel] + '</span>';
  }
  function badgeOrigen(e) { return e.oficial ? '<span class="badge bo">Fuente oficial</span>' : (e.origen === "modelo" ? '<span class="badge bn">Pronóstico de modelo</span>' : '<span class="badge bp">Prensa · preliminar</span>'); }
  function urlOk(u) { return /^https?:\/\//i.test(u || "") ? u : ""; }
  /* ---------- carga instantánea ----------
     Al abrir, la Sala muestra de inmediato lo último que este navegador ya descargó (Cache API) y consulta la red en segundo plano.
     Si algo cambió: la página se recarga sola (ya con lo nuevo, también instantáneo) mientras nadie la haya tocado; si ya se está usando,
     aparece el aviso «Datos nuevos · Actualizar». La primera visita en un navegador espera a la red, como siempre.
     Si cambia la forma de algún archivo de datos, se sube el número de CACHE para descartar lo guardado. */
  var CACHE = "sala-datos-v1", T0 = Date.now(), SEGUNDO = 0, CAMBIO = 0, TOCADO = false;
  ["pointerdown", "keydown", "wheel", "touchmove"].forEach(function (ev) { window.addEventListener(ev, function () { TOCADO = true; }, {passive: true, once: true}); });
  var EN_RED = {};   /* una sola descarga por archivo cuando varias partes de la página lo piden a la vez (el menú y la portada pedían los 6 MB de eventos por separado) */
  function red(ruta) {
    if (EN_RED[ruta]) return EN_RED[ruta];
    var p = EN_RED[ruta] = fetch(ruta + "?t=" + Date.now(), {cache: "no-store"}).then(function (r) { if (!r.ok) { var e = new Error(ruta + " " + r.status); e.red = true; throw e; } return typeof r.text === "function" ? r.text() : r.json().then(function (j) { return JSON.stringify(j); }); });   /* r.json() solo si el entorno no ofrece text() (p. ej. el cálculo diario del índice de riesgo en Node) */
    setTimeout(function () { if (EN_RED[ruta] === p) delete EN_RED[ruta]; }, 20e3);
    return p;
  }
  function guardar(c, ruta, texto) { try { c.put(ruta, new Response(texto, {headers: {"content-type": "application/json"}})).catch(function () {}); } catch (e) {} }
  function hayNuevo() {
    var antes = 0; try { antes = +sessionStorage.getItem("sala_recarga") || 0; } catch (e) {}
    if (!TOCADO && Date.now() - T0 < 90e3 && Date.now() - antes > 120e3) { try { sessionStorage.setItem("sala_recarga", String(Date.now())); } catch (e) {} location.reload(); return; }
    if (document.getElementById("salaNuevo")) return;
    var b = document.createElement("button"); b.id = "salaNuevo"; b.type = "button"; b.textContent = "Datos nuevos · Actualizar";
    b.style.cssText = "position:fixed;left:50%;bottom:18px;transform:translateX(-50%);z-index:9999;background:#1f6feb;color:#fff;border:0;border-radius:24px;padding:10px 20px;font:700 14px Inter,system-ui,sans-serif;box-shadow:0 6px 24px rgba(0,0,0,.4);cursor:pointer";
    b.onclick = function () { location.reload(); }; document.body.appendChild(b);
  }
  function cargar(ruta) {
    var directo = function () { return red(ruta).then(JSON.parse); };
    if (!window.caches) return directo();
    return caches.open(CACHE).then(function (c) {
      return c.match(ruta, {ignoreVary: true}).then(function (hit) {
        if (!hit) return red(ruta).then(function (t) { guardar(c, ruta, t); return JSON.parse(t); });
        return hit.text().then(function (guardado) {
          SEGUNDO++;
          red(ruta).then(function (t) { if (t !== guardado) { guardar(c, ruta, t); CAMBIO++; } }).catch(function () {}).then(function () { if (--SEGUNDO === 0 && CAMBIO) hayNuevo(); });
          return JSON.parse(guardado);
        });
      });
    }).catch(function (e) { if (e && e.red) throw e; return directo(); });
  }

  /* ---------- mapa SVG de Bolivia ---------- */
  var LON0 = -69.7, LON1 = -57.4, LAT0 = -22.95, LAT1 = -9.6, K = 100, SX = Math.cos(16 * Math.PI / 180);
  function px(lon) { return (lon - LON0) * SX * K; }
  function py(lat) { return (LAT1 - lat) * K; }
  function mapaSVG(geo, opts) {
    opts = opts || {};
    var W = Math.round((LON1 - LON0) * SX * K), H = Math.round((LAT1 - LAT0) * K), s = '<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + esc(opts.titulo || "Mapa de Bolivia") + '" style="width:100%;height:auto;background:var(--bg);border:1px solid var(--line);border-radius:8px">';
    (geo || []).forEach(function (d) {
      var sel = opts.resaltar && opts.resaltar.indexOf(d.n) >= 0, fill = opts.relleno ? opts.relleno(d.n) : (sel ? "#f6c77a" : "var(--card)");
      var p = d.r.map(function (ring) { return "M" + ring.map(function (c) { return px(c[0]).toFixed(1) + "," + py(c[1]).toFixed(1); }).join("L") + "Z"; }).join("");
      s += '<path d="' + p + '" fill="' + fill + '" stroke="#6b7686" stroke-width="1.4" fill-rule="evenodd"><title>' + esc(d.n) + (opts.titulo_dep ? " — " + esc(opts.titulo_dep(d.n)) : "") + '</title></path>';
    });
    (geo || []).forEach(function (d) {
      var xs = [], ys = [], mx = 0, best = null; d.r.forEach(function (r) { var a = 0; r.forEach(function (c) { a++; }); if (a > mx) { mx = a; best = r; } });
      if (!best) return; var cx = 0, cy = 0; best.forEach(function (c) { cx += px(c[0]); cy += py(c[1]); }); cx /= best.length; cy /= best.length;
      s += '<text x="' + cx.toFixed(0) + '" y="' + cy.toFixed(0) + '" text-anchor="middle" font-size="19" class="mut" style="font-style:italic">' + esc(d.n.toUpperCase()) + '</text>';
      if (opts.etiqueta_dep) { var t = opts.etiqueta_dep(d.n); if (t) s += '<text x="' + cx.toFixed(0) + '" y="' + (cy + 26).toFixed(0) + '" text-anchor="middle" font-size="24" font-weight="700">' + esc(t) + '</text>'; }
    });
    (opts.puntos || []).forEach(function (p) {
      if (p.lat == null || p.lon == null) return;
      s += '<circle cx="' + px(p.lon).toFixed(1) + '" cy="' + py(p.lat).toFixed(1) + '" r="' + (p.r || 9) + '" fill="' + (p.color || "#c62828") + '" fill-opacity="' + (p.op || .85) + '" stroke="#fff" stroke-width="2"><title>' + esc(p.t || "") + '</title></circle>';
    });
    return s + '</svg>';
  }

  /* ---------- gráficos SVG ---------- */
  function barrasH(items, opts) {
    opts = opts || {}; if (!items.length) return '<p class="nota">Sin datos para graficar.</p>';
    var max = Math.max.apply(null, items.map(function (i) { return i.v; })) || 1, h = 22, W = 520, L = opts.izq || 130, s = '<svg viewBox="0 0 ' + W + ' ' + (items.length * h + 6) + '" style="width:100%;height:auto">';
    items.forEach(function (it, k) {
      var w = Math.max(1, (W - L - 50) * it.v / max), y = k * h + 3;
      s += '<text x="' + (L - 6) + '" y="' + (y + 14) + '" text-anchor="end" font-size="11.5">' + esc(it.n) + '</text><rect x="' + L + '" y="' + y + '" width="' + w.toFixed(1) + '" height="16" rx="3" fill="' + (it.c || "#0b5cab") + '"/><text x="' + (L + w + 5).toFixed(1) + '" y="' + (y + 13) + '" font-size="11.5" font-weight="700">' + it.v + '</text>';
    });
    return s + '</svg>';
  }
  function serieDiaria(dias, cats, colores, opts) {
    /* dias: [{d:'2026-10-24', c:{cat:n}}] apilado */
    opts = opts || {}; if (!dias.length) return '<p class="nota">Sin datos para graficar.</p>';
    var W = 560, H = 190, L = 30, B = 34, T = 10, n = dias.length, bw = Math.max(4, Math.min(34, (W - L - 8) / n - 3));
    var tot = dias.map(function (d) { return cats.reduce(function (a, c) { return a + (d.c[c] || 0); }, 0); }), max = Math.max.apply(null, tot) || 1;
    var s = '<svg viewBox="0 0 ' + W + ' ' + H + '" style="width:100%;height:auto">';
    (max < 4 ? Array.apply(null, Array(max + 1)).map(function (_, i) { return i / max; }) : [0, .5, 1]).forEach(function (f) { var y = T + (H - T - B) * (1 - f); s += '<line x1="' + L + '" x2="' + (W - 4) + '" y1="' + y + '" y2="' + y + '" stroke="var(--line)"/><text x="' + (L - 4) + '" y="' + (y + 4) + '" text-anchor="end" font-size="11" class="mut">' + Math.round(max * f) + '</text>'; });
    dias.forEach(function (d, i) {
      var x = L + 6 + i * ((W - L - 12) / n), y = H - B;
      cats.forEach(function (c) { var v = d.c[c] || 0; if (!v) return; var hh = (H - T - B) * v / max; y -= hh; s += '<rect x="' + x.toFixed(1) + '" y="' + y.toFixed(1) + '" width="' + bw + '" height="' + hh.toFixed(1) + '" fill="' + (colores[c] || "#999") + '"><title>' + esc(d.d + " · " + c + ": " + v) + '</title></rect>'; });
      if (n <= 16 || i % Math.ceil(n / 12) === 0) s += '<text x="' + (x + bw / 2).toFixed(1) + '" y="' + (H - B + 13) + '" text-anchor="middle" font-size="11" class="mut">' + esc(d.d.slice(5)) + '</text>';
    });
    return s + '</svg>';
  }
  function leyenda(cats, colores) { return '<div class="nota" style="margin-top:4px">' + cats.map(function (c) { return '<span style="display:inline-block;width:10px;height:10px;background:' + colores[c] + ';border-radius:2px;margin:0 4px 0 10px"></span>' + esc(c); }).join("") + '</div>'; }
  function descargar(nombre, contenido, tipo) { var b = new Blob([contenido], {type: tipo}), a = document.createElement("a"); a.href = URL.createObjectURL(b); a.download = nombre; document.body.appendChild(a); a.click(); setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 500); }
  function csv(filas) {
    var cab = ["id", "fecha_hora_La_Paz", "origen", "categoria", "titulo", "nivel", "oficial", "lugar", "departamentos", "lat", "lon", "fuente", "url", "cifras", "detalle"];
    var q = function (v) { v = v == null ? "" : String(v); return /[",\n;]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; };
    return "﻿" + [cab.join(",")].concat(filas.map(function (e) { return [e.id, fecha(e.ts), e.origen, e.categoria, e.titulo, e.nivel_txt, e.oficial ? "sí" : "no", e.lugar, (e.departamentos || []).join("; "), e.lat == null ? "" : e.lat, e.lon == null ? "" : e.lon, e.fuente, e.url, JSON.stringify(e.cifras || {}), (e.detalle || "").slice(0, 600)].map(q).join(","); })).join("\r\n");
  }
  /*TRI:inicio — la escala y la regla de triangulación son UNA: se definen en triangulacion.py y una prueba comprueba que este bloque coincide con ella*/
  var TRI = {
    niveles: ["Alta", "Media", "Baja"], umbralAlta: 3, umbralMedia: 2,
    regla: "Alta: 3 o más fuentes independientes · Media: 2 · Baja: 1. Fuente independiente = un medio distinto (varios medios con el mismo titular de agencia cuentan una vez, y un medio con dos nombres también) o una familia de fuente distinta (oficial nacional, satélite, internacional, modelo).",
    color: {Alta: "#2e9e5b", Media: "#f5b700", Baja: "#8896ab"},      // relleno de gráficos y marcas
    texto: {Alta: "#1b8a4e", Media: "#b7791f", Baja: "#6b7a90"},      // texto y bordes (contraste sobre fondo claro y oscuro)
    queEs: {Alta: "3 o más fuentes independientes respaldan el hecho.", Media: "2 fuentes independientes lo respaldan.", Baja: "Una sola fuente por ahora: no significa que sea falso, sino que aún no lo respalda otra."},
    familias: ["Oficial nacional", "Satélite", "Internacional", "Modelo", "Prensa"],
    familiaDe: {"reporte": "Oficial nacional", "senamhi": "Oficial nacional", "sismo": "Oficial nacional", "epidemiologia": "Oficial nacional", "foco": "Satélite", "eonet": "Internacional", "gdacs": "Internacional", "usgs": "Internacional", "modelo": "Modelo", "sequia": "Modelo", "caudal": "Modelo", "prensa": "Prensa"}
  };
  TRI.familia = function (origen) { return TRI.familiaDe[origen] || "Otra"; };
  TRI.nivel = function (n) { return n >= TRI.umbralAlta ? "Alta" : n >= TRI.umbralMedia ? "Media" : "Baja"; };
  /*TRI:fin*/
  var URL_PEDIR = "https://script.google.com/macros/s/AKfycbzxWSLP0Vz_vJdugCpOngN-uYVsTEwW9b64phK1Q-xdmLJwiUhGhrUHqLp3srPE5sP0/exec?pedir=1";
  /* búsqueda que perdona: sin tildes y, si se pide, con una o dos letras cambiadas («insendio», «siguencoma») */
  function llano(t) { return String(t || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^a-z0-9]+/g, " ").trim(); }
  function distancia(a, b, m) { var la = a.length, lb = b.length, d = [], i, j, c; if (Math.abs(la - lb) > m) return m + 1; for (i = 0; i <= la; i++) d[i] = [i]; for (j = 1; j <= lb; j++) d[0][j] = j;
    for (i = 1; i <= la; i++) for (j = 1; j <= lb; j++) { c = a[i - 1] === b[j - 1] ? 0 : 1; d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + c); if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) d[i][j] = Math.min(d[i][j], d[i - 2][j - 2] + 1); }
    return d[la][lb]; }
  function coincide(txt, q, aprox) {
    var t = llano(txt), ws = llano(q).split(" ").filter(function (w) { return w.length >= 3; }), tk;
    if (!ws.length) return t.indexOf(llano(q)) >= 0;
    return ws.every(function (w) {
      var r = w.length > 5 && w.slice(-1) === "s" ? w.slice(0, -1) : w, m = r.length >= 9 ? 2 : 1;
      if (t.indexOf(r) >= 0) return true;
      if (!aprox || r.length < 5) return false;
      tk = tk || t.split(" ");
      return tk.some(function (x) { return x.length >= 4 && (distancia(x, r, m) <= m || distancia(x.slice(0, r.length), r, m) <= m); });
    });
  }
  /* informes redactados por IA (uno por suceso) sobre lo buscado; si no hay coincidencia exacta, la parecida */
  function informesIA(q, dep) {
    return cargar("expedientes.json").then(function (j) {
      var L = Object.keys(j.expedientes || {}).map(function (k) { return j.expedientes[k]; }).filter(function (e) { return e.informe && (!dep || (e.deps || []).indexOf(dep) >= 0); }).sort(function (a, b) { return b.ultima - a.ultima; });
      var txt = function (e) { return [e.titulo_informe, e.titulo, (e.lugares || []).join(" "), (e.deps || []).join(" ")].join(" "); };
      if (q) { var ex = L.filter(function (e) { return coincide(txt(e), q); }); L = ex.length ? ex : L.filter(function (e) { return coincide(txt(e), q, true); }); }
      if (!L.length) return "";
      return '<div style="margin:8px 0 4px"><b>Redactados por IA</b> <span class="nota">un informe por suceso, con cada cifra citada</span></div><ul style="margin:0 0 10px 18px;padding:0">' + L.slice(0, 8).map(function (e) {
        return '<li style="margin:5px 0"><a href="expediente.html?id=' + encodeURIComponent(e.id) + '">' + esc(e.titulo_informe || e.titulo) + '</a> <span class="nota">' + esc((e.deps || []).join(", ")) + " · " + fecha(e.ultima, true) + "</span></li>"; }).join("") + "</ul>";
    }).catch(function () { return ""; });
  }
  return {coincide: coincide, informesIA: informesIA, DEPS: DEPS, CAT: CAT, COLCAT: COLCAT, ORIGEN: ORIGEN, NIVTXT: NIVTXT, esc: esc, fecha: fecha, diaKey: diaKey, diaMes: diaMes, viene: viene, cuando: cuando, badgeNivel: badgeNivel, badgeOrigen: badgeOrigen, urlOk: urlOk, cargar: cargar,
    mapaSVG: mapaSVG, barrasH: barrasH, serieDiaria: serieDiaria, leyenda: leyenda, descargar: descargar, csv: csv, URL_PEDIR: URL_PEDIR, TRI: TRI};
})();
