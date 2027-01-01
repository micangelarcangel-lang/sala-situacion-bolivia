/* Hechos en curso: lista y capa de mapa comunes a todos los módulos de tipo de evento.
   Los hechos los produce el motor único (motor_hechos.py → hechos.json): un clasificador de aprendizaje automático decide el tipo de peligro y si la nota
   es un hecho ocurrido (no una alerta, una prevención ni una nota informativa); las notas del mismo hecho se agrupan; se triangula con avisos oficiales,
   sensores, satélite y modelos; y se calcula la prioridad. Aquí solo se muestran, igual en todos los módulos.
   Se monta solo: envuelve EVI.panel(), que cada módulo ya llama al dibujar su página. */
var HECHOS = (function () {
  "use strict";
  var S = window.SALA, DIA = 864e5, REPO = "micangelarcangel-lang/sala-situacion-bolivia";
  var NOMT = {"geológica": "Geológica", "meteorológica": "Meteorológica", "hidrológica": "Hidrológica", "climatológica": "Climatológica", "biológica": "Biológica", "tecnológica": "Tecnológica", "antropogénica": "Antropogénica"};
  var TRI = S.TRI;      // una sola escala de confianza (Alta/Media/Baja) y una sola regla: la misma de eventos, módulos, avisos e informes (lib.js ↔ triangulacion.py)
  var NIVC = {"Roja": "#d7263d", "Naranja": "#f26a1b", "Amarilla": "#f5b700", "Verde": "#1b8a4e"};
  var DATA = null, TIPO = "", MAP = null, ST = {per: 1, nc: "am", todos: true, mapa: true, lista: false}, VIS = [], PUESTA = false;
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]; }); }
  function dec(t) { var x = document.createElement("textarea"); x.innerHTML = String(t || ""); return x.value.replace(/ /g, " ").replace(/\s+/g, " ").trim(); }
  function hace(ms) { var h = (Date.now() - ms) / 36e5; return h < 1 ? "hace menos de 1 h" : h < 48 ? "hace " + Math.round(h) + " h" : "hace " + Math.round(h / 24) + " días"; }
  function fch(ms) { try { return new Date(ms).toLocaleDateString("es-BO", {day: "2-digit", month: "short", timeZone: "America/La_Paz"}); } catch (e) { return ""; } }
  function fmt(n) { return Number(n).toLocaleString("es-BO"); }
  function chip(t, c, tit) { return '<span class="hx-chip" style="--c:' + c + '"' + (tit ? ' title="' + esc(tit) + '"' : "") + ">" + t + "</span>"; }
  function css() {
    if (document.getElementById("hx-css")) return;
    var l = document.createElement("link"); l.id = "hx-css"; l.rel = "stylesheet"; l.href = "hechos.css?v=20261227a"; document.head.appendChild(l);
  }
  function ico(k, px) { try { return window.MAPAZ && MAPAZ.ICO && MAPAZ.ICO[k] ? MAPAZ.ico(k, px) : ""; } catch (e) { return ""; } }
  function corto(l) { return String(l || "").split(",")[0]; }
  function lugar(h) {
    if (h.lus && h.lus.length > 1) { var m = h.lus.map(corto); return m.slice(0, -1).join(", ") + " y " + m[m.length - 1] + " (" + String(h.lus[0]).split(",").pop().trim() + ")"; }
    var p = []; if (h.lu) p.push(h.lu); else if (h.d && h.d.length) p.push(h.d.join(", ") + " (departamento)"); return p.join(" · ") || "Bolivia"; }

  function filtra() {
    var lim = Date.now() - ST.per * DIA;
    return (DATA.hechos || []).filter(function (h) {
      if (TIPO && h.t !== TIPO) return false;
      if ((h.tu || 0) < lim) return false;
      if (ST.nc === "a" && h.nc !== "Alta") return false;
      if (ST.nc === "am" && h.nc === "Baja" && h.pr < 25) return false;
      return true;
    });
  }
  function urlCorr(h) {
    var cu = "id: " + h.id + "\ntitulo: " + dec(h.ti) + "\ntipo_actual: " + h.t + "\n\ntipo_correcto: \nestado_correcto: \n\nEscriba el tipo correcto (geológica, meteorológica, hidrológica, climatológica, biológica, tecnológica, antropogénica o ninguno) y, si hace falta, el estado (ocurrido, alerta, prevencion u opinion). El modelo aprende de esta corrección.";
    return "https://github.com/" + REPO + "/issues/new?title=" + encodeURIComponent("Corrección de clasificación") + "&body=" + encodeURIComponent(cu);
  }
  function impacto(h) {
    var p = [];
    var cx = h.cx || {};
    if (h.fal) p.push((cx.fal ? "hasta " : "") + h.fal + " fallecido" + (h.fal > 1 ? "s" : "")); if (h.her) p.push((cx.her ? "hasta " : "") + h.her + " herido" + (h.her > 1 ? "s" : ""));
    if (h.atr) p.push(h.atr + " atrapados");
    if (h.fam) p.push((cx.fam ? "hasta " : "") + fmt(h.fam) + " familias"); if (h.dec) p.push("declaratoria de desastre");
    return p;
  }
  function chips(h) {
    var o = [chip("Confianza " + (h.nc || "Baja").toLowerCase(), TRI.texto[h.nc] || TRI.texto.Baja, (TRI.queEs[h.nc] || TRI.queEs.Baja) + " (" + (h.fi || 1) + " fuente" + (h.fi === 1 ? "" : "s") + " independiente" + (h.fi === 1 ? "" : "s") + ")")];
    if (h.nt) { var k = Object.keys(NIVC).filter(function (n) { return h.nt.indexOf(n) === 0; })[0]; if (k) o.push(chip(esc(h.nt.length > 34 ? k + " (prelim.)" : h.nt), NIVC[k], "Nivel estimado por el sistema; no es un nivel oficial")); }
    impacto(h).forEach(function (t) { o.push(chip(t, "#475569")); });
    o.push(chip(h.of ? "reporte oficial" : h.m + (h.m === 1 ? " medio" : " medios"), h.of ? "#1d4ed8" : "#64748b", h.n + " nota(s) de prensa agrupadas; " + (h.fi || 1) + " fuente(s) independiente(s)"));
    (h.co || []).forEach(function (c) { o.push(chip("✓ " + esc(c.r), "#0f766e", "Fuente independiente en la misma zona y fechas: " + (c.t || ""))); });
    return o.join("");
  }
  var NOMCF = {fal: "Fallecidos", her: "Heridos", fam: "Familias afectadas", atr: "Atrapados"};
  function hora(ms) { try { return new Date(ms).toLocaleString("es-BO", {day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit", hour12: false, timeZone: "America/La_Paz"}).replace(",", ""); } catch (e) { return ""; } }
  function difieren(h) {
    if (!h.cx) return "";
    return '<div class="hx-dif"><b>Las fuentes no coinciden</b>' + Object.keys(NOMCF).filter(function (k) { return h.cx[k]; }).map(function (k) {
      return "<div><span>" + NOMCF[k] + ":</span> " + h.cx[k].map(function (x) { return "<em><b>" + fmt(x[0]) + "</b> " + esc(x[1]) + " · " + hora(x[2]) + "</em>"; }).join(" ") + "</div>";
    }).join("") + "</div>";
  }
  var EXP = {};
  function fila(h, i) {
    var u = h.u && /^https?:\/\//.test(h.u) ? ' <a class="hx-u" target="_blank" rel="noopener" href="' + esc(h.u) + '" title="Abrir la nota">nota ↗</a>' : "";
    return '<li class="hx-r" data-k="' + esc(h.k) + '"><span class="hx-ic">' + ico(h.ic, 26) + '</span><div class="hx-b"><div class="hx-t">' + esc(dec(h.ti)) + u + '</div>' +
      '<div class="hx-m">' + esc(lugar(h)) + ' · ' + hace(h.tu) + (h.tu - h.ts > 36e5 * 20 ? " · activo desde " + fch(h.ts) : "") + '</div><div class="hx-c">' + chips(h) + '</div>' + difieren(h) + '</div>' +
      '<div class="hx-a">' + (EXP[h.id] ? '<a class="hx-exp" href="expediente.html?id=' + encodeURIComponent(EXP[h.id]) + '" title="Informe único del suceso, con la fuente de cada cifra">Ver informe</a>' : "") + (h.la != null && h.lu ? '<button type="button" class="hx-ver" data-k="' + esc(h.k) + '">Ver en el mapa</button>' : "") + '<a class="hx-mal" target="_blank" rel="noopener" href="' + esc(urlCorr(h)) + '" title="Si el tipo o el estado están mal, corríjalo: el modelo aprende">¿Mal clasificado?</a></div></li>';
  }
  function revisar() {
    var r = (DATA.revisar || []).filter(function (x) { return !TIPO || x.t === TIPO || x.alt === TIPO; }).slice(0, 6);
    if (!r.length) return "";
    return '<details class="hx-rev"><summary>Ayude al modelo a aprender: ' + r.length + ' nota(s) dudosa(s) de este tipo</summary><ul>' + r.map(function (x) {
      return "<li><span>" + esc(dec(x.ti)) + '</span><em>el modelo duda entre ' + esc(x.t) + " y " + esc(x.alt) + ' (' + Math.round(x.pt * 100) + ' %)</em><a target="_blank" rel="noopener" href="' + esc(urlCorr({id: x.id, ti: x.ti, t: x.t})) + '">Corregir</a></li>';
    }).join("") + "</ul></details>";
  }
  function pie() {
    var m = DATA.modelo || {}, q = m.calidad || {}, t = q.tipo && q.tipo.exactitud, e = q.estado && q.estado.exactitud;
    return '<div class="hx-f">Detectado por un clasificador de aprendizaje automático entrenado con ' + (m.entrenamiento && m.entrenamiento.gold != null ? fmt(m.entrenamiento.gold + (m.entrenamiento.correcciones || 0)) : "cientos de") + ' titulares revisados' +
      (t != null ? " (acierta el tipo en " + Math.round(t * 100) + " % y el estado en " + Math.round((e || 0) * 100) + " % en validación cruzada)" : "") + '. Confianza: ' + esc(TRI.regla) + ' Información preliminar de prensa y fuentes abiertas: el nivel es estimado y la ubicación es la del lugar nombrado en la nota. Actualizado ' + hace(DATA.generado) + '.</div>';
  }
  function pastilla(h) {
    var c = TRI.texto[h.nc] || TRI.texto.Baja, im = impacto(h);
    return '<button type="button" class="hx-p" data-k="' + esc(h.k) + '" style="--c:' + c + '" title="' + esc(dec(h.ti) + " — confianza " + (h.nc || "Baja").toLowerCase()) + '"><span class="hx-ic">' + ico(h.ic, 24) + '</span><span class="hx-pt"><b>' + esc(h.lus && h.lus.length > 1 ? corto(h.lus[0]) + " y " + (h.lus.length - 1) + " más" : (h.lu || (h.d && h.d[0]) || "Bolivia")) + '</b><small>' +
      hace(h.tu).replace("hace ", "") + (im.length ? " · " + esc(im[0]) : "") + "</small></span></button>";
  }
  function render() {
    var box = document.getElementById("hxBox"); if (!box || !DATA) return;
    VIS = filtra().sort(function (a, b) { return b.pr - a.pr || b.tu - a.tu; });
    var na = VIS.filter(function (h) { return h.nc === "Alta"; }).length, nm = VIS.filter(function (h) { return h.nc === "Media"; }).length;
    var lista = ST.lista ? VIS : [];
    box.className = "card hx" + (ST.lista ? " hx-abierta" : "");
    box.innerHTML = '<div class="hx-h"><span class="hx-tt">' + ico(VIS[0] ? VIS[0].ic : "otr", 20) + ' Hechos en curso · ' + (NOMT[TIPO] || "") + '</span><span class="hx-n"><b>' + VIS.length + '</b> en ' + (ST.per === 1 ? "las últimas 24 h" : ST.per + " días") + ' · <span style="color:' + TRI.texto.Alta + '">' + na + ' con confianza alta</span> · <span style="color:' + TRI.texto.Media + '">' + nm + ' media</span></span>' +
      '<div class="hx-ctl"><label>Período <select id="hxPer">' + [1, 7, 14, 30].map(function (d) { return '<option value="' + d + '"' + (d === ST.per ? " selected" : "") + ">" + (d === 1 ? "24 horas" : d + " días") + "</option>"; }).join("") + '</select></label>' +
      '<label>Mostrar <select id="hxCf"><option value="am"' + (ST.nc === "am" ? " selected" : "") + '>Confianza alta y media</option><option value="a"' + (ST.nc === "a" ? " selected" : "") + '>Solo confianza alta</option><option value="t"' + (ST.nc === "t" ? " selected" : "") + '>Todos</option></select></label>' +
      '<label class="hx-sw"><input type="checkbox" id="hxMapa"' + (ST.mapa ? " checked" : "") + '> En el mapa</label><button type="button" class="hx-mas" id="hxLista">' + (ST.lista ? "Ocultar detalle" : "Ver detalle") + '</button></div></div>' +
      (VIS.length ? '<div class="hx-tira">' + VIS.slice(0, 14).map(pastilla).join("") + "</div>" : '<div class="hx-v">Sin hechos de este tipo con este filtro. Pruebe «Todos» o un período más largo.</div>') +
      (ST.lista ? '<div class="hx-det"><ul class="hx-l">' + lista.map(fila).join("") + "</ul>" + revisar() + pie() + "</div>" : "");
    var $ = function (i) { return document.getElementById(i); };
    $("hxPer").onchange = function () { ST.per = +this.value; render(); capa(); };
    $("hxCf").onchange = function () { ST.nc = this.value; render(); capa(); };
    $("hxMapa").onchange = function () { ST.mapa = this.checked; vis(); };
    $("hxLista").onclick = function () { ST.lista = !ST.lista; render(); };
    [].forEach.call(box.querySelectorAll(".hx-p"), function (b) { b.onclick = function () { volar(b.dataset.k); }; });
    [].forEach.call(box.querySelectorAll(".hx-ver"), function (b) { b.onclick = function () { volar(b.dataset.k); }; });
  }

  /* ---------- mapa ---------- */
  function feats() {
    return {type: "FeatureCollection", features: VIS.filter(function (h) { return h.la != null && h.lo != null && (h.lu || (h.d && h.d.length)); }).map(function (h) {
      return {type: "Feature", geometry: {type: "Point", coordinates: [h.lo, h.la]}, properties: {k: h.k, ic: "i-" + h.ic, z: .78 + h.pr / 100 * .5, pr: h.pr}};
    })};
  }
  var NOMI = {sis: "Sismo", der: "Derrumbe", llu: "Lluvia", gra: "Granizo", vie: "Viento", fri: "Frío", cal: "Calor", inu: "Inundación o riada", fue: "Incendio forestal", seq: "Sequía", bio: "Salud", exp: "Explosión", inc: "Incendio", col: "Colapso", dre: "Derrame", ind: "Incidente industrial", tra: "Tránsito", otr: "Otro"};
  function leyendaMapa() {   /* solo los íconos que de verdad están en el mapa */
    if (!MAP || !MAP.getContainer) return; var c = MAP.getContainer(), el = c.querySelector(".hx-ley"), vistos = [];
    feats().features.forEach(function (f) { var k = f.properties.ic.slice(2); if (vistos.indexOf(k) < 0) vistos.push(k); });
    if (!ST.mapa || !vistos.length) { if (el) el.remove(); return; }
    if (!el) { el = document.createElement("div"); el.className = "hx-ley"; c.appendChild(el); }
    el.innerHTML = "<b>Hechos · " + (ST.per === 1 ? "24 h" : ST.per + " días") + "</b>" + vistos.map(function (k) { return "<span>" + ico(k, 18) + (NOMI[k] || k) + "</span>"; }).join("");
  }
  function porK(k) { return VIS.filter(function (h) { return h.k === k; })[0]; }
  function poner(m) {
    if (!m || m.__hx) return; m.__hx = true;
    var pop = new maplibregl.Popup({closeButton: false, closeOnClick: false, offset: 14, maxWidth: "320px"});
    function arma() {
      try {
        if (window.MAPAZ && MAPAZ.iconos) MAPAZ.iconos(m);
        if (!m.getSource("hx")) m.addSource("hx", {type: "geojson", data: feats()});
        if (!m.getLayer("hx-c")) m.addLayer({id: "hx-c", type: "symbol", source: "hx", layout: {"icon-image": ["get", "ic"], "icon-size": ["interpolate", ["linear"], ["zoom"], 4, ["*", .75, ["get", "z"]], 8, ["*", 1., ["get", "z"]], 11, ["*", 1.3, ["get", "z"]]], "icon-allow-overlap": true, "icon-ignore-placement": true, "symbol-sort-key": ["-", 100, ["get", "pr"]], visibility: ST.mapa ? "visible" : "none"}});
      } catch (e) { /* el mapa aún no tiene estilo: se reintenta en el siguiente evento */ }
    }
    arma(); leyendaMapa(); m.on("styledata", function () { if (!m.getLayer("hx-c")) arma(); });
    m.on("mousemove", "hx-c", function (e) {
      var h = porK(e.features[0].properties.k); if (!h) return; m.getCanvas().style.cursor = "pointer";
      pop.setLngLat(e.features[0].geometry.coordinates).setHTML('<div class="hx-pop"><b>' + esc(dec(h.ti)) + "</b><div>" + esc(lugar(h)) + " · " + hace(h.tu) + '</div><div class="hx-c">' + chips(h) + "</div>" + (h.cx ? "<div>Las cifras no coinciden entre fuentes: vea el detalle.</div>" : "") + "</div>").addTo(m);
    });
    m.on("mouseleave", "hx-c", function () { pop.remove(); m.getCanvas().style.cursor = ""; });
    m.on("click", "hx-c", function (e) { resalta(e.features[0].properties.k); });
  }
  function capa() { try { if (MAP && MAP.getSource("hx")) MAP.getSource("hx").setData(feats()); leyendaMapa(); } catch (e) { /* sin mapa */ } }
  function vis() { try { if (MAP && MAP.getLayer("hx-c")) MAP.setLayoutProperty("hx-c", "visibility", ST.mapa ? "visible" : "none"); leyendaMapa(); } catch (e) { /* sin mapa */ } }
  function resalta(k) {
    var el = document.querySelector('.hx-r[data-k="' + k + '"]');
    if (!el) { ST.todos = true; render(); el = document.querySelector('.hx-r[data-k="' + k + '"]'); }
    if (el) { el.scrollIntoView({behavior: "smooth", block: "center"}); el.classList.add("hx-on"); setTimeout(function () { el.classList.remove("hx-on"); }, 2400); }
  }
  function volar(k) { var h = porK(k); if (!h) return; if (!MAP || h.la == null || h.lo == null) { ST.lista = true; render(); resalta(k); return; }   // sin ubicación no se mueve el mapa (iría al océano)
    try { MAP.flyTo({center: [h.lo, h.la], zoom: Math.max(MAP.getZoom(), 8.5), duration: 900}); var c = MAP.getContainer(); c.scrollIntoView({behavior: "smooth", block: "center"}); } catch (e) { /* sin mapa */ } }
  function buscaMapa(n) {
    if (window.HECHOS_SIN_CAPA) return;   // la página ya dibuja sus propios puntos de hechos
    var ms = []; try { ms = window.RVISTA && RVISTA.mapas ? RVISTA.mapas() : []; } catch (e) { ms = []; }
    var m = ms.filter(function (x) { var id = x.getContainer().id || ""; return /map$/i.test(id) && !x.__hx; })[0];
    if (m) { MAP = m; if (m.isStyleLoaded && m.isStyleLoaded()) poner(m); else { m.once("load", function () { poner(m); }); setTimeout(function () { poner(m); }, 4000); } return; }
    if (n < 60) setTimeout(function () { buscaMapa(n + 1); }, 500);
  }

  function montar(tipo) {
    if (!tipo || tipo === "salud" || PUESTA || window.HECHOS_SIN_PANEL) return; TIPO = tipo;
    var app = document.getElementById("app"); if (!app) return; PUESTA = true; css();
    var box = document.createElement("section"); box.className = "card hx"; box.id = "hxBox"; box.innerHTML = '<div class="hx-v">Cargando hechos…</div>';
    /* franja delgada justo debajo de las tarjetas de indicadores y antes del mapa: el mapa y los gráficos siguen siendo lo primero que se ve */
    var cp = app.querySelector(".cpul") || app.querySelector(".kpis"), mp = app.querySelector('[id$="Map"],[id$="map"]'), top = cp || mp;
    while (top && top.parentNode !== app) top = top.parentNode;       // bloque de primer nivel que contiene los indicadores (o el mapa)
    app.insertBefore(box, top ? (cp ? top.nextSibling : top) : app.firstChild);
    var exp = fetch("expedientes_indice.json?t=" + Date.now(), {cache: "no-store"}).then(function (r) { return r.ok ? r.json() : {}; }).catch(function () { return {}; });
    fetch("hechos.json?t=" + Date.now(), {cache: "no-store"}).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }).then(function (d) {
      DATA = d; render(); buscaMapa(0); setTimeout(capa, 600);
      exp.then(function (x) {   /* los hechos que ya tienen expediente muestran el enlace a su informe */
        EXP = x || {};
        if (Object.keys(EXP).length) render();
      });
    }).catch(function () { box.innerHTML = '<div class="hx-v">La lista de hechos aún no está disponible: se genera en la próxima actualización automática.</div>'; });
  }
  /* se engancha a EVI.panel, que cada módulo ya llama al dibujar su página */
  (function () {
    try {
      if (window.EVI && !EVI.__hx) { var p = EVI.panel; EVI.panel = function (id, tipo) { try { montar(tipo); } catch (e) { /* no debe impedir el resto del módulo */ } return p.apply(EVI, arguments); }; EVI.__hx = true; }
    } catch (e) { /* sin evidencia: el módulo funciona igual */ }
  })();
  return {montar: montar, datos: function () { return DATA; }, estado: ST};
})();
