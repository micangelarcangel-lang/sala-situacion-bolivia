/* Portada (index.html): iconos propios de los 7 tipos de evento + total, y cuidado del rendimiento del fondo vivo.
   Los iconos son dibujos originales sobre una cuadrícula de 48 px (trazo blanco + relleno suave + un acento claro del color del tipo).
   Cada pieza móvil lleva su clase (a, bolt, wav, ll, spk, smk, car, l2) para animarla al pasar el cursor (portada.css).
   window.ICT[tipo] devuelve el SVG; app.js lo usa en las tarjetas y, si faltara, cae al icono genérico anterior. */
(function () {
  "use strict";
  function svg(cls, cuerpo) {
    return '<svg class="tpi ' + cls + '" viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">' + cuerpo + '</svg>';
  }
  var ICT = {
    /* sismos, deslizamientos, volcanes: cordillera + traza de sismógrafo */
    "geológica": svg("tpi-geo",
      '<path class="f" d="M5 34 17 14l7 11 5-8 14 17z"/><path d="M5 34 17 14l7 11 5-8 14 17"/>' +
      '<path class="a" d="M4 42h9l4-6 5 9 5-8 3 5h14"/>'),
    /* tormenta, granizo, heladas, viento: nube con rayo */
    "meteorológica": svg("tpi-met",
      '<path class="f" d="M13 32a8 8 0 0 1-1-15.9A11 11 0 0 1 33 14.5 8.5 8.5 0 0 1 35 32z"/><path d="M13 32a8 8 0 0 1-1-15.9A11 11 0 0 1 33 14.5 8.5 8.5 0 0 1 35 32"/>' +
      '<path class="a bolt af" d="m25 27-6 11h6l-3 8 10-13h-6l3-6z"/>'),
    /* inundaciones, desbordes, crecidas: gota sobre olas */
    "hidrológica": svg("tpi-hid",
      '<path class="f" d="M24 5S12 18.5 12 27a12 12 0 0 0 24 0C36 18.5 24 5 24 5z"/><path d="M24 5S12 18.5 12 27a12 12 0 0 0 24 0C36 18.5 24 5 24 5z"/><path class="a" d="M18.5 28a6 6 0 0 0 5 5.5"/>' +
      '<g clip-path="url(#tpk-hid)"><path class="a wav" d="M-4.5 41q4.75-4 9.5 0t9.5 0 9.5 0 9.5 0 9.5 0 9.5 0 9.5 0"/></g><clipPath id="tpk-hid"><rect x="3" y="36" width="42" height="9"/></clipPath>'),
    /* sequía, incendios forestales, El Niño / La Niña: llama */
    "climatológica": svg("tpi-cli",
      '<path class="f" d="M24 4c1 8 12 13 12 25a12 12 0 0 1-24 0c0-5.500 3-9 5.500-12.500 1 3.500 3 5.500 5 6C22 15 22.500 9 24 4z"/><path d="M24 4c1 8 12 13 12 25a12 12 0 0 1-24 0c0-5.500 3-9 5.500-12.500 1 3.500 3 5.500 5 6C22 15 22.500 9 24 4z"/>' +
      '<path class="a ll af" d="M24 28c1.500 3 5 5 5 8.500a5 5 0 0 1-10 0c0-3 3-5 5-8.500z"/><circle class="af" cx="9" cy="13" r="1.200"/><circle class="af" cx="39.500" cy="10.500" r="1.200"/>'),
    /* brotes, epidemias, zoonosis, intoxicaciones: partícula viral */
    "biológica": svg("tpi-bio",
      '<circle class="f" cx="24" cy="24" r="8.500"/><circle cx="24" cy="24" r="8.500"/>' +
      '<g class="spk a"><path d="M32.500 24H38M30 30l3.900 3.900M24 32.500V38M18 30l-3.900 3.900M15.500 24H10M18 18l-3.900-3.900M24 15.500V10M30 18l3.900-3.900"/>' +
      '<g class="af"><circle cx="40.200" cy="24" r="2.200"/><circle cx="35.500" cy="35.500" r="2.200"/><circle cx="24" cy="40.200" r="2.200"/><circle cx="12.500" cy="35.500" r="2.200"/><circle cx="7.800" cy="24" r="2.200"/><circle cx="12.500" cy="12.500" r="2.200"/><circle cx="24" cy="7.800" r="2.200"/><circle cx="35.500" cy="12.500" r="2.200"/></g></g>' +
      '<circle class="af" cx="21.500" cy="22" r="1.600"/><circle class="af" cx="26.500" cy="26" r="2"/>'),
    /* derrames, explosiones, incendios de edificios, colapsos: planta industrial con humo */
    "tecnológica": svg("tpi-tec",
      '<path class="f" d="M6 42V26l10 6v-6l10 6v-6h5V13h8v29z"/><path d="M6 42V26l10 6v-6l10 6v-6h5V13h8v29z"/>' +
      '<path class="a" d="M11 38h3M19 38h3M27 38h2"/><g class="smk a"><circle class="af" cx="35" cy="8" r="2.300"/><circle class="af" cx="40.500" cy="4.800" r="1.700"/></g>'),
    /* accidentes de tránsito, conflictos, bloqueos: vehículo */
    "antropogénica": svg("tpi-ant",
      '<g class="car"><path class="f" d="M5 27h38v9H5z"/><path d="M12 27l4-8h13l6 8"/><rect x="5" y="27" width="38" height="9" rx="3"/><path d="M23 19v8"/><circle class="af" cx="40" cy="31.500" r="1.500"/></g>' +
      '<circle class="f" cx="14" cy="37" r="4.200"/><circle cx="14" cy="37" r="4.200"/><circle class="f" cx="34" cy="37" r="4.200"/><circle cx="34" cy="37" r="4.200"/><path class="a" d="M3 44.500h42"/>'),
    /* todos los eventos: base unificada en capas */
    "__todos__": svg("tpi-all",
      '<path class="f" d="m24 6 18 9-18 9-18-9z"/><path d="m24 6 18 9-18 9-18-9z"/>' +
      '<path class="a l2" d="m6 23 18 9 18-9"/><path class="a l3" d="m6 31 18 9 18-9"/>')
  };
  window.ICT = ICT;

  /* Rendimiento: el fondo vivo se redibuja ~30 veces por segundo y las tarjetas de vidrio lo desenfocan.
     Si el equipo no sostiene ~25 cuadros por segundo se apaga el desenfoque (clase «lite»): todo se ve igual, con vidrio liso.
     Se puede forzar con localStorage sala_lite = "on" | "off". */
  function vigila() {
    var forzado = null;
    try { forzado = localStorage.getItem("sala_lite"); } catch (e) {}
    var root = document.documentElement;
    if (forzado === "on") { root.classList.add("lite"); return; }
    if (forzado === "off" || !window.requestAnimationFrame) return;
    try { if (window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches) return; } catch (e) {}
    var n = 0, previo = 0, dts = [];
    function f(t) {
      if (previo) dts.push(t - previo);
      previo = t;
      if (document.hidden) { n = 0; dts = []; previo = 0; return requestAnimationFrame(f); }
      if (++n < 100) return requestAnimationFrame(f);
      dts.sort(function (a, b) { return a - b; });
      if (dts[dts.length >> 1] > 42) root.classList.add("lite");
    }
    requestAnimationFrame(f);
  }
  window.addEventListener("load", function () { setTimeout(vigila, 1800); });
})();
