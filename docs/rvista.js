/* Reporte de la vista: en cualquier módulo, el botón «Reporte de esta vista» genera un documento imprimible (se guarda como PDF desde el navegador)
   con LO QUE SE MUESTRA en ese momento: el lugar, el período y las opciones elegidas, las capas visibles, la imagen del mapa tal como está en pantalla,
   las tarjetas, la leyenda, la ficha abierta, los gráficos y las tablas, con las fuentes y la hora de generación.
   No consulta nada nuevo: usa lo ya cargado en la página. Debe cargarse justo después de maplibre-gl.js (para registrar los mapas) y antes del módulo. */
var RVISTA = (function () {
  "use strict";
  var MAPAS = [];
  /* registro de los mapas creados en la página (MapLibre no los expone): sin esto no se puede copiar el mapa en pantalla */
  (function () {
    try {
      if (!window.maplibregl || !maplibregl.Map || maplibregl.Map.__rv) return;
      var Base = maplibregl.Map, Reg = class extends Base { constructor(o) { super(o); MAPAS.push(this); } };
      Reg.__rv = true; maplibregl.Map = Reg;
    } catch (e) { /* si el navegador no deja sustituir la clase, el reporte sale sin la imagen del mapa */ }
  })();

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]; }); }
  function txt(e) { return (e && e.textContent || "").replace(/\s+/g, " ").trim(); }
  function ahora() {
    var d = new Date(), z = {timeZone: "America/La_Paz"};
    return d.toLocaleDateString("es-BO", Object.assign({day: "numeric", month: "long", year: "numeric"}, z)) + ", " + d.toLocaleTimeString("es-BO", Object.assign({hour: "2-digit", minute: "2-digit"}, z)) + " (hora de Bolivia)";
  }
  function vivos() { return MAPAS.filter(function (m) { try { return m.getContainer() && document.body.contains(m.getContainer()); } catch (e) { return false; } }); }

  /* copia del mapa tal como se ve: lienzo del mapa + lienzos superpuestos (p. ej. partículas de viento) */
  function fotoMapa(map) {
    return new Promise(function (res) {
      var listo = false;
      function ir() {
        if (listo) return; listo = true;
        try {
          var c = map.getCanvas(), o = document.createElement("canvas"), g;
          o.width = c.width; o.height = c.height; g = o.getContext("2d"); g.drawImage(c, 0, 0);
          [].forEach.call(map.getCanvasContainer().querySelectorAll("canvas"), function (v) { if (v === c) return; try { g.drawImage(v, 0, 0, o.width, o.height); } catch (e) { /* lienzo vacío */ } });
          var z = map.getZoom ? map.getZoom() : null, ce = map.getCenter ? map.getCenter() : null;
          res({url: o.toDataURL("image/png"), z: z, c: ce});
        } catch (e) { res(null); }
      }
      try { map.once("render", ir); map.triggerRepaint(); } catch (e) { ir(); }
      setTimeout(ir, 1800);
    });
  }
  function fotoGrafico(el) {
    try {
      var ins = window.echarts && echarts.getInstanceByDom(el); if (!ins) return null;
      var fondo = (getComputedStyle(document.body).getPropertyValue("--card") || "").trim() || "#121c2c";
      return ins.getDataURL({pixelRatio: 2, backgroundColor: fondo});
    } catch (e) { return null; }
  }

  /* resumen de lo elegido: selectores, botones encendidos y capas visibles */
  function estado(app) {
    var sel = [], on = [], capas = [];
    [].forEach.call(app.querySelectorAll("select"), function (s) {
      if (s.closest(".mzc")) return; var o = s.options[s.selectedIndex]; if (o && s.value !== "" && !/^—/.test(txt(o))) sel.push(txt(o));
    });
    [].forEach.call(app.querySelectorAll("button.on, .btn.on, [aria-pressed=true]"), function (b) { if (b.closest(".mzc") || b.closest(".xtool")) return; var t = txt(b); if (t && t.length < 60 && on.indexOf(t) < 0) on.push(t); });
    [].forEach.call(app.querySelectorAll(".mzc input[data-c]:checked"), function (i) { var l = i.closest("label"); if (l) capas.push(txt(l)); });
    var base = app.querySelector(".xtool button[data-b].on"); base = base ? txt(base) : "";
    return {sel: sel, on: on, capas: capas, base: base};
  }

  function limpia(clon, orig) {
    /* selectores: se sustituyen por su valor (el clon no conserva la opción elegida, se lee del original) */
    var so = orig.querySelectorAll("select"), sc = clon.querySelectorAll("select");
    [].forEach.call(sc, function (s, i) {
      var o = so[i] && so[i].options[so[i].selectedIndex], t = o ? txt(o) : "";
      if (!t || /^—/.test(t)) s.remove(); else { var b = document.createElement("b"); b.textContent = t; s.replaceWith(b); }
    });
    ["nav", ".tnav", ".mzc", ".xtool", ".xhint", ".mbar", ".nxp", "script", "style", "input", "textarea", "[data-rv=no]", ".vacio", ".maplibregl-ctrl", ".xav", "[hidden]"].forEach(function (q) { [].forEach.call(clon.querySelectorAll(q), function (e) { e.remove(); }); });
    /* botones: las tarjetas (con bloques o texto largo) se conservan como texto; los controles pequeños se quitan, y con ellos su fila si queda vacía */
    [].forEach.call(clon.querySelectorAll("button"), function (b) {
      var largo = txt(b).length >= 25 || b.querySelector("div, p, h3, h4, table, ul");
      if (largo) { var s = document.createElement("div"); s.className = (b.className ? b.className + " " : "") + "rv-card"; s.innerHTML = b.innerHTML; b.replaceWith(s); return; }
      var p = b.parentElement; b.remove(); if (p && p !== clon && txt(p).length < 30 && !p.querySelector("table, canvas, img, svg")) p.remove();
    });
    [].forEach.call(clon.querySelectorAll("a"), function (a) { if (a.getAttribute("href") && /^#/.test(a.getAttribute("href"))) { var s = document.createElement("span"); s.innerHTML = a.innerHTML; a.replaceWith(s); } });
  }

  function cabezaPagina() {
    var out = "";
    [].forEach.call(document.querySelectorAll('link[rel=stylesheet]'), function (l) { if (!/maplibre/.test(l.href)) out += '<link rel="stylesheet" href="' + esc(l.href) + '">'; });
    [].forEach.call(document.querySelectorAll("head style"), function (s) { out += "<style>" + s.textContent + "</style>"; });
    return out;
  }
  var CSS = "html,body{background:#fff!important;color:#14202e!important}body{margin:0;font:13px/1.45 system-ui,'Segoe UI',Roboto,sans-serif}body::before,body::after{display:none!important}" +
    ".rv-bar{position:sticky;top:0;z-index:9;background:#0a2a4d;color:#fff;padding:9px 18px;display:flex;gap:10px;align-items:center}.rv-bar b{flex:1;font-size:13px}.rv-bar button{border:0;border-radius:8px;padding:8px 14px;font-weight:700;cursor:pointer;background:#fff;color:#0a2a4d}.rv-bar button.p{background:#2e86de;color:#fff}" +
    ".rv{max-width:1080px;margin:0 auto;padding:20px 22px 30px}.rv-h{border-bottom:3px solid #0a2a4d;padding-bottom:10px;margin-bottom:12px}.rv-h small{display:block;color:#51647c;font-weight:600;letter-spacing:.06em;text-transform:uppercase;font-size:11px}.rv-h h1{margin:2px 0 4px;font-size:24px;color:#0a2a4d}.rv-h p{margin:0;color:#51647c}" +
    ".rv-m{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0 14px}.rv-m span{background:#eef3f9;border:1px solid #d5e0ee;border-radius:999px;padding:3px 10px;font-size:12px}.rv-m span i{font-style:normal;color:#51647c;margin-right:4px}" +
    ".rv-fig{margin:10px 0;break-inside:avoid}.rv-fig img{display:block;width:100%;height:auto;border-radius:8px;border:1px solid #d5e0ee}.rv-fig figcaption,.rv-nf{font-size:11.5px;color:#51647c;margin-top:4px}" +
    ".rv-c img{max-width:100%;height:auto;border-radius:8px}.rv .xg{display:block!important}.rv .xside,.rv .xmw{width:auto!important;max-width:none!important}.rv .xc,.rv .card,.rv .xk,.rv .rv-card{break-inside:avoid;box-shadow:none!important}.rv .rv-card{border:1px solid #d5e0ee;border-radius:10px;padding:8px 12px;margin:6px 0;background:#f7f9fc!important;color:#14202e!important}.rv-card *{color:inherit}.rv .xleg{background:#f2f6fb!important;color:#14202e!important;border:1px solid #d5e0ee!important}" +
    ".rv-f{margin-top:18px;padding-top:10px;border-top:1px solid #d5e0ee;font-size:11.5px;color:#51647c}.rv-f p{margin:3px 0}" +
    "@media print{.rv-bar{display:none}.rv{padding:0}@page{size:A4;margin:12mm}.rv h2,.rv h3{break-after:avoid}}";

  function genera() {
    var w = window.open("", "_blank");
    if (!w) { alert("El navegador bloqueó la ventana del reporte. Permita ventanas emergentes para este sitio y vuelva a pulsar el botón."); return; }
    w.document.write("<!doctype html><title>Generando reporte…</title><body style='font:15px system-ui;padding:30px'>Generando el reporte de esta vista…</body>");
    var app = document.getElementById("app"); if (!app) { w.document.body.textContent = "No hay nada que reportar en esta página."; return; }
    var mp = vivos();
    Promise.all(mp.map(fotoMapa)).then(function (fotos) {
      var ch = [].slice.call(app.querySelectorAll("[_echarts_instance_]")).map(fotoGrafico);
      var est = estado(app), clon = app.cloneNode(true);
      /* mapas: cada contenedor de mapa se sustituye por su imagen */
      var co = [].slice.call(app.querySelectorAll(".maplibregl-map")), cc = [].slice.call(clon.querySelectorAll(".maplibregl-map"));
      cc.forEach(function (e, i) {
        var k = mp.indexOf(mp.filter(function (m) { return m.getContainer() === co[i]; })[0]), f = k >= 0 ? fotos[k] : null, fig = document.createElement("figure"); fig.className = "rv-fig";
        fig.innerHTML = f && f.url ? '<img alt="Mapa en la vista actual" src="' + f.url + '"><figcaption>Mapa tal como se ve en pantalla' + (est.base ? " · base: " + esc(est.base) : "") + (f.z != null ? " · acercamiento " + f.z.toFixed(1) : "") + '. Los datos puntuales solo aparecen al pasar el cursor en el sitio.</figcaption>' : '<p class="rv-nf">La imagen del mapa no se pudo copiar (el servidor del mapa base no lo permite). Vea el mapa en el sitio; los datos de la vista siguen incluidos abajo.</p>';
        e.replaceWith(fig);
      });
      /* gráficos: lienzo de ECharts -> imagen */
      var go = [].slice.call(app.querySelectorAll("[_echarts_instance_]")), gc = [].slice.call(clon.querySelectorAll("[_echarts_instance_]"));
      gc.forEach(function (e, i) { var u = ch[i]; if (u) { var d = document.createElement("div"); d.className = "rv-c"; d.innerHTML = '<img alt="Gráfico" src="' + u + '">'; e.replaceWith(d); } else e.remove(); });
      limpia(clon, app);
      var tit = txt(document.querySelector(".tnav b")) || txt(document.querySelector("#app h1")) || document.title, h1 = document.querySelector("#app h1"), nombre = h1 ? txt(h1.firstChild) || txt(h1) : tit;
      var chips = est.sel.map(function (s) { return "<span>" + esc(s) + "</span>"; }).concat(est.on.map(function (s) { return "<span>" + esc(s) + "</span>"; })).join("");
      var capas = est.capas.length ? '<span><i>Capas visibles:</i>' + est.capas.map(esc).join(" · ") + "</span>" : "";
      var pie = txt(document.getElementById("foot"));
      var html = '<!doctype html><html lang="es" data-theme="light"><head><meta charset="utf-8"><base href="' + esc(location.href) + '"><title>Reporte de la vista · ' + esc(nombre) + '</title>' + cabezaPagina() + "<style>" + CSS + "</style></head><body>" +
        '<div class="rv-bar"><b>Reporte de la vista · listo para imprimir</b><button class="p" onclick="window.print()">Imprimir o guardar como PDF</button><button onclick="window.close()">Cerrar</button></div>' +
        '<div class="rv"><div class="rv-h"><small>Sala de Situación Bolivia · Reporte de la vista</small><h1>' + esc(nombre) + '</h1><p>Generado el ' + esc(ahora()) + '. Información preliminar de fuentes abiertas; no sustituye a los comunicados oficiales.</p></div>' +
        '<div class="rv-m">' + chips + capas + '</div>' + clon.innerHTML +
        '<div class="rv-f"><p><b>Qué es este documento.</b> Es una copia de lo que se mostraba en pantalla al generarlo (lugar, período, capas, mapa, tarjetas y gráficos). Los datos provienen de las fuentes indicadas y pueden cambiar con nuevas lecturas.</p>' + (pie ? "<p>" + esc(pie) + "</p>" : "") + '<p>Vista de origen: ' + esc(location.href) + "</p></div></div></body></html>";
      /* el documento se entrega como una página nueva (Blob) y no escribiendo en la ventana vacía: así las hojas de estilo del sitio se cargan siempre */
      w.location.href = URL.createObjectURL(new Blob([html], {type: "text/html;charset=utf-8"}));
    }).catch(function (e) { try { w.document.body.textContent = "No se pudo generar el reporte: " + (e && e.message || e); } catch (x) { /* ventana cerrada */ } });
  }

  /* botón: se agrega a la barra de migas de cada módulo (o a una barra flotante si la página no la tiene) */
  function boton() {
    var b = document.createElement("button"); b.type = "button"; b.className = "rv-btn"; b.setAttribute("data-rv", "no"); b.title = "Genera un documento imprimible (PDF) con lo que se muestra ahora: lugar, período, capas, mapa, tarjetas y gráficos";
    b.innerHTML = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8zM14 3v5h5M9 13h6M9 17h6"/></svg><span>Reporte de esta vista</span>';
    b.onclick = genera; return b;
  }
  /* la página que ya trae su botón de reporte no recibe otro */
  function propio() { var b = document.getElementById("mbar"); return !!(b && b.querySelector("#bInf")); }
  function quita() { [].forEach.call(document.querySelectorAll(".rv-btn"), function (b) { var s = b.previousElementSibling; if (s && s.className === "sp") s.remove(); b.remove(); }); }
  function pon() {
    var nav = document.querySelector(".tnav"), bar = document.getElementById("mbar");
    if (propio()) { quita(); return true; }
    if (document.querySelector(".rv-btn")) return true;
    if (nav) { var sp = document.createElement("span"); sp.className = "sp"; sp.setAttribute("data-rv", "no"); nav.appendChild(sp); nav.appendChild(boton()); return true; }
    if (bar) { bar.appendChild(boton()); return true; }
    return false;
  }
  function inicia() {
    var st = document.createElement("style");
    st.textContent = ".rv-btn{display:inline-flex;align-items:center;gap:7px;border:1px solid rgba(120,170,235,.55);background:linear-gradient(180deg,rgba(46,134,222,.28),rgba(46,134,222,.12));color:var(--ink,#e8eef7);border-radius:10px;padding:6px 12px;font:600 12.5px system-ui,sans-serif;cursor:pointer;backdrop-filter:blur(6px);transition:transform .15s,box-shadow .15s}.rv-btn:hover{transform:translateY(-1px);box-shadow:0 6px 18px rgba(46,134,222,.35)}.rv-btn:focus-visible{outline:2px solid #5aa9f0;outline-offset:2px}.rv-fl{position:fixed;right:16px;top:84px;z-index:60}";
    document.head.appendChild(st);
    var n = 0, t = setInterval(function () {
      if (pon() || ++n > 40) { clearInterval(t); if (!propio() && !document.querySelector(".rv-btn") && document.getElementById("app")) { var b = boton(); b.classList.add("rv-fl"); document.body.appendChild(b); } }
    }, 250);
    /* los módulos redibujan su cabecera al cambiar de lugar: se vuelve a poner si desaparece */
    var mo = new MutationObserver(function () { if (propio()) quita(); else if (!document.querySelector(".rv-btn")) pon(); });
    mo.observe(document.getElementById("app") || document.body, {childList: true, subtree: true});
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", inicia); else inicia();
  return {genera: genera, mapas: function () { return vivos(); }};
})();
