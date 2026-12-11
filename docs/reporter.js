/* Reporte a la carta (RT).
   1) panel(): al pie de las fichas de departamento y municipio. Ofrece el reporte por defecto o «Armar mi reporte»: se eligen las amenazas
      (riesgo integrado y cada amenaza del perfil) y las partes (resumen, mapa, antecedentes históricos, indicadores, situación actual, fuentes y método).
   2) render(): dibuja la hoja A4 en reporte.html?terr=1&… con SOLO lo elegido. Reutiliza el mismo cálculo de la ficha (TERR.api, PRF) y las mismas
      tarjetas de indicadores (IG, modo «informe»: gráficos estáticos en SVG con su fuente).
   Una sola definición de partes y amenazas para el panel, la dirección (URL) y la hoja; parse() y url() no tocan el DOM (se prueban en node). */
var RT = (function () {
  "use strict";
  var DIA = 864e5, RI = "ri";
  var PARTES = [
    ["res", "Resumen del territorio", "población, superficie, servicios de salud y respuesta"],
    ["mapa", "Mapa", "mapa de riesgo y mapa de cada amenaza elegida"],
    ["his", "Antecedentes históricos", "registros de desastres por amenaza: meses, años y tipos"],
    ["ind", "Indicadores", "índice de riesgo y señales actuales de cada amenaza"],
    ["act", "Situación actual", "eventos y avisos SENAMHI del período"],
    ["met", "Fuentes y método", "anexo con fuentes, método y límites"]
  ];
  var CLAVES = PARTES.map(function (p) { return p[0]; });
  var PERS = [["7", "7 días"], ["30", "30 días"], ["90", "90 días"], ["365", "12 meses"]];
  var PRESETS = [["Completo", CLAVES], ["Mapa y antecedentes", ["mapa", "his", "met"]], ["Solo indicadores", ["res", "ind", "met"]]];

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]; }); }
  function lista(t) { return String(t == null ? "" : t).split(",").map(function (x) { return x.trim(); }).filter(function (x, i, a) { return x && a.indexOf(x) === i; }); }

  /* ───────── dirección del reporte (sin DOM) ───────── */
  /* src: URLSearchParams o texto; ids: amenazas válidas (si se da, se descartan las desconocidas). Sin partes → todas. */
  function parse(src, ids) {
    var P = src && typeof src.get === "function" ? src : new URLSearchParams(src || "");
    var sec = lista(P.get("sec")).filter(function (k) { return CLAVES.indexOf(k) >= 0; });
    sec = sec.length ? CLAVES.filter(function (k) { return sec.indexOf(k) >= 0; }) : CLAVES.slice();
    var hz = lista(P.get("hz")); if (ids) hz = hz.filter(function (k) { return ids.indexOf(k) >= 0; });
    var per = P.get("per"); if (!PERS.some(function (x) { return x[0] === per; })) per = "30";
    return {d: P.get("dep") || "", mn: P.get("mun") || "", sec: sec, hz: hz, per: per, tit: (P.get("tit") || "").replace(/\s+/g, " ").trim().slice(0, 120), nota: (P.get("nota") || "").trim().slice(0, 600)};
  }
  function url(o) {
    var q = ["terr=1", "dep=" + encodeURIComponent(o.d)];
    if (o.mn) q.push("mun=" + encodeURIComponent(o.mn));
    q.push("sec=" + o.sec.join(","), "hz=" + o.hz.map(encodeURIComponent).join(","), "per=" + o.per);
    if (o.tit) q.push("tit=" + encodeURIComponent(o.tit));
    if (o.nota) q.push("nota=" + encodeURIComponent(o.nota));
    return "reporte.html?" + q.join("&");
  }
  function hay(o, k) { return o.sec.indexOf(k) >= 0; }
  function necesitaHz(o) { return hay(o, "mapa") || hay(o, "his") || hay(o, "ind"); }
  /* qué pide y qué no pide el reporte, en palabras (sirve al panel y a la hoja) */
  function dicho(o, nomHz) {
    var si = [], no = [];
    PARTES.forEach(function (p) { (hay(o, p[0]) ? si : no).push(p[1].toLowerCase()); });
    return {amenazas: o.hz.map(function (k) { return nomHz[k] || k; }), incluye: si, excluye: no};
  }

  /* ───────── estilos del panel ───────── */
  function css() {
    if (document.getElementById("rt-css")) return;
    var s = document.createElement("style"); s.id = "rt-css";
    s.textContent = ".rtp .rt-modos{display:grid;gap:10px;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));margin:10px 0}" +
      ".rt-modo{display:flex;gap:10px;align-items:flex-start;border:1px solid var(--line,#d5dbe5);border-radius:12px;padding:11px 13px;cursor:pointer;background:var(--card,#fff)}" +
      ".rt-modo input{margin-top:3px;flex:none}.rt-modo span{display:flex;flex-direction:column;gap:2px}.rt-modo small{color:var(--mut,#5b6678);font-size:12px;line-height:1.4}" +
      ".rt-modo:has(input:checked){border-color:var(--brand2,#1d6fb8);box-shadow:0 0 0 2px rgba(29,111,184,.2)}" +
      ".rt-cols{display:grid;gap:14px;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));margin-top:6px}" +
      ".rt-fs{border:1px solid var(--line,#d5dbe5);border-radius:12px;padding:8px 12px 10px;margin:0;min-width:0}" +
      ".rt-fs legend{font-size:11.5px;font-weight:800;text-transform:uppercase;letter-spacing:.05em;color:var(--mut,#5b6678);padding:0 6px}" +
      ".rt-q{display:flex;gap:6px;flex-wrap:wrap;margin:2px 0 6px}.rt-lst{display:grid;gap:2px}" +
      ".rt-it{display:flex;gap:9px;align-items:flex-start;font-size:13px;line-height:1.35;padding:4px 2px;cursor:pointer}.rt-it input{margin-top:2px;flex:none}" +
      ".rt-it small{display:block;color:var(--mut,#5b6678);font-size:11.5px;line-height:1.35}.rt-it .rt-sc{margin-left:auto;font-size:11.5px;font-weight:800;white-space:nowrap}" +
      ".rt-mas{display:grid;gap:12px;grid-template-columns:minmax(150px,210px) minmax(0,1fr);margin-top:12px;align-items:end}@media(max-width:620px){.rt-mas{grid-template-columns:minmax(0,1fr)}}" +
      ".rt-w{display:block}.rt-w input,.rt-w textarea,.rt-mas select{width:100%;box-sizing:border-box;margin-top:3px;font:inherit;font-size:13px;padding:7px 9px;border:1px solid var(--line,#d5dbe5);border-radius:8px;background:var(--card,#fff);color:inherit}" +
      ".rt-foot{display:flex;gap:14px;align-items:center;justify-content:space-between;flex-wrap:wrap;margin-top:14px;border-top:1px solid var(--line,#d5dbe5);padding-top:12px}" +
      ".rt-sum{font-size:12.5px;line-height:1.5;flex:1 1 320px;min-width:0}.rt-sum b{font-weight:700}.rt-sum .rt-no{color:var(--mut,#5b6678)}.rt-sum .rt-av{color:#b45309;font-weight:700}" +
      "a.btn.dis{opacity:.45;pointer-events:none}";
    document.head.appendChild(s);
  }

  /* ───────── panel de armado ───────── */
  function panel(host, T, d, m) {
    css();
    var P = PRF.perfil(T, d, m), nom = m ? m.n + " (" + d + ")" : d, mn = m ? m.n : "", S = SALA;
    var top = P.hz.filter(function (x) { return x.score > 0; }).slice(0, 3).map(function (x) { return x.id; });
    var ST = {hz: [RI].concat(top), sec: CLAVES.slice()};
    var NOM = {}; NOM[RI] = "Riesgo integrado"; P.hz.forEach(function (x) { NOM[x.id] = x.n; });
    var items = '<label class="rt-it"><input type="checkbox" data-hz="' + RI + '"><span><b>Riesgo integrado (todas las amenazas)</b><small>índice 0–10: amenaza × vulnerabilidad × falta de capacidad de respuesta</small></span></label>' +
      P.hz.map(function (x) { return '<label class="rt-it"><input type="checkbox" data-hz="' + x.id + '"><span><b>' + esc(x.n) + '</b><small>' + esc(x.why[0] || "sin antecedentes ni señales actuales") + '</small></span><span class="rt-sc" style="color:' + x.c + '" title="Relevancia 0–100 en este territorio">' + x.score + '/100</span></label>'; }).join("");
    var partes = PARTES.map(function (p) { return '<label class="rt-it"><input type="checkbox" data-sec="' + p[0] + '"><span><b>' + p[1] + '</b><small>' + p[2] + '</small></span></label>'; }).join("");
    var h = '<section class="card noimp rtp" id="rtPanel"><h2>Reporte PDF de ' + esc(nom) + '</h2><div class="cap">Elija el reporte por defecto o arme el suyo con las partes que necesite. Se abre una vista previa; allí use «Imprimir» y, en la ventana de impresión, «Guardar como PDF».</div>' +
      '<div class="rt-modos" role="radiogroup" aria-label="Tipo de reporte">' +
      '<label class="rt-modo"><input type="radio" name="rtm" value="def" checked><span><b>Reporte por defecto</b><small>Contexto, mapa de riesgo, situación actual y antecedentes de ' + esc(nom) + '.</small></span></label>' +
      '<label class="rt-modo"><input type="radio" name="rtm" value="arm"><span><b>Armar mi reporte</b><small>Elija las amenazas y las partes: mapa, antecedentes históricos, indicadores…</small></span></label></div>' +
      '<div class="rt-def mb-g"><label class="nota">Período <select id="rpPer"><option value="7">7 días</option><option value="30" selected>30 días</option><option value="90">90 días</option><option value="365">12 meses</option><option value="400">Todo el historial</option></select></label>' +
      '<label class="nota">Tipo <select id="rpCat"><option value="">Todos los eventos</option>' + S.CAT.slice(0, 7).map(function (c) { return '<option>' + c + '</option>'; }).join("") + '</select></label></div>' +
      '<div class="rt-arm" id="rtArm" hidden><div class="rt-cols">' +
      '<fieldset class="rt-fs"><legend>1. Amenazas</legend><div class="rt-q"><button type="button" class="btn s" data-q="top">Las más relevantes</button><button type="button" class="btn s" data-q="all">Todas</button><button type="button" class="btn s" data-q="none">Ninguna</button></div><div class="rt-lst">' + items + '</div></fieldset>' +
      '<fieldset class="rt-fs"><legend>2. Partes del reporte</legend><div class="rt-q">' + PRESETS.map(function (p, i) { return '<button type="button" class="btn s" data-p="' + i + '">' + p[0] + '</button>'; }).join("") + '</div><div class="rt-lst">' + partes + '</div></fieldset></div>' +
      '<div class="rt-mas"><label class="nota">Período de la situación actual<select id="rtPer">' + PERS.map(function (x) { return '<option value="' + x[0] + '"' + (x[0] === "30" ? " selected" : "") + '>' + x[1] + '</option>'; }).join("") + '</select></label>' +
      '<label class="nota rt-w">Título (opcional)<input id="rtTit" maxlength="120" placeholder="Si lo deja vacío se arma solo"></label></div>' +
      '<label class="nota rt-w" style="margin-top:10px">Nota para el reporte (opcional)<textarea id="rtNota" rows="2" maxlength="600" placeholder="Aparece al inicio del reporte"></textarea></label></div>' +
      '<div class="rt-foot"><div class="rt-sum" id="rtSum" aria-live="polite"></div><a class="btn p" id="rpGo" href="#">Generar reporte (PDF)</a></div></section>';
    host.innerHTML = h;
    var $ = function (q) { return host.querySelector(q); }, $$ = function (q) { return [].slice.call(host.querySelectorAll(q)); };
    function marca() { $$("input[data-hz]").forEach(function (i) { i.checked = ST.hz.indexOf(i.getAttribute("data-hz")) >= 0; }); $$("input[data-sec]").forEach(function (i) { i.checked = ST.sec.indexOf(i.getAttribute("data-sec")) >= 0; }); }
    function lee() {
      ST.hz = $$("input[data-hz]").filter(function (i) { return i.checked; }).map(function (i) { return i.getAttribute("data-hz"); });
      ST.sec = CLAVES.filter(function (k) { return $("input[data-sec=" + k + "]").checked; });
    }
    function pinta() {
      var arm = $("input[name=rtm]:checked").value === "arm", a = $("#rpGo"), sum = $("#rtSum"), def = $(".rt-def");
      $("#rtArm").hidden = !arm; def.hidden = arm;
      if (!arm) {
        var c = $("#rpCat").value; a.href = "reporte.html?dep=" + encodeURIComponent(d) + (mn ? "&mun=" + encodeURIComponent(mn) : "") + "&per=" + $("#rpPer").value + (c ? "&cat=" + encodeURIComponent(c) : "");
        a.classList.remove("dis"); a.removeAttribute("aria-disabled"); sum.innerHTML = "Reporte por defecto: contexto del territorio, mapa de riesgo, antecedentes y situación de " + esc($("#rpPer").selectedOptions[0].textContent.toLowerCase()) + (c ? " (solo eventos de tipo " + esc(c) + ")" : "") + ".";
        return;
      }
      lee();
      var o = {d: d, mn: mn, sec: ST.sec, hz: ST.hz, per: $("#rtPer").value, tit: $("#rtTit").value.replace(/\s+/g, " ").trim(), nota: $("#rtNota").value.trim()}, z = dicho(o, NOM), falta = "";
      if (!o.sec.length) falta = "Elija al menos una parte del reporte.";
      else if (necesitaHz(o) && !o.hz.length) falta = "Para el mapa, los antecedentes y los indicadores elija al menos una amenaza (o el riesgo integrado).";
      sum.innerHTML = (falta ? '<span class="rt-av">' + falta + '</span><br>' : "") +
        (o.hz.length ? "<b>Amenazas:</b> " + z.amenazas.map(esc).join("; ") + ".<br>" : "") + "<b>Incluye:</b> " + (z.incluye.length ? z.incluye.join(", ") : "nada") + '.<br><span class="rt-no"><b>No incluye:</b> ' + (z.excluye.length ? z.excluye.join(", ") : "nada") + ".</span>";
      a.classList.toggle("dis", !!falta); if (falta) { a.setAttribute("aria-disabled", "true"); a.href = "#"; } else { a.removeAttribute("aria-disabled"); a.href = url(o); }
    }
    marca(); pinta();
    host.addEventListener("change", pinta); host.addEventListener("input", pinta);
    host.addEventListener("click", function (e) {
      var b = e.target.closest ? e.target.closest("button") : null; if (!b) return;
      if (b.hasAttribute("data-q")) { var q = b.getAttribute("data-q"); ST.hz = q === "none" ? [] : q === "all" ? [RI].concat(P.hz.map(function (x) { return x.id; })) : [RI].concat(top); marca(); pinta(); }
      else if (b.hasAttribute("data-p")) { ST.sec = PRESETS[+b.getAttribute("data-p")][1].slice(); marca(); pinta(); }
    });
    $("#rpGo").addEventListener("click", function (e) { if (this.classList.contains("dis")) e.preventDefault(); });
  }

  /* ───────── hoja del reporte ───────── */
  function mezcla(a, b, t) {
    function c(h) { h = h.replace("#", ""); return [0, 2, 4].map(function (i) { return parseInt(h.substr(i, 2), 16); }); }
    var x = c(a), y = c(b); return "#" + [0, 1, 2].map(function (i) { var v = Math.round(x[i] + (y[i] - x[i]) * t); return (v < 16 ? "0" : "") + v.toString(16); }).join("");
  }
  /* caja de dibujo de los mapas en la hoja (px): rótulos y bordes se calculan para verse a este tamaño */
  var DISP = {w: 400, h: 520, letra: 10};
  function leyHtml(t, ley) { return '<div class="leyh"><b>' + esc(t) + '</b>' + ley.map(function (q) { return '<div class="leyi"><i' + (q[2] ? ' class="' + q[2] + '"' : "") + ' style="background:' + q[0] + '"></i>' + esc(q[1]) + '</div>'; }).join("") + '</div>'; }
  function topHtml(t, L, unid, f) {
    if (!L.length) return "";
    return '<div class="leyh"><b>' + esc(t) + '</b><ol class="mtop">' + L.map(function (z) { return '<li' + (z.sel ? ' class="sel"' : "") + '>' + esc(z.n) + '<span>' + f(z.v) + (unid ? " " + unid : "") + '</span></li>'; }).join("") + '</ol></div>';
  }
  function bloqueMapa(svg, ley, top, nota) { return '<div class="mapu"><div class="mapg"><div class="mapw">' + svg + '</div><div class="mapl">' + ley + top + '</div></div><p class="nota">' + nota + '</p></div>'; }
  /* mapa de riesgo integrado */
  function mapaRi(T, d, m) {
    var A = TERR.api, I = A.indices(T), NV = A.NIVR, f = A.fmt, svg = A.svgMapa(T, d, m, {sinLey: true, disp: DISP});
    var ley = NV.map(function (q, i) { return [q[2], q[1] + " (" + (i ? NV[i - 1][0] : 0) + "–" + (i === 4 ? 10 : q[0]) + ")"]; });
    var sv = m ? leyHtml("Servicios dentro del municipio", [["#1f9d55", "Establecimiento de salud", "c"], ["#1f5fbf", "Policía", "c"], ["#d7263d", "Bomberos / rescate", "t"]]) : "";
    var L = (T.DEP[d] || []).map(function (z) { return {n: z.n, v: I[z.k].R, sel: !!(m && m.k === z.k)}; }).sort(function (a, b) { return b.v - a.v; }), top = L.slice(0, 6);
    if (m) { var sm = L.filter(function (z) { return z.sel; })[0]; if (sm && top.indexOf(sm) < 0) top.push(sm); }
    return {svg: svg, ley: leyHtml("Nivel de riesgo (relativo)", ley) + sv, top: topHtml("Municipios con mayor riesgo en " + d, top, "", function (v) { return f(v, 1); })};
  }
  /* mapa de una amenaza: municipios coloreados por el número de registros históricos (DesInventar); incendios: focos de calor; sismos: epicentros */
  function mapaHz(T, d, m, x) {
    var A = TERR.api, esFoco = x.id === "incendio", cn = {};
    function cuenta(z) { if (cn[z.k] == null) cn[z.k] = esFoco ? z.foc : PRF.recs(T, z.d, z).filter(function (r) { return x.hz.ev.indexOf(r[2]) >= 0; }).length; return cn[z.k]; }
    var mx = 0; (T.DEP[d] || []).forEach(function (z) { mx = Math.max(mx, cuenta(z)); });
    var nb = Math.max(1, Math.min(4, mx)), br = []; if (mx > 0) for (var i = 1; i <= nb; i++) { var b = Math.ceil(mx * i / nb); if (br.indexOf(b) < 0) br.push(b); }
    function clase(v) { for (var k = 0; k < br.length; k++) if (v <= br[k]) return k; return br.length - 1; }
    function col(v) { return v <= 0 ? "#eef2f7" : mezcla("#f3f5f9", x.c, .22 + .78 * (clase(v) + 1) / br.length); }
    var unid = esFoco ? "focos" : "registros", ley = [["#eef2f7", "Sin " + unid]];
    br.forEach(function (b, k) { var a = k ? br[k - 1] + 1 : 1; ley.push([mezcla("#f3f5f9", x.c, .22 + .78 * (k + 1) / br.length), (a === b ? a : a + "–" + b) + " " + unid]); });
    var pts = [];
    if (esFoco) { ley.push(["#d6501a", "Foco de calor (punto)"]); (T.focos || []).forEach(function (p) { pts.push({lat: p[0], lon: p[1], r: 2.4, c: "#d6501a"}); }); }
    if (x.id === "sismo") { ley.push(["#2a7fd1", "Sismo (tamaño = magnitud)"]); ((T.D.sismos_oficiales || {}).sismos || []).forEach(function (q) { if (q.lat != null && q.lon != null) pts.push({lat: q.lat, lon: q.lon, r: 3 + 1.6 * (q.mag || 0), c: "#2a7fd1"}); }); }
    var svg = A.svgMapa(T, d, m, {fill: function (z) { return col(cuenta(z)); }, sinLey: true, serv: false, pts: pts, disp: DISP});
    var L = (T.DEP[d] || []).map(function (z) { return {n: z.n, v: cuenta(z), sel: !!(m && m.k === z.k)}; }).sort(function (a, b) { return b.v - a.v; }), top = L.filter(function (z) { return z.v > 0; }).slice(0, 6);
    if (m) { var sm = L.filter(function (z) { return z.sel; })[0]; if (sm && top.indexOf(sm) < 0) top.push(sm); }
    return {svg: svg, ley: leyHtml(esFoco ? "Focos de calor por municipio" : "Registros históricos por municipio", ley), top: topHtml(esFoco ? "Municipios con más focos" : "Municipios con más registros", top, "", A.fmt)};
  }
  function notaMapa(T, x) {
    if (x.id === "incendio") return "Color = focos de calor detectados por satélite (NASA FIRMS, VIIRS) en cada municipio en los últimos " + T.dias.length + " días; los puntos son las detecciones. Un foco no equivale a un incendio confirmado.";
    var t = "Color = número de registros históricos de esta amenaza (" + x.hz.ev.join(", ").toLowerCase() + ") en cada municipio, DesInventar 1970–2015, con subregistro. El municipio abierto tiene borde oscuro; los vecinos aparecen atenuados.";
    return x.id === "sismo" ? t + " Los círculos azules son sismos localizados por el Observatorio San Calixto (tamaño = magnitud)." : t;
  }
  function evDe(e, x) {   /* el evento del sistema corresponde a la amenaza x */
    var o = e.origen;
    if (o === "foco") return x.id === "incendio"; if (o === "sismo") return x.id === "sismo"; if (o === "caudal") return x.id === "inund"; if (o === "sequia") return x.id === "sequia";
    var t = ((e.titulo || "") + " " + (e.detalle || "") + " " + (e.fenomeno || "")).toLowerCase();
    return !!(x.hz.al && x.hz.al.test(t)) || x.hz.ev.some(function (n) { return t.indexOf(n.toLowerCase()) >= 0; });
  }
  function suma(L, k) { return L.reduce(function (s, x) { return s + (x[k] || 0); }, 0); }
  var HIST = /-(mes|anio|tipo|rank)$/;

  function render(D, P, H) {
    var app = document.getElementById("app"), S = SALA;
    document.documentElement.setAttribute("data-theme", "light");
    return TERR.cargar().then(function (T) {
      var A = TERR.api, f = A.fmt, ids = [RI].concat(PRF.HZ.map(function (z) { return z.id; })), o = parse(P, ids), m = o.mn ? T.M[o.d + "|" + o.mn] : null;
      if (!T.DEP[o.d] || (o.mn && !m)) { app.innerHTML = '<div class="hoja vacio"><b>No se encontró el territorio solicitado.</b><br>Vuelva a la ficha y genere el reporte de nuevo.</div>'; return; }
      if (!o.hz.length) o.hz = [RI];
      var Pf = PRF.perfil(T, o.d, m), HX = Pf.hz.filter(function (x) { return o.hz.indexOf(x.id) >= 0; }), ri = o.hz.indexOf(RI) >= 0, nom = m ? m.n + " (" + o.d + ")" : o.d;
      var L = m ? [m] : T.DEP[o.d], tareas = [], n = 0, ahora = Date.now();
      var NOM = {}; NOM[RI] = "Riesgo integrado"; Pf.hz.forEach(function (x) { NOM[x.id] = x.n; });
      function h2(t) { return '<h2>' + (++n) + '. ' + t + '</h2>'; }
      function aviso(e) { return '<p class="nota">No se pudo generar esta parte (' + esc(e && e.message) + '). El resto del reporte sigue completo.</p>'; }
      function porQue(x) { return '<p class="nota pq" style="margin:0 0 4px"><b>Por qué aparece:</b> ' + PRF.why(x) + '.</p>'; }
      function host(id, specs) { tareas.push({id: id, specs: specs}); return '<div class="igi" id="' + id + '"></div>'; }
      var tit = o.tit || (nom + " · " + (HX.length ? HX.map(function (x) { return x.s; }).join(", ") + (ri ? " y riesgo integrado" : "") : "Riesgo integrado"));
      var dz = dicho(o, NOM), num = "REPORTE TERRITORIAL N.º " + S.diaKey(ahora).replace(/-/g, "");
      document.title = "Reporte — " + tit;
      var h = '<div class="hoja">' + H.hdr("REPORTE TERRITORIAL", num) + '<h1>' + esc(tit) + '</h1><div class="sub">' + (m ? "Municipio de " + esc(o.d) + " · " : "Departamento · ") + "Amenazas: " + dz.amenazas.map(esc).join("; ") + " · Partes: " + dz.incluye.join(", ") + '.</div>';
      if (o.nota) h += '<div class="caja" style="margin:8px 0;white-space:pre-wrap"><b>Nota:</b> ' + esc(o.nota) + '</div>';

      /* 1) resumen del territorio */
      if (hay(o, "res")) { h += h2("Resumen del territorio"); try {
        var av = A.avisosT(T, o.d, m), ant = m ? A.antM(T, m.k) : A.antD(T, o.d), pob = suma(L, "pob"), km2 = suma(L, "km2"), nE = L.reduce(function (s, z) { return s + z.est.length; }, 0), nB = L.reduce(function (s, z) { return s + z.bom.length + z.res.length; }, 0), nP = L.reduce(function (s, z) { return s + z.pol.length; }, 0), nF = suma(L, "foc");
        var c8;
        if (m) { var ce = A.centroM(m), hp = m.est.some(A.esHosp) ? null : A.cercano(T.est, ce[0], ce[1], A.esHosp); c8 = H.kpi("Hospital más cercano", m.est.some(A.esHosp) ? "En el municipio" : hp ? "≈" + Math.round(hp.km) + " km" : "sin dato", hp ? esc(String(hp.p[2] || "").slice(0, 34)) : "línea recta desde el centro", "#2e7d32"); }
        else c8 = H.kpi("Municipios", L.length, "del departamento", "#546e7a");
        h += '<div class="meta4">' + H.kpi("Habitantes", f(pob), "INE · proyección " + A.anio, "#1d6fb8") + H.kpi("Superficie", f(km2) + " km²", f(pob / km2, 1) + " hab/km²", "#0aa3a3") + H.kpi("Salud (OSM)", nE, "establecimientos registrados", "#2e7d32") + H.kpi("Bomberos/rescate · policía", nB + " · " + nP, "OSM, cobertura incompleta", "#c62828") +
          H.kpi("Focos de calor", f(nF), "últimos " + T.dias.length + " días (VIIRS)", "#ef6c00") + H.kpi("Avisos SENAMHI", av.length, "vigentes hoy", "#f5b700") + H.kpi("Desastres históricos", f(ant.n), f(ant.m) + " fallecidos · DesInventar", "#7e63c9") + c8 + '</div>';
        if (!m) { var gr = L.slice().sort(function (a, b) { return (b.pob || 0) - (a.pob || 0); }).slice(0, 3); h += '<p style="margin:0">Los municipios más poblados son ' + gr.map(function (z) { return esc(z.n) + " (" + f(z.pob) + " hab.)"; }).join(", ") + '.</p>'; }
        h += '<p class="nota" style="margin:4px 0 0">Los servicios provienen de OpenStreetMap (mapeo voluntario): «0» puede ser vacío de mapeo y no ausencia real.</p>';
      } catch (e) { h += aviso(e); } }

      /* 2) mapa */
      if (hay(o, "mapa")) { h += h2("Mapa"); try {
        if (ri) { var mr = mapaRi(T, o.d, m); h += '<h3 class="hzh">Riesgo integrado</h3>' + bloqueMapa(mr.svg, mr.ley, mr.top, 'Color = nivel del índice de riesgo (0–10), relativo a los 339 municipios del país. ' + (m ? "El municipio abierto tiene borde oscuro y los vecinos aparecen atenuados. " : "") + 'Servicios de OpenStreetMap (incompletos). Límites generalizados.'); }
        HX.forEach(function (x) { var mh = mapaHz(T, o.d, m, x); h += '<h3 class="hzh" style="--c:' + x.c + '">' + esc(x.n) + '</h3>' + bloqueMapa(mh.svg, mh.ley, mh.top, esc(notaMapa(T, x)) + ' Límites generalizados.'); });
        if (!ri && !HX.length) h += '<p class="nota">No se eligió ninguna amenaza para dibujar.</p>';
      } catch (e) { h += aviso(e); } }

      /* 3) antecedentes históricos */
      if (hay(o, "his")) { h += h2("Antecedentes históricos (DesInventar, 1970–2015)"); try {
        if (ri) {
          var an = m ? A.antM(T, m.k) : A.antD(T, o.d);
          h += '<h3 class="hzh">Todas las amenazas</h3><p style="margin:0">' + (an.n ? f(an.n) + " registro(s) de desastres, " + f(an.m) + " fallecido(s), " + f(an.a) + " afectado(s). Principales: " + A.topTipos(an, 5).map(function (t) { return esc(t) + " (" + an.tipos[t] + ")"; }).join(", ") + "." : "Sin antecedentes registrados en DesInventar para este territorio.") + ' <span class="nota">Subregistro probable; la base termina en 2015.</span></p>';
          var fam = Pf.hz.filter(function (x) { return x.f.n > 0; }).map(function (x) { return {n: x.s, v: x.f.n, c: x.c}; });
          if (fam.length > 1) h += host("rt-his-ri", [{id: "rt-his-fam", t: "Registros por tipo de amenaza", sub: nom, forma: "cat", vistas: ["barras"], alto: 230, datos: {items: fam, unidad: "registros", dec: 0}, lectura: "Cada registro es un desastre documentado por DesInventar (no personas).", meta: {fuente: "DesInventar (UNDRR/PNUD)", periodo: "1970–2015"}}]);
        }
        HX.forEach(function (x) {
          var sp = PRF.indicadores(T, Pf, x).filter(function (s) { return HIST.test(s.id) && !(hay(o, "mapa") && s.id === "prf-" + x.id + "-rank"); }), pc = Pf.tot ? Math.round(100 * x.f.n / Pf.tot) : 0;
          h += '<h3 class="hzh" style="--c:' + x.c + '">' + esc(x.n) + '</h3>' + porQue(x);
          h += '<div class="meta4">' + H.kpi("Registros históricos", f(x.f.n), x.f.n ? pc + " % de los " + f(Pf.tot) + " del territorio" : "sin registros propios", x.c) + H.kpi("Fallecidos", f(x.f.mu), "suma de los registros", "#7a1f2b") + H.kpi("Afectados", f(x.f.af), "personas, suma de registros", "#f26a1b") + H.kpi("Último registro", x.f.ult || "—", "año", "#546e7a") + '</div>';
          h += sp.length ? host("rt-his-" + x.id, sp) : '<p class="nota">No hay registros suficientes de esta amenaza para dibujar gráficos' + (Pf.pocos ? " (el municipio tiene pocos registros propios)" : "") + '. Que no haya registro no significa que no haya amenaza.</p>';
        });
        if (!ri && !HX.length) h += '<p class="nota">No se eligió ninguna amenaza.</p>';
      } catch (e) { h += aviso(e); } }

      /* 4) indicadores */
      if (hay(o, "ind")) { h += h2("Indicadores"); try {
        if (ri) {
          var fs = A.fichaSpecs(T, o.d, m), v0 = fs[0] && fs[0].valor, I = A.indices(T), oi = m ? I[m.k] : null;
          h += '<h3 class="hzh">Riesgo integrado</h3>';
          if (v0) h += '<div class="meta4">' + H.kpi("Nivel de riesgo", esc(v0.v) + " / 10", esc(v0.t), v0.c) + (oi ? H.kpi("Puesto en el departamento", oi.rankD + " de " + oi.nD, "1 = mayor riesgo", "#546e7a") + H.kpi("Puesto en Bolivia", oi.rank + " de " + I._n, "1 = mayor riesgo", "#546e7a") : "") + '</div>';
          var top = Pf.hz.filter(function (x) { return x.score > 0; }).slice(0, 9);
          fs.push({id: "rt-perfil", t: "Perfil de amenazas", sub: "Relevancia 0–100 · " + nom, forma: "cat", ancha: true, vistas: ["barras"], alto: 250, datos: {items: top.map(function (x) { return {n: x.s, v: x.score, c: x.c}; }), unidad: "puntos", dec: 0}, lectura: top.length ? top[0].n + " es la amenaza más relevante (" + top[0].score + " de 100)." : "", meta: {fuente: "DesInventar; SPI (ERA5/Open-Meteo); Observatorio San Calixto; NASA FIRMS; SENAMHI; GloFAS; referencia geográfica", periodo: "historial 1970–2015 y señales vigentes"}});
          h += host("rt-ind-ri", fs) + '<p class="nota" style="margin:2px 0 0">Índice relativo entre municipios, no una probabilidad de ocurrencia. Lectura automática por validar con el CCES.</p>';
        }
        HX.forEach(function (x) {
          var sp = PRF.indicadores(T, Pf, x).filter(function (s) { return !HIST.test(s.id); });
          h += '<h3 class="hzh" style="--c:' + x.c + '">' + esc(x.n) + '</h3>' + (hay(o, "his") ? "" : porQue(x));
          h += '<div class="meta4">' + H.kpi("Relevancia", x.score + " / 100", "puesto " + x.rank + " de " + Pf.hz.length, x.c) + H.kpi("Historial", Math.round(x.H * 100), "peso entre los registros (50 %)", "#7e63c9") + H.kpi("Señal actual", Math.round(x.A * 100), "SPI, sismos, focos, avisos (25 %)", "#d6501a") + H.kpi("Rasgo geográfico", Math.round(x.G * 100), "referencia general (25 %)", "#2a7fd1") + '</div>';
          h += sp.length ? host("rt-ind-" + x.id, sp) : '<p class="nota">Esta amenaza no tiene indicadores de señal actual en el sistema; se describe por sus antecedentes y por los avisos del SENAMHI.</p>';
        });
      } catch (e) { h += aviso(e); } }

      /* 5) situación actual */
      if (hay(o, "act")) { h += h2("Situación actual"); try {
        var desde = ahora - (+o.per) * DIA, evs = A.eventosT(T, o.d, m).filter(function (e) { return e.ts >= desde; }), avs = A.avisosT(T, o.d, m), filtra = !ri && HX.length > 0;
        if (filtra) { evs = evs.filter(function (e) { return HX.some(function (x) { return evDe(e, x); }); }); avs = avs.filter(function (a) { return HX.some(function (x) { return x.hz.al && x.hz.al.test((a.fenomeno || "") + " " + (a.titulo || "")); }); }); }
        var pt = PERS.filter(function (x) { return x[0] === o.per; })[0][1], nOf = evs.filter(function (e) { return e.oficial; }).length;
        h += '<p class="nota" style="margin:0 0 4px">Período: últimos ' + pt + ' (hasta ' + S.fecha(ahora) + ', hora La Paz)' + (filtra ? ' · solo lo que corresponde a: ' + HX.map(function (x) { return esc(x.s); }).join(", ") : "") + '.</p>';
        h += '<div class="meta4">' + H.kpi("Eventos del sistema", evs.length, nOf + " de fuente oficial", "#1d6fb8") + H.kpi("Avisos SENAMHI vigentes", avs.length, "hoy", "#f5b700") + H.kpi("Más reciente", evs[0] ? S.fecha(evs[0].ts, true) : "—", "hora La Paz", "#546e7a") + H.kpi("Focos de calor", f(suma(L, "foc")), "últimos " + T.dias.length + " días", "#ef6c00") + '</div>';
        if (avs.length) h += '<h3 class="hzh">Avisos SENAMHI vigentes</h3>' + avs.map(function (a) { var nv = A.nivN(a.nivel); return '<div class="ficha"><div class="t"><span class="chip" style="background:' + ["#2e9e5b", "#d4a300", "#f26a1b", "#d7263d"][Math.max(0, nv)] + '">' + esc((a.nivel || "").toLowerCase()) + '</span> ' + esc(a.titulo) + '</div><div class="nota">Vigente hasta ' + esc(a.fin || "") + ' · SENAMHI</div></div>'; }).join("");
        if (evs.length) {
          var top2 = evs.slice().sort(function (a, b) { return ((b.nivel || 0) - (a.nivel || 0)) || (b.ts - a.ts); }).slice(0, 10);
          h += '<h3 class="hzh">Hechos principales (' + top2.length + ' de ' + evs.length + ')</h3>' + top2.map(function (e) { return '<div class="ficha"><div class="t">' + H.chip(e.categoria) + ' ' + esc((e.titulo || "").slice(0, 150)) + '</div><div class="nota">' + S.fecha(e.ts) + ' · ' + esc(e.lugar || (e.departamentos || []).join(", ") || "Bolivia") + ' · ' + esc(e.fuente || e.origen) + (e.oficial ? " · oficial" : "") + '</div></div>'; }).join("");
          var pc2 = {}, pd = {}; evs.forEach(function (e) { pc2[e.categoria] = (pc2[e.categoria] || 0) + 1; var k = S.diaKey(e.ts); pd[k] = (pd[k] || 0) + 1; });
          var ks = Object.keys(pd).sort(), sp2 = [];
          if (Object.keys(pc2).length > 1) sp2.push({id: "rt-act-cat", t: "Eventos por tipo", sub: nom + " · últimos " + pt, forma: "cat", vistas: ["barras"], alto: 210, datos: {items: Object.keys(pc2).map(function (c) { return {n: c, v: pc2[c], c: S.COLCAT[c]}; }), unidad: "eventos", dec: 0}, meta: {fuente: "Sala de Situación (prensa, fuentes oficiales y satélite)", periodo: "últimos " + pt}});
          if (ks.length > 2) sp2.push({id: "rt-act-dia", t: "Eventos por día", sub: nom + " · últimos " + pt, forma: "serie", vistas: ["barras"], alto: 210, datos: {x: ks.map(function (k) { return k.slice(5); }), series: [{n: "Eventos", v: ks.map(function (k) { return pd[k]; }), c: "#1d6fb8"}], unidad: "eventos", dec: 0}, meta: {fuente: "Sala de Situación (prensa, fuentes oficiales y satélite)", periodo: "últimos " + pt}});
          if (sp2.length) h += host("rt-act", sp2);
        }
        if (!evs.length && !avs.length) h += '<p>No hay eventos ni avisos registrados con estos criterios en el período. El historial propio del sistema empieza el 22 de octubre de 2026.</p>';
        h += '<p class="nota" style="margin:4px 0 0">Las detecciones satelitales y las notas de prensa son preliminares; los valores de modelo no reemplazan estaciones oficiales.</p>';
      } catch (e) { h += aviso(e); } }

      /* 6) fuentes y método */
      if (hay(o, "met")) { h += h2("Fuentes y método"); try {
        var MR = A.metaR(), fu = [["Población y superficie", "INE (Censo 2024; proyección " + A.anio + "). Superficie calculada con los límites municipales generalizados.", "Población proyectada, no censada, para el año en curso."]];
        if (hay(o, "res") || ri) fu.push(["Servicios de salud, bomberos, rescate y policía", "OpenStreetMap (mapeo voluntario).", "Cobertura incompleta; «ninguno registrado» no significa que no exista. Por validar con el registro oficial del SNIS."]);
        if (hay(o, "mapa") || hay(o, "his") || ri || HX.length) fu.push(["Antecedentes históricos", "DesInventar (UNDRR/PNUD), 1970–2015.", "Cuenta registros de desastre, no personas; hay subregistro y la base no se actualiza desde 2015."]);
        if (hay(o, "ind") && ri) fu.push(["Índice de riesgo integrado", MR.def, MR.limite]);
        if (hay(o, "ind") && HX.length || hay(o, "ind") && ri) fu.push(["Relevancia por amenaza", "50 % historial (DesInventar) + 25 % señal actual + 25 % rasgo geográfico general del departamento.", "Orden de lectura relativo, por validar con el CCES y el SENAMHI; no es una probabilidad."]);
        if (hay(o, "ind") || hay(o, "act") || hay(o, "mapa")) fu.push(["Señales actuales", "SENAMHI (avisos), Observatorio San Calixto (sismos), NASA FIRMS (focos de calor), GloFAS/Copernicus (caudales), SPI con reanálisis ERA5 y pronóstico Open-Meteo (sequía).", "Un foco de calor no es un incendio confirmado; los caudales y el SPI son de modelo, no de estación."]);
        if (hay(o, "act")) fu.push(["Eventos del sistema", "Prensa boliviana, fuentes oficiales y satélite, agrupados por hecho por la Sala.", "Información preliminar; el historial propio empieza el 22 de octubre de 2026."]);
        h += '<table><tr><th style="width:19%">Dato</th><th>Fuente y método</th><th style="width:31%">Límites</th></tr>' + fu.map(function (r) { return '<tr><td><b>' + esc(r[0]) + '</b></td><td>' + esc(r[1]) + '</td><td>' + esc(r[2]) + '</td></tr>'; }).join("") + '</table>';
        h += '<p class="nota" style="margin:6px 0 0">Lectura automática por validar con el CCES. Parámetros de este reporte: partes = ' + o.sec.join(", ") + '; amenazas = ' + o.hz.join(", ") + '; período = ' + o.per + ' días; corte = ' + S.fecha(ahora, true) + ' (hora La Paz).</p>';
      } catch (e) { h += aviso(e); } }

      h += H.pie("Fuentes: INE, DesInventar, SENAMHI, NASA FIRMS, Observatorio San Calixto, OpenStreetMap, GloFAS.") + '</div>';
      app.innerHTML = h;
      tareas.forEach(function (t) {
        var el = document.getElementById(t.id); if (!el) return;
        t.specs.forEach(function (sp) {
          try { var c = Object.assign({}, sp, {alto: Math.min(sp.alto || 260, 250)}); IG.tarjeta(el, c, {informe: true, ancha: !!sp.ancha || /^(rank|xy|serie)$/.test(sp.forma)}); } catch (e) { console.error(e); }
        });
      });
      try { IG.todos(); } catch (e) {}
      document.body.setAttribute("data-rt", "listo");
    });
  }

  return {panel: panel, render: render, parse: parse, url: url, dicho: dicho, PARTES: PARTES, PRESETS: PRESETS, PERS: PERS, RI: RI};
})();
if (typeof module !== "undefined") module.exports = RT;
