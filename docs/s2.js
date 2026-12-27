/* Sala de Situación Bolivia 2.0 — núcleo compartido (cabecera, datos, gráficos, guía) */
(function () { var t = "dark"; try { t = localStorage.getItem("sala_theme") || "dark"; } catch (e) {} document.documentElement.setAttribute("data-theme", t); var r = document.documentElement; try { r.setAttribute("data-estilo", localStorage.getItem("sala_estilo") || "cristal"); r.setAttribute("data-mov", localStorage.getItem("sala_mov") || "on"); } catch (e) { r.setAttribute("data-estilo", "cristal"); r.setAttribute("data-mov", "on"); } })();
  /* fuera de alcance: prensa de otros países o deportes/figuras retóricas ("sequía" de un equipo); solo se retira si no hay señal boliviana en el titular */
  var REX_EXT = /\b(los angeles|eaton|california|nueva york|brooklyn|manchester|roma|milan|polonia|cracovia|beirut|libano|gaza|israel|ucrania|zaporiyia|rusia|ruso|bulgaria|bulgara|estados unidos|ee\.? ?uu|eeuu|trump|arlington|washington|argentina|buenos aires|peru|mexico|madrid|grecia|italia|francia|paris|londres|alemania|china|japon|corea|india|pakistan|iran|irak|siria|turquia|egipto|cairo|tanzania|nigeria|sudan|rd congo|congo|colombia|bogota|venezuela|brasil|paraguay|uruguay|ecuador|panama|cuba|haiti|honduras|guatemala|nicaragua|costa rica|puerto rico|everest|nepal|australia|canada|portugal|la palma|dublin|evreux|egipcia|egipcio|polaca|polaco|ucraniana|ucraniano|libanes|libanesa|griega|griego|turca|turco|espana|espanol|espanola|espanolas|mundial|premier league|champions|libertadores)\b/;
  var REX_FIG = /(sequia atigrada|dias? de sequia|regresa a la victoria|resucita ante|goleada|partido|campeonato|fecha fifa|seleccion boliviana|delantero|torneo|liga de)/;
  var REX_BO = /(bolivia|boliviano|boliviana|cruceñ|crucen|pacen|palteñ|alten|cochabamba|la paz|santa cruz|oruro|potosi|sucre|tarija|beni|pando|chuquisaca)/;
  /* la prensa "climatológica" por la palabra "quemadura/quemado" (agresiones, vehículos, edificios) pasa a antropogénica; el incendio forestal, la sequía y El Niño se quedan */
  var REX_QUEMA = /(quemadur|quemad[oa]s?\b|queman |incendiaron|vehiculos? incendiad|incendio (en|de) (un |una )?(inmueble|vivienda|casa|vehiculo|auto|negocio|local))/, REX_CLIMA = /(forestal|chaqueo|pastizal|sequia|el nino|helada|focos|incendio de (monte|vegetacion))/;
  function reclasifica(e) { if (e.origen === "prensa" && e.categoria === "climatológica") { var t = String(e.titulo || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, ""); if (REX_QUEMA.test(t) && !REX_CLIMA.test(t)) return Object.assign({}, e, {categoria: "antropogénica"}); } return e; }
  var REX_GEO_RUIDO = /(?:^|[^a-z])(?:ma|progre|neo)?sismo\b.*\b(?:bursatil|politico|electoral|mediatico)|\bmasismo\b|\b(?:terremoto|sismo|temblor)\b.{0,25}\b(?:politico|electoral|bursatil)|\b(?:terremoto|sismo)\b.{0,60}\b(?:salomon|indonesia|japon|turquia|filipinas|nepal|taiwan|nueva zelanda|iran|mexico|california|alaska)\b/;
  function fueraDeAlcance(e) {
    if (e.origen !== "prensa") return false;
    if (e.sala === false) return true;   /* lo marca el motor (relevancia.py): no cuenta una amenaza ni un daño a personas */
    var t = String(e.titulo || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
    if (REX_FIG.test(t)) return true;
    if (REX_GEO_RUIDO.test(t)) return true;
    return REX_EXT.test(t) && !REX_BO.test(t);
  }
  /* hechos únicos en el navegador: une notas de prensa del mismo hecho (mismo asunto, ±36 h, departamento compatible) para que el hecho muestre todos sus medios y cifras */
  function unirHechos(ev) {
    var STOP = {}; "de la el los las en y a un una por con del al que se su sus para es lo como mas tras deja dejo hay habria segun bolivia santa cruz paz cochabamba https http www html local noticias".split(" ").forEach(function (w) { STOP[w] = 1; });
    var SYN = {laboratorio: "farmaco", farmaceutica: "farmaco", farmaceutico: "farmaco", medicamentos: "farmaco", fabrica: "planta", empresa: "planta", youtuber: "ciclista", influencer: "ciclista"};
    function toks(e) { var s = String(e.titulo || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/https?:\/\/\S+/g, " ").replace(/[^a-z0-9 ]/g, " "), o = {}; s.split(/\s+/).forEach(function (w) { if (w.length > 3 && !STOP[w]) o[SYN[w] || w] = 1; }); return o; }
    var EVK = {explosion: 1, incendio: 1, derrame: 1, colapso: 1, intoxicacion: 1, derrumbe: 1, sismo: 1};
    function med(e) { return (e.medios && e.medios.length ? e.medios : [e.fuente]).filter(Boolean); }
    var idx = [], out = []; ev.forEach(function (e, i) { if (e.origen === "prensa" && e.ts && !e.internacional) idx.push(i); });
    var par = {}; idx.forEach(function (i) { par[i] = i; }); function f(i) { while (par[i] !== i) { par[i] = par[par[i]]; i = par[i]; } return i; }
    var T = {}, df = {}, n = idx.length; idx.forEach(function (i) { T[i] = toks(ev[i]); for (var w in T[i]) df[w] = (df[w] || 0) + 1; });
    for (var x = 0; x < n; x++) for (var y = x + 1; y < n; y++) {
      var a = ev[idx[x]], b = ev[idx[y]]; if (Math.abs(a.ts - b.ts) > 30 * 36e5) continue;
      var da = a.departamentos || [], db = b.departamentos || []; if (da.length && db.length && !da.some(function (d) { return db.indexOf(d) >= 0; })) continue;
      var ta = T[idx[x]], tb = T[idx[y]], sc = 0, raros = 0; for (var w in ta) if (tb[w]) { sc += Math.log(n / df[w]); if (df[w] <= 12) raros++; }
      var ev1 = 0, rar8 = 0; for (var w2 in ta) if (tb[w2]) { if (EVK[w2]) ev1 = 1; else if (df[w2] <= 8) rar8++; }
      if ((sc >= 11 && raros >= 2) || (ev1 && rar8 >= 1 && sc >= 6)) par[f(idx[x])] = f(idx[y]);
    }
    var g = {}; idx.forEach(function (i) { var r = f(i); (g[r] = g[r] || []).push(i); });
    var quitar = {};
    Object.keys(g).forEach(function (r) {
      var m = g[r]; if (m.length < 2) return;
      var G = m.map(function (i) { return ev[i]; }), base = G.slice().sort(function (p, q) { function v(e) { var c = e.cifras || {}; return (c.fallecidos || 0) + (c.heridos || 0); } return (v(q) - v(p)) || (((q.cifras || {}).notas || 1) - ((p.cifras || {}).notas || 1)); })[0], c = Object.assign({}, base.cifras || {}), md = {}, mdl = [];
      G.forEach(function (e) { var ci = e.cifras || {}; ["fallecidos", "heridos"].forEach(function (k) { if ((ci[k] || 0) > (c[k] || 0)) c[k] = ci[k]; }); med(e).forEach(function (n) { var k = String(n).toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").split(/[ .,-]/)[0]; if (!md[k]) { md[k] = 1; mdl.push(n); } }); });
      c.notas = G.reduce(function (u, e) { return u + (((e.cifras || {}).notas) || 1); }, 0);
      var nv = mdl.length >= 3 ? "Alta" : mdl.length === 2 ? "Media" : (base.confianza || {}).nivel || "Baja";
      var u = Object.assign({}, base, {medios: mdl, cifras: c, ts: Math.min.apply(null, G.map(function (e) { return e.ts; })), ts_ult: Math.max.apply(null, G.map(function (e) { return e.ts_ult || e.ts; })), unidos: G.map(function (e) { return e.id; }), confianza: Object.assign({}, base.confianza || {}, {nivel: nv, medios_n: mdl.length})});
      if (u.lat == null) { var cl = G.filter(function (e) { return e.lat != null; })[0]; if (cl) { u.lat = cl.lat; u.lon = cl.lon; u.lugar = u.lugar || cl.lugar; } }
      m.forEach(function (i) { quitar[i] = 1; }); quitar["u" + r] = u;
    });
    var res = [], puesto = {}; ev.forEach(function (e, i) { if (!quitar[i]) { res.push(e); return; } var r = f(i); if (!puesto[r]) { puesto[r] = 1; res.push(quitar["u" + r]); } });
    return res;
  }
var S2 = (function () {
  var S = SALA;
  var P = {
    home: '<path d="M3 11l9-8 9 8v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/>',
    map: '<path d="M9 4L3 6v14l6-2 6 2 6-2V4l-6 2zM9 4v14M15 6v14"/>',
    fire: '<path d="M12 2c1 4 5 5 5 10a5 5 0 0 1-10 0c0-2 1-3 2-4 0 2 1 3 2 3 0-3-1-5 1-9z"/>',
    sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M19 5l-2 2M7 17l-2 2"/>',
    water: '<path d="M12 3s6 6.5 6 11a6 6 0 0 1-12 0c0-4.5 6-11 6-11z"/>',
    list: '<path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/>',
    doc: '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8zM14 3v5h5M9 13h6M9 17h6"/>',
    db: '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
    help: '<circle cx="12" cy="12" r="9"/><path d="M9.5 9a2.5 2.5 0 1 1 3.5 2.3c-.7.4-1 1-1 1.7M12 17h.01"/>',
    info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5h.01"/>',
    dl: '<path d="M12 3v12M7 10l5 5 5-5M5 21h14"/>',
    print: '<path d="M6 9V3h12v6M6 18H4a1 1 0 0 1-1-1v-6a1 1 0 0 1 1-1h16a1 1 0 0 1 1 1v6a1 1 0 0 1-1 1h-2M6 14h12v7H6z"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    wave: '<path d="M2 12c2.5-4 5-4 7.5 0s5 4 7.5 0 3-3 5-2M2 18c2.5-4 5-4 7.5 0s5 4 7.5 0 3-3 5-2"/>',
    pulse: '<path d="M3 12h4l2-7 4 14 2-7h6"/>',
    virus: '<circle cx="12" cy="12" r="5"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M19 5l-2 2M7 17l-2 2"/>',
    shield: '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/>',
    car: '<path d="M5 17V12l2-5h10l2 5v5M3 17h18M7.5 13.5h.01M16.5 13.5h.01M6 17v2M18 17v2"/>',
    bolt: '<path d="M13 2L4 14h7l-1 8 9-12h-7z"/>',
    mount: '<path d="M2 20l7-12 4 7 3-4 6 9z"/>',
    heart: '<path d="M12 21s-8-5-8-11a4.5 4.5 0 0 1 8-2.5A4.5 4.5 0 0 1 20 10c0 6-8 11-8 11z"/>'
  };
  /* Iconos Phosphor (MIT) en versión duotono: capa translúcida .d2 + trazo sólido */
  var PH = {"home":"<path d=\"M216,120v96H152V152H104v64H40V120a8,8,0,0,1,2.34-5.66l80-80a8,8,0,0,1,11.32,0l80,80A8,8,0,0,1,216,120Z\" class=\"d2\"/><path d=\"M219.31,108.68l-80-80a16,16,0,0,0-22.62,0l-80,80A15.87,15.87,0,0,0,32,120v96a8,8,0,0,0,8,8h64a8,8,0,0,0,8-8V160h32v56a8,8,0,0,0,8,8h64a8,8,0,0,0,8-8V120A15.87,15.87,0,0,0,219.31,108.68ZM208,208H160V152a8,8,0,0,0-8-8H104a8,8,0,0,0-8,8v56H48V120l80-80,80,80Z\"/>","map":"<path d=\"M160,72V216L96,184V40Z\" class=\"d2\"/><path d=\"M228.92,49.69a8,8,0,0,0-6.86-1.45L160.93,63.52,99.58,32.84a8,8,0,0,0-5.52-.6l-64,16A8,8,0,0,0,24,56V200a8,8,0,0,0,9.94,7.76l61.13-15.28,61.35,30.68A8.15,8.15,0,0,0,160,224a8,8,0,0,0,1.94-.24l64-16A8,8,0,0,0,232,200V56A8,8,0,0,0,228.92,49.69ZM104,52.94l48,24V203.06l-48-24ZM40,62.25l48-12v127.5l-48,12Zm176,131.5-48,12V78.25l48-12Z\"/>","fire":"<path d=\"M208,144a80,80,0,0,1-160,0c0-30.57,14.42-58.26,31-80l33,32,26.27-72C159.86,41.92,208,88.15,208,144Z\" class=\"d2\"/><path d=\"M183.89,153.34a57.6,57.6,0,0,1-46.56,46.55A8.75,8.75,0,0,1,136,200a8,8,0,0,1-1.32-15.89c16.57-2.79,30.63-16.85,33.44-33.45a8,8,0,0,1,15.78,2.68ZM216,144a88,88,0,0,1-176,0c0-27.92,11-56.47,32.66-84.85a8,8,0,0,1,11.93-.89l24.12,23.41,22-60.41a8,8,0,0,1,12.63-3.41C165.21,36,216,84.55,216,144Zm-16,0c0-46.09-35.79-85.92-58.21-106.33L119.52,98.74a8,8,0,0,1-13.09,3L80.06,76.16C64.09,99.21,56,122,56,144a72,72,0,0,0,144,0Z\"/>","sun":"<path d=\"M184,128a56,56,0,1,1-56-56A56,56,0,0,1,184,128Z\" class=\"d2\"/><path d=\"M120,40V16a8,8,0,0,1,16,0V40a8,8,0,0,1-16,0Zm72,88a64,64,0,1,1-64-64A64.07,64.07,0,0,1,192,128Zm-16,0a48,48,0,1,0-48,48A48.05,48.05,0,0,0,176,128ZM58.34,69.66A8,8,0,0,0,69.66,58.34l-16-16A8,8,0,0,0,42.34,53.66Zm0,116.68-16,16a8,8,0,0,0,11.32,11.32l16-16a8,8,0,0,0-11.32-11.32ZM192,72a8,8,0,0,0,5.66-2.34l16-16a8,8,0,0,0-11.32-11.32l-16,16A8,8,0,0,0,192,72Zm5.66,114.34a8,8,0,0,0-11.32,11.32l16,16a8,8,0,0,0,11.32-11.32ZM48,128a8,8,0,0,0-8-8H16a8,8,0,0,0,0,16H40A8,8,0,0,0,48,128Zm80,80a8,8,0,0,0-8,8v24a8,8,0,0,0,16,0V216A8,8,0,0,0,128,208Zm112-88H216a8,8,0,0,0,0,16h24a8,8,0,0,0,0-16Z\"/>","water":"<path d=\"M208,144a80,80,0,0,1-160,0c0-72,80-128,80-128S208,72,208,144Z\" class=\"d2\"/><path d=\"M174,47.75a254.19,254.19,0,0,0-41.45-38.3,8,8,0,0,0-9.18,0A254.19,254.19,0,0,0,82,47.75C54.51,79.32,40,112.6,40,144a88,88,0,0,0,176,0C216,112.6,201.49,79.32,174,47.75ZM128,216a72.08,72.08,0,0,1-72-72c0-57.23,55.47-105,72-118,16.53,13,72,60.75,72,118A72.08,72.08,0,0,1,128,216Zm55.89-62.66a57.6,57.6,0,0,1-46.56,46.55A8.75,8.75,0,0,1,136,200a8,8,0,0,1-1.32-15.89c16.57-2.79,30.63-16.85,33.44-33.45a8,8,0,0,1,15.78,2.68Z\"/>","list":"<path d=\"M216,64V192H88V64Z\" class=\"d2\"/><path d=\"M80,64a8,8,0,0,1,8-8H216a8,8,0,0,1,0,16H88A8,8,0,0,1,80,64Zm136,56H88a8,8,0,1,0,0,16H216a8,8,0,0,0,0-16Zm0,64H88a8,8,0,1,0,0,16H216a8,8,0,0,0,0-16ZM44,52A12,12,0,1,0,56,64,12,12,0,0,0,44,52Zm0,64a12,12,0,1,0,12,12A12,12,0,0,0,44,116Zm0,64a12,12,0,1,0,12,12A12,12,0,0,0,44,180Z\"/>","doc":"<path d=\"M208,88H152V32Z\" class=\"d2\"/><path d=\"M213.66,82.34l-56-56A8,8,0,0,0,152,24H56A16,16,0,0,0,40,40V216a16,16,0,0,0,16,16H200a16,16,0,0,0,16-16V88A8,8,0,0,0,213.66,82.34ZM160,51.31,188.69,80H160ZM200,216H56V40h88V88a8,8,0,0,0,8,8h48V216Zm-32-80a8,8,0,0,1-8,8H96a8,8,0,0,1,0-16h64A8,8,0,0,1,168,136Zm0,32a8,8,0,0,1-8,8H96a8,8,0,0,1,0-16h64A8,8,0,0,1,168,168Z\"/>","db":"<path d=\"M216,80c0,26.51-39.4,48-88,48S40,106.51,40,80s39.4-48,88-48S216,53.49,216,80Z\" class=\"d2\"/><path d=\"M128,24C74.17,24,32,48.6,32,80v96c0,31.4,42.17,56,96,56s96-24.6,96-56V80C224,48.6,181.83,24,128,24Zm80,104c0,9.62-7.88,19.43-21.61,26.92C170.93,163.35,150.19,168,128,168s-42.93-4.65-58.39-13.08C55.88,147.43,48,137.62,48,128V111.36c17.06,15,46.23,24.64,80,24.64s62.94-9.68,80-24.64ZM69.61,53.08C85.07,44.65,105.81,40,128,40s42.93,4.65,58.39,13.08C200.12,60.57,208,70.38,208,80s-7.88,19.43-21.61,26.92C170.93,115.35,150.19,120,128,120s-42.93-4.65-58.39-13.08C55.88,99.43,48,89.62,48,80S55.88,60.57,69.61,53.08ZM186.39,202.92C170.93,211.35,150.19,216,128,216s-42.93-4.65-58.39-13.08C55.88,195.43,48,185.62,48,176V159.36c17.06,15,46.23,24.64,80,24.64s62.94-9.68,80-24.64V176C208,185.62,200.12,195.43,186.39,202.92Z\"/>","help":"<path d=\"M224,128a96,96,0,1,1-96-96A96,96,0,0,1,224,128Z\" class=\"d2\"/><path d=\"M140,180a12,12,0,1,1-12-12A12,12,0,0,1,140,180ZM128,72c-22.06,0-40,16.15-40,36v4a8,8,0,0,0,16,0v-4c0-11,10.77-20,24-20s24,9,24,20-10.77,20-24,20a8,8,0,0,0-8,8v8a8,8,0,0,0,16,0v-.72c18.24-3.35,32-17.9,32-35.28C168,88.15,150.06,72,128,72Zm104,56A104,104,0,1,1,128,24,104.11,104.11,0,0,1,232,128Zm-16,0a88,88,0,1,0-88,88A88.1,88.1,0,0,0,216,128Z\"/>","info":"<path d=\"M224,128a96,96,0,1,1-96-96A96,96,0,0,1,224,128Z\" class=\"d2\"/><path d=\"M144,176a8,8,0,0,1-8,8,16,16,0,0,1-16-16V128a8,8,0,0,1,0-16,16,16,0,0,1,16,16v40A8,8,0,0,1,144,176Zm88-48A104,104,0,1,1,128,24,104.11,104.11,0,0,1,232,128Zm-16,0a88,88,0,1,0-88,88A88.1,88.1,0,0,0,216,128ZM124,96a12,12,0,1,0-12-12A12,12,0,0,0,124,96Z\"/>","dl":"<path d=\"M216,48V208H40V48A16,16,0,0,1,56,32H200A16,16,0,0,1,216,48Z\" class=\"d2\"/><path d=\"M224,144v64a8,8,0,0,1-8,8H40a8,8,0,0,1-8-8V144a8,8,0,0,1,16,0v56H208V144a8,8,0,0,1,16,0Zm-101.66,5.66a8,8,0,0,0,11.32,0l40-40a8,8,0,0,0-11.32-11.32L136,124.69V32a8,8,0,0,0-16,0v92.69L93.66,98.34a8,8,0,0,0-11.32,11.32Z\"/>","print":"<path d=\"M232,96v80H192V152H64v24H24V96c0-8.84,7.76-16,17.33-16H214.67C224.24,80,232,87.16,232,96Z\" class=\"d2\"/><path d=\"M214.67,72H200V40a8,8,0,0,0-8-8H64a8,8,0,0,0-8,8V72H41.33C27.36,72,16,82.77,16,96v80a8,8,0,0,0,8,8H56v32a8,8,0,0,0,8,8H192a8,8,0,0,0,8-8V184h32a8,8,0,0,0,8-8V96C240,82.77,228.64,72,214.67,72ZM72,48H184V72H72ZM184,208H72V160H184Zm40-40H200V152a8,8,0,0,0-8-8H64a8,8,0,0,0-8,8v16H32V96c0-4.41,4.19-8,9.33-8H214.67c5.14,0,9.33,3.59,9.33,8Zm-24-52a12,12,0,1,1-12-12A12,12,0,0,1,200,116Z\"/>","plus":"<path d=\"M216,56V200a16,16,0,0,1-16,16H56a16,16,0,0,1-16-16V56A16,16,0,0,1,56,40H200A16,16,0,0,1,216,56Z\" class=\"d2\"/><path d=\"M224,128a8,8,0,0,1-8,8H136v80a8,8,0,0,1-16,0V136H40a8,8,0,0,1,0-16h80V40a8,8,0,0,1,16,0v80h80A8,8,0,0,1,224,128Z\"/>","wave":"<path d=\"M232,128c-52,110.85-78,55.43-104,0ZM24,128H128C102,72.57,76,17.15,24,128Z\" class=\"d2\"/><path d=\"M239.24,131.4c-22,46.8-41.4,68.6-61.2,68.6-25.1,0-40.73-33.32-57.28-68.6C107.7,103.56,92.9,72,78,72c-16.4,0-36.31,37.21-46.72,59.4a8,8,0,0,1-14.48-6.8C38.71,77.8,58.16,56,78,56c25.1,0,40.73,33.32,57.28,68.6C148.3,152.44,163.1,184,178,184c16.4,0,36.31-37.21,46.72-59.4a8,8,0,0,1,14.48,6.8Z\"/>","pulse":"<path d=\"M96,40l33.52,88H56Zm104,88H129.52L160,208Z\" class=\"d2\"/><path d=\"M240,128a8,8,0,0,1-8,8H204.94l-37.78,75.58A8,8,0,0,1,160,216h-.4a8,8,0,0,1-7.08-5.14L95.35,60.76,63.28,131.31A8,8,0,0,1,56,136H24a8,8,0,0,1,0-16H50.85L88.72,36.69a8,8,0,0,1,14.76.46l57.51,151,31.85-63.71A8,8,0,0,1,200,120h32A8,8,0,0,1,240,128Z\"/>","virus":"<path d=\"M128,40a88,88,0,1,0,88,88A88,88,0,0,0,128,40Zm-20,88a20,20,0,1,1,20-20A20,20,0,0,1,108,128Z\" class=\"d2\"/><path d=\"M136,108a28,28,0,1,0-28,28A28,28,0,0,0,136,108Zm-28,12a12,12,0,1,1,12-12A12,12,0,0,1,108,120Zm68-8a16,16,0,1,1-16,16A16,16,0,0,1,176,112Zm-32,64a16,16,0,1,1-16-16A16,16,0,0,1,144,176Zm96-56H223.66a95.52,95.52,0,0,0-22.39-53.95l12.39-12.39a8,8,0,0,0-11.32-11.32L190,54.73A95.52,95.52,0,0,0,136,32.34V16a8,8,0,0,0-16,0V32.34A95.52,95.52,0,0,0,66.05,54.73L53.66,42.34A8,8,0,0,0,42.34,53.66L54.73,66.05a95.52,95.52,0,0,0-22.39,54H16a8,8,0,0,0,0,16H32.34A95.52,95.52,0,0,0,54.73,190L42.34,202.34a8,8,0,0,0,11.32,11.32l12.39-12.39a95.52,95.52,0,0,0,54,22.39V240a8,8,0,0,0,16,0V223.66A95.52,95.52,0,0,0,190,201.27l12.39,12.39a8,8,0,0,0,11.32-11.32L201.27,190A95.52,95.52,0,0,0,223.66,136H240a8,8,0,0,0,0-16ZM128,208a80,80,0,1,1,80-80A80.09,80.09,0,0,1,128,208Z\"/>","shield":"<path d=\"M216,56v56c0,96-88,120-88,120S40,208,40,112V56a8,8,0,0,1,8-8H208A8,8,0,0,1,216,56Z\" class=\"d2\"/><path d=\"M120,136V96a8,8,0,0,1,16,0v40a8,8,0,0,1-16,0Zm8,48a12,12,0,1,0-12-12A12,12,0,0,0,128,184ZM224,56v56c0,52.72-25.52,84.67-46.93,102.19-23.06,18.86-46,25.27-47,25.53a8,8,0,0,1-4.2,0c-1-.26-23.91-6.67-47-25.53C57.52,196.67,32,164.72,32,112V56A16,16,0,0,1,48,40H208A16,16,0,0,1,224,56Zm-16,0L48,56l0,56c0,37.3,13.82,67.51,41.07,89.81A128.25,128.25,0,0,0,128,223.62a129.3,129.3,0,0,0,39.41-22.2C194.34,179.16,208,149.07,208,112Z\"/>","car":"<path d=\"M184,176h40v24a8,8,0,0,1-8,8H192a8,8,0,0,1-8-8ZM32,200a8,8,0,0,0,8,8H64a8,8,0,0,0,8-8V176H32ZM194.11,44.75A8,8,0,0,0,186.8,40H69.2a8,8,0,0,0-7.31,4.75L32,112H224Z\" class=\"d2\"/><path d=\"M240,104H229.2L201.42,41.5A16,16,0,0,0,186.8,32H69.2a16,16,0,0,0-14.62,9.5L26.8,104H16a8,8,0,0,0,0,16h8v80a16,16,0,0,0,16,16H64a16,16,0,0,0,16-16V184h96v16a16,16,0,0,0,16,16h24a16,16,0,0,0,16-16V120h8a8,8,0,0,0,0-16ZM69.2,48H186.8l24.89,56H44.31ZM64,200H40V184H64Zm128,0V184h24v16Zm24-32H40V120H216ZM56,144a8,8,0,0,1,8-8H80a8,8,0,0,1,0,16H64A8,8,0,0,1,56,144Zm112,0a8,8,0,0,1,8-8h16a8,8,0,0,1,0,16H176A8,8,0,0,1,168,144Z\"/>","bolt":"<path d=\"M96,240l16-80L48,136,160,16,144,96l64,24Z\" class=\"d2\"/><path d=\"M215.79,118.17a8,8,0,0,0-5-5.66L153.18,90.9l14.66-73.33a8,8,0,0,0-13.69-7l-112,120a8,8,0,0,0,3,13l57.63,21.61L88.16,238.43a8,8,0,0,0,13.69,7l112-120A8,8,0,0,0,215.79,118.17ZM109.37,214l10.47-52.38a8,8,0,0,0-5-9.06L62,132.71l84.62-90.66L136.16,94.43a8,8,0,0,0,5,9.06l52.8,19.8Z\"/>","mount":"<path d=\"M144,52a20,20,0,1,1,20,20A20,20,0,0,1,144,52Zm49.44,55.92a8,8,0,0,0-13.77,0l-33,55.75-21-35.67H50.35L8,200H248Z\" class=\"d2\"/><path d=\"M164,80a28,28,0,1,0-28-28A28,28,0,0,0,164,80Zm0-40a12,12,0,1,1-12,12A12,12,0,0,1,164,40Zm90.88,155.92-54.56-92.08A15.87,15.87,0,0,0,186.55,96h0a15.85,15.85,0,0,0-13.76,7.84L146.63,148l-44.84-76.1a16,16,0,0,0-27.58,0L1.11,195.94A8,8,0,0,0,8,208H248a8,8,0,0,0,6.88-12.08ZM88,80l23.57,40H64.43ZM22,192l33-56h66l33,56Zm150.57,0-16.66-28.28L186.55,112,234,192Z\"/>","heart":"<path d=\"M232,102c0,66-104,122-104,122S24,168,24,102A54,54,0,0,1,78,48c22.59,0,41.94,12.31,50,32,8.06-19.69,27.41-32,50-32A54,54,0,0,1,232,102Z\" class=\"d2\"/><path d=\"M178,40c-20.65,0-38.73,8.88-50,23.89C116.73,48.88,98.65,40,78,40a62.07,62.07,0,0,0-62,62c0,70,103.79,126.66,108.21,129a8,8,0,0,0,7.58,0C136.21,228.66,240,172,240,102A62.07,62.07,0,0,0,178,40ZM128,214.8C109.74,204.16,32,155.69,32,102A46.06,46.06,0,0,1,78,56c19.45,0,35.78,10.36,42.6,27a8,8,0,0,0,14.8,0c6.82-16.67,23.15-27,42.6-27a46.06,46.06,0,0,1,46,46C224,155.61,146.24,204.15,128,214.8Z\"/>","palette":"<path d=\"M224,127.17a96.48,96.48,0,0,1-2.39,22.18A24,24,0,0,1,198.21,168H152a24,24,0,0,0-24,24,24,24,0,0,1-32,22.61C58.73,201.44,32,169.81,32,128a96,96,0,0,1,95-96C179.84,31.47,223.55,74.35,224,127.17Z\" class=\"d2\"/><path d=\"M200.77,53.89A103.27,103.27,0,0,0,128,24h-1.07A104,104,0,0,0,24,128c0,43,26.58,79.06,69.36,94.17A32,32,0,0,0,136,192a16,16,0,0,1,16-16h46.21a31.81,31.81,0,0,0,31.2-24.88,104.43,104.43,0,0,0,2.59-24A103.28,103.28,0,0,0,200.77,53.89Zm13,93.71A15.89,15.89,0,0,1,198.21,160H152a32,32,0,0,0-32,32,16,16,0,0,1-21.31,15.07C62.49,194.3,40,164,40,128a88,88,0,0,1,87.09-88h.9a88.35,88.35,0,0,1,88,87.25A88.86,88.86,0,0,1,213.81,147.6ZM140,76a12,12,0,1,1-12-12A12,12,0,0,1,140,76ZM96,100A12,12,0,1,1,84,88,12,12,0,0,1,96,100Zm0,56a12,12,0,1,1-12-12A12,12,0,0,1,96,156Zm88-56a12,12,0,1,1-12-12A12,12,0,0,1,184,100Z\"/>","globe":"<path d=\"M213.09,172.48a96,96,0,0,1-80.41,51.41l3.17-16.44a8,8,0,0,0-2-6.95l-19.74-20.33a8,8,0,0,1-1.44-8.69l13.7-30.74a8,8,0,0,1,8.38-4.67l22.82,3.08a8.11,8.11,0,0,1,3.12,1.11ZM116.71,95,129,88.24a7.46,7.46,0,0,0,1.5-1.07l26.91-24.33A8,8,0,0,0,159,53l-10.5-18.81A96.62,96.62,0,0,0,128,32,95.61,95.61,0,0,0,67.78,53.23L56,81.08A8,8,0,0,0,55.88,87l11.5,30.67a8,8,0,0,0,5.81,5l2.69.58L89.2,100a8,8,0,0,1,6.94-4h16.71A7.9,7.9,0,0,0,116.71,95Z\" class=\"d2\"/><path d=\"M128,24A104,104,0,1,0,232,128,104.11,104.11,0,0,0,128,24Zm88,104a87.62,87.62,0,0,1-6.4,32.94l-44.7-27.49a15.92,15.92,0,0,0-6.24-2.23l-22.82-3.08a16.11,16.11,0,0,0-16,7.86h-8.72l-3.8-7.86a15.91,15.91,0,0,0-11-8.67l-8-1.73L96.14,104h16.71a16.06,16.06,0,0,0,7.73-2l12.25-6.76a16.62,16.62,0,0,0,3-2.14l26.91-24.34A15.93,15.93,0,0,0,166,49.1l-.36-.65A88.11,88.11,0,0,1,216,128ZM143.31,41.34,152,56.9,125.09,81.24,112.85,88H96.14a16,16,0,0,0-13.88,8l-8.73,15.23L63.38,84.19,74.32,58.32a87.87,87.87,0,0,1,69-17ZM40,128a87.53,87.53,0,0,1,8.54-37.8l11.34,30.27a16,16,0,0,0,11.62,10l21.43,4.61L96.74,143a16.09,16.09,0,0,0,14.4,9h1.48l-7.23,16.23a16,16,0,0,0,2.86,17.37l.14.14L128,205.94l-1.94,10A88.11,88.11,0,0,1,40,128Zm102.58,86.78,1.13-5.81a16.09,16.09,0,0,0-4-13.9,1.85,1.85,0,0,1-.14-.14L120,174.74,133.7,144l22.82,3.08,45.72,28.12A88.18,88.18,0,0,1,142.58,214.78Z\"/>","compass":"<path d=\"M128,32a96,96,0,1,0,96,96A96,96,0,0,0,128,32Zm16,112L80,176l32-64,64-32Z\" class=\"d2\"/><path d=\"M128,24A104,104,0,1,0,232,128,104.11,104.11,0,0,0,128,24Zm0,192a88,88,0,1,1,88-88A88.1,88.1,0,0,1,128,216ZM172.42,72.84l-64,32a8.05,8.05,0,0,0-3.58,3.58l-32,64A8,8,0,0,0,80,184a8.1,8.1,0,0,0,3.58-.84l64-32a8.05,8.05,0,0,0,3.58-3.58l32-64a8,8,0,0,0-10.74-10.74ZM138,138,97.89,158.11,118,118l40.15-20.07Z\"/>","bell":"<path d=\"M208,192H48a8,8,0,0,1-6.88-12C47.71,168.6,56,147.81,56,112a72,72,0,0,1,144,0c0,35.82,8.3,56.6,14.9,68A8,8,0,0,1,208,192Z\" class=\"d2\"/><path d=\"M224,71.1a8,8,0,0,1-10.78-3.42,94.13,94.13,0,0,0-33.46-36.91,8,8,0,1,1,8.54-13.54,111.46,111.46,0,0,1,39.12,43.09A8,8,0,0,1,224,71.1ZM35.71,72a8,8,0,0,0,7.1-4.32A94.13,94.13,0,0,1,76.27,30.77a8,8,0,1,0-8.54-13.54A111.46,111.46,0,0,0,28.61,60.32,8,8,0,0,0,35.71,72Zm186.1,103.94A16,16,0,0,1,208,200H167.2a40,40,0,0,1-78.4,0H48a16,16,0,0,1-13.79-24.06C43.22,160.39,48,138.28,48,112a80,80,0,0,1,160,0C208,138.27,212.78,160.38,221.81,175.94ZM150.62,200H105.38a24,24,0,0,0,45.24,0ZM208,184c-10.64-18.27-16-42.49-16-72a64,64,0,0,0-128,0c0,29.52-5.38,53.74-16,72Z\"/>","siren":"<path d=\"M208,129v39H48V128a80,80,0,0,1,80.61-80C172.72,48.33,208,84.89,208,129Z\" class=\"d2\"/><path d=\"M120,16V8a8,8,0,0,1,16,0v8a8,8,0,0,1-16,0Zm80,32a8,8,0,0,0,5.66-2.34l8-8a8,8,0,0,0-11.32-11.32l-8,8A8,8,0,0,0,200,48ZM50.34,45.66A8,8,0,0,0,61.66,34.34l-8-8A8,8,0,0,0,42.34,37.66Zm87,26.45a8,8,0,1,0-2.64,15.78C153.67,91.08,168,108.32,168,128a8,8,0,0,0,16,0C184,100.6,163.93,76.57,137.32,72.11ZM232,176v24a16,16,0,0,1-16,16H40a16,16,0,0,1-16-16V176a16,16,0,0,1,16-16V128a88,88,0,0,1,88-88h.68c48.15.36,87.33,40.29,87.33,89v31A16,16,0,0,1,232,176ZM56,160H200V129c0-40-32.05-72.71-71.45-73H128a72,72,0,0,0-72,72Zm160,40V176H40v24H216Z\"/>","caret":"<path d=\"M208,96l-80,80L48,96Z\" class=\"d2\"/><path d=\"M215.39,92.94A8,8,0,0,0,208,88H48a8,8,0,0,0-5.66,13.66l80,80a8,8,0,0,0,11.32,0l80-80A8,8,0,0,0,215.39,92.94ZM128,164.69,67.31,104H188.69Z\"/>","arrow":"<path d=\"M216,128l-72,72V56Z\" class=\"d2\"/><path d=\"M221.66,122.34l-72-72A8,8,0,0,0,136,56v64H40a8,8,0,0,0,0,16h96v64a8,8,0,0,0,13.66,5.66l72-72A8,8,0,0,0,221.66,122.34ZM152,180.69V75.31L204.69,128Z\"/>","stack":"<path d=\"M224,80l-96,56L32,80l96-56Z\" class=\"d2\"/><path d=\"M230.91,172A8,8,0,0,1,228,182.91l-96,56a8,8,0,0,1-8.06,0l-96-56A8,8,0,0,1,36,169.09l92,53.65,92-53.65A8,8,0,0,1,230.91,172ZM220,121.09l-92,53.65L36,121.09A8,8,0,0,0,28,134.91l96,56a8,8,0,0,0,8.06,0l96-56A8,8,0,1,0,220,121.09ZM24,80a8,8,0,0,1,4-6.91l96-56a8,8,0,0,1,8.06,0l96,56a8,8,0,0,1,0,13.82l-96,56a8,8,0,0,1-8.06,0l-96-56A8,8,0,0,1,24,80Zm23.88,0L128,126.74,208.12,80,128,33.26Z\"/>","target":"<path d=\"M176,128a48,48,0,1,1-48-48A48,48,0,0,1,176,128Z\" class=\"d2\"/><path d=\"M221.87,83.16A104.1,104.1,0,1,1,195.67,49l22.67-22.68a8,8,0,0,1,11.32,11.32l-96,96a8,8,0,0,1-11.32-11.32l27.72-27.72a40,40,0,1,0,17.87,31.09,8,8,0,1,1,16-.9,56,56,0,1,1-22.38-41.65L184.3,60.39a87.88,87.88,0,1,0,23.13,29.67,8,8,0,0,1,14.44-6.9Z\"/>","storm":"<path d=\"M224,92a68,68,0,0,1-68,68H76A44,44,0,1,1,90.2,74.34v.11A68.06,68.06,0,0,1,224,92Z\" class=\"d2\"/><path d=\"M156,16A76.2,76.2,0,0,0,84.92,64.76,53.26,53.26,0,0,0,76,64a52,52,0,0,0,0,104h37.87L97.14,195.88A8,8,0,0,0,104,208h25.87l-16.73,27.88a8,8,0,0,0,13.72,8.24l24-40A8,8,0,0,0,144,192H118.13l14.4-24H156a76,76,0,0,0,0-152Zm0,136H76a36,36,0,0,1,0-72,38.11,38.11,0,0,1,4.78.31q-.56,3.57-.77,7.23a8,8,0,0,0,16,.92A60.06,60.06,0,1,1,156,152Z\"/>","hospital":"<path d=\"M160,48V216H128V160H80v56H48V48a8,8,0,0,1,8-8h96A8,8,0,0,1,160,48Z\" class=\"d2\"/><path d=\"M248,208h-8V128a16,16,0,0,0-16-16H168V48a16,16,0,0,0-16-16H56A16,16,0,0,0,40,48V208H32a8,8,0,0,0,0,16H248a8,8,0,0,0,0-16Zm-24-80v80H168V128ZM56,48h96V208H136V160a8,8,0,0,0-8-8H80a8,8,0,0,0-8,8v48H56Zm64,160H88V168h32ZM72,96a8,8,0,0,1,8-8H96V72a8,8,0,0,1,16,0V88h16a8,8,0,0,1,0,16H112v16a8,8,0,0,1-16,0V104H80A8,8,0,0,1,72,96Z\"/>","broadcast":"<path d=\"M160,128a32,32,0,1,1-32-32A32,32,0,0,1,160,128Z\" class=\"d2\"/><path d=\"M128,88a40,40,0,1,0,40,40A40,40,0,0,0,128,88Zm0,64a24,24,0,1,1,24-24A24,24,0,0,1,128,152Zm73.71,7.14a80,80,0,0,1-14.08,22.2,8,8,0,0,1-11.92-10.67,63.95,63.95,0,0,0,0-85.33,8,8,0,1,1,11.92-10.67,80.08,80.08,0,0,1,14.08,84.47ZM69,103.09a64,64,0,0,0,11.26,67.58,8,8,0,0,1-11.92,10.67,79.93,79.93,0,0,1,0-106.67A8,8,0,1,1,80.29,85.34,63.77,63.77,0,0,0,69,103.09ZM248,128a119.58,119.58,0,0,1-34.29,84,8,8,0,1,1-11.42-11.2,103.9,103.9,0,0,0,0-145.56A8,8,0,1,1,213.71,44,119.58,119.58,0,0,1,248,128ZM53.71,200.78A8,8,0,1,1,42.29,212a119.87,119.87,0,0,1,0-168,8,8,0,1,1,11.42,11.2,103.9,103.9,0,0,0,0,145.56Z\"/>","news":"<path d=\"M224,64V184a16,16,0,0,1-16,16H32a16,16,0,0,0,16-16V64a8,8,0,0,1,8-8H216A8,8,0,0,1,224,64Z\" class=\"d2\"/><path d=\"M88,112a8,8,0,0,1,8-8h80a8,8,0,0,1,0,16H96A8,8,0,0,1,88,112Zm8,40h80a8,8,0,0,0,0-16H96a8,8,0,0,0,0,16ZM232,64V184a24,24,0,0,1-24,24H32A24,24,0,0,1,8,184.11V88a8,8,0,0,1,16,0v96a8,8,0,0,0,16,0V64A16,16,0,0,1,56,48H216A16,16,0,0,1,232,64Zm-16,0H56V184a23.84,23.84,0,0,1-1.37,8H208a8,8,0,0,0,8-8Z\"/>","files":"<path d=\"M208,72V184a8,8,0,0,1-8,8H176V104L136,64H80V40a8,8,0,0,1,8-8h80Z\" class=\"d2\"/><path d=\"M213.66,66.34l-40-40A8,8,0,0,0,168,24H88A16,16,0,0,0,72,40V56H56A16,16,0,0,0,40,72V216a16,16,0,0,0,16,16H168a16,16,0,0,0,16-16V200h16a16,16,0,0,0,16-16V72A8,8,0,0,0,213.66,66.34ZM168,216H56V72h76.69L168,107.31v84.53c0,.06,0,.11,0,.16s0,.1,0,.16V216Zm32-32H184V104a8,8,0,0,0-2.34-5.66l-40-40A8,8,0,0,0,136,56H88V40h76.69L200,75.31Zm-56-32a8,8,0,0,1-8,8H88a8,8,0,0,1,0-16h48A8,8,0,0,1,144,152Zm0,32a8,8,0,0,1-8,8H88a8,8,0,0,1,0-16h48A8,8,0,0,1,144,184Z\"/>","search":"<path d=\"M192,112a80,80,0,1,1-80-80A80,80,0,0,1,192,112Z\" class=\"d2\"/><path d=\"M229.66,218.34,179.6,168.28a88.21,88.21,0,1,0-11.32,11.31l50.06,50.07a8,8,0,0,0,11.32-11.32ZM40,112a72,72,0,1,1,72,72A72.08,72.08,0,0,1,40,112Z\"/>","cal":"<path d=\"M216,48V88H40V48a8,8,0,0,1,8-8H208A8,8,0,0,1,216,48Z\" class=\"d2\"/><path d=\"M208,32H184V24a8,8,0,0,0-16,0v8H88V24a8,8,0,0,0-16,0v8H48A16,16,0,0,0,32,48V208a16,16,0,0,0,16,16H208a16,16,0,0,0,16-16V48A16,16,0,0,0,208,32ZM72,48v8a8,8,0,0,0,16,0V48h80v8a8,8,0,0,0,16,0V48h24V80H48V48ZM208,208H48V96H208V208Zm-96-88v64a8,8,0,0,1-16,0V132.94l-4.42,2.22a8,8,0,0,1-7.16-14.32l16-8A8,8,0,0,1,112,120Zm59.16,30.45L152,176h16a8,8,0,0,1,0,16H136a8,8,0,0,1-6.4-12.8l28.78-38.37A8,8,0,1,0,145.07,132a8,8,0,1,1-13.85-8A24,24,0,0,1,176,136,23.76,23.76,0,0,1,171.16,150.45Z\"/>","clock":"<path d=\"M224,128a96,96,0,1,1-96-96A96,96,0,0,1,224,128Z\" class=\"d2\"/><path d=\"M128,24A104,104,0,1,0,232,128,104.11,104.11,0,0,0,128,24Zm0,192a88,88,0,1,1,88-88A88.1,88.1,0,0,1,128,216Zm64-88a8,8,0,0,1-8,8H128a8,8,0,0,1-8-8V72a8,8,0,0,1,16,0v48h48A8,8,0,0,1,192,128Z\"/>","users":"<path d=\"M168,144a40,40,0,1,1-40-40A40,40,0,0,1,168,144ZM64,56A32,32,0,1,0,96,88,32,32,0,0,0,64,56Zm128,0a32,32,0,1,0,32,32A32,32,0,0,0,192,56Z\" class=\"d2\"/><path d=\"M244.8,150.4a8,8,0,0,1-11.2-1.6A51.6,51.6,0,0,0,192,128a8,8,0,0,1,0-16,24,24,0,1,0-23.24-30,8,8,0,1,1-15.5-4A40,40,0,1,1,219,117.51a67.94,67.94,0,0,1,27.43,21.68A8,8,0,0,1,244.8,150.4ZM190.92,212a8,8,0,1,1-13.85,8,57,57,0,0,0-98.15,0,8,8,0,1,1-13.84-8,72.06,72.06,0,0,1,33.74-29.92,48,48,0,1,1,58.36,0A72.06,72.06,0,0,1,190.92,212ZM128,176a32,32,0,1,0-32-32A32,32,0,0,0,128,176ZM72,120a8,8,0,0,0-8-8A24,24,0,1,1,87.24,82a8,8,0,1,0,15.5-4A40,40,0,1,0,37,117.51,67.94,67.94,0,0,0,9.6,139.19a8,8,0,1,0,12.8,9.61A51.6,51.6,0,0,1,64,128,8,8,0,0,0,72,120Z\"/>","thermo":"<path d=\"M152,138V48a32,32,0,0,0-64,0v90a56,56,0,1,0,64,0Zm-32,70a24,24,0,1,1,24-24A24,24,0,0,1,120,208Z\" class=\"d2\"/><path d=\"M212,56a28,28,0,1,0,28,28A28,28,0,0,0,212,56Zm0,40a12,12,0,1,1,12-12A12,12,0,0,1,212,96Zm-84,57V88a8,8,0,0,0-16,0v65a32,32,0,1,0,16,0Zm-8,47a16,16,0,1,1,16-16A16,16,0,0,1,120,200Zm40-66V48a40,40,0,0,0-80,0v86a64,64,0,1,0,80,0Zm-40,98a48,48,0,0,1-27.42-87.4A8,8,0,0,0,96,138V48a24,24,0,0,1,48,0v90a8,8,0,0,0,3.42,6.56A48,48,0,0,1,120,232Z\"/>","sparkle":"<path d=\"M194.82,151.43l-55.09,20.3-20.3,55.09a7.92,7.92,0,0,1-14.86,0l-20.3-55.09-55.09-20.3a7.92,7.92,0,0,1,0-14.86l55.09-20.3,20.3-55.09a7.92,7.92,0,0,1,14.86,0l20.3,55.09,55.09,20.3A7.92,7.92,0,0,1,194.82,151.43Z\" class=\"d2\"/><path d=\"M197.58,129.06,146,110l-19-51.62a15.92,15.92,0,0,0-29.88,0L78,110l-51.62,19a15.92,15.92,0,0,0,0,29.88L78,178l19,51.62a15.92,15.92,0,0,0,29.88,0L146,178l51.62-19a15.92,15.92,0,0,0,0-29.88ZM137,164.22a8,8,0,0,0-4.74,4.74L112,223.85,91.78,169A8,8,0,0,0,87,164.22L32.15,144,87,123.78A8,8,0,0,0,91.78,119L112,64.15,132.22,119a8,8,0,0,0,4.74,4.74L191.85,144ZM144,40a8,8,0,0,1,8-8h16V16a8,8,0,0,1,16,0V32h16a8,8,0,0,1,0,16H184V64a8,8,0,0,1-16,0V48H152A8,8,0,0,1,144,40ZM248,88a8,8,0,0,1-8,8h-8v8a8,8,0,0,1-16,0V96h-8a8,8,0,0,1,0-16h8V72a8,8,0,0,1,16,0v8h8A8,8,0,0,1,248,88Z\"/>","cube":"<path d=\"M128,129.09V232a8,8,0,0,1-3.84-1l-88-48.16a8,8,0,0,1-4.16-7V80.2a8,8,0,0,1,.7-3.27Z\" class=\"d2\"/><path d=\"M223.68,66.15,135.68,18h0a15.88,15.88,0,0,0-15.36,0l-88,48.17a16,16,0,0,0-8.32,14v95.64a16,16,0,0,0,8.32,14l88,48.17a15.88,15.88,0,0,0,15.36,0l88-48.17a16,16,0,0,0,8.32-14V80.18A16,16,0,0,0,223.68,66.15ZM128,32h0l80.34,44L128,120,47.66,76ZM40,90l80,43.78v85.79L40,175.82Zm96,129.57V133.82L216,90v85.78Z\"/>","plant":"<path d=\"M138.54,149.46C106.62,96.25,149.18,43.05,239.63,48.37,245,138.82,191.75,181.39,138.54,149.46ZM16.26,88.26c-3.8,64.61,34.21,95,72.21,72.21C111.27,122.47,80.87,84.46,16.26,88.26Z\" class=\"d2\"/><path d=\"M247.63,47.89a8,8,0,0,0-7.52-7.52c-51.76-3-93.32,12.74-111.18,42.22-11.8,19.48-11.78,43.16-.16,65.74a71.37,71.37,0,0,0-14.17,26.95L98.33,159c7.82-16.33,7.52-33.36-1-47.49C84.09,89.73,53.62,78,15.79,80.27a8,8,0,0,0-7.52,7.52c-2.23,37.83,9.46,68.3,31.25,81.5A45.82,45.82,0,0,0,63.44,176,54.58,54.58,0,0,0,87,170.33l25,25V224a8,8,0,0,0,16,0V194.51a55.61,55.61,0,0,1,12.27-35,73.91,73.91,0,0,0,33.31,8.4,60.9,60.9,0,0,0,31.83-8.86C234.89,141.21,250.67,99.65,247.63,47.89ZM86.06,146.74l-24.41-24.4a8,8,0,0,0-11.31,11.31l24.41,24.41c-9.61,3.18-18.93,2.39-26.94-2.46C32.47,146.31,23.79,124.32,24,96c28.31-.25,50.31,8.47,59.6,23.81C88.45,127.82,89.24,137.14,86.06,146.74Zm111.06-1.36c-13.4,8.11-29.15,8.73-45.15,2l53.69-53.7a8,8,0,0,0-11.31-11.32L140.65,136c-6.76-16-6.15-31.76,2-45.15,13.94-23,47-35.8,89.33-34.83C232.94,98.34,220.14,131.44,197.12,145.38Z\"/>","radar":"<path d=\"M160,128a32,32,0,1,1-32-32A32,32,0,0,1,160,128Z\" class=\"d2\"/><path d=\"M232,120h-8.34A96.14,96.14,0,0,0,136,32.34V24a8,8,0,0,0-16,0v8.34A96.14,96.14,0,0,0,32.34,120H24a8,8,0,0,0,0,16h8.34A96.14,96.14,0,0,0,120,223.66V232a8,8,0,0,0,16,0v-8.34A96.14,96.14,0,0,0,223.66,136H232a8,8,0,0,0,0-16Zm-96,87.6V200a8,8,0,0,0-16,0v7.6A80.15,80.15,0,0,1,48.4,136H56a8,8,0,0,0,0-16H48.4A80.15,80.15,0,0,1,120,48.4V56a8,8,0,0,0,16,0V48.4A80.15,80.15,0,0,1,207.6,120H200a8,8,0,0,0,0,16h7.6A80.15,80.15,0,0,1,136,207.6ZM128,88a40,40,0,1,0,40,40A40,40,0,0,0,128,88Zm0,64a24,24,0,1,1,24-24A24,24,0,0,1,128,152Z\"/>","lifebuoy":"<path d=\"M195.88,195.88l-39.6-39.6a40,40,0,0,0,0-56.56l39.6-39.6A96,96,0,0,1,195.88,195.88ZM60.12,60.12a96,96,0,0,0,0,135.76l39.6-39.6a40,40,0,0,1,0-56.56Z\" class=\"d2\"/><path d=\"M128,24A104,104,0,1,0,232,128,104.11,104.11,0,0,0,128,24Zm39.1,131.79a47.84,47.84,0,0,0,0-55.58l28.5-28.49a87.83,87.83,0,0,1,0,112.56ZM96,128a32,32,0,1,1,32,32A32,32,0,0,1,96,128Zm88.28-67.6L155.79,88.9a47.84,47.84,0,0,0-55.58,0L71.72,60.4a87.83,87.83,0,0,1,112.56,0ZM60.4,71.72l28.5,28.49a47.84,47.84,0,0,0,0,55.58L60.4,184.28a87.83,87.83,0,0,1,0-112.56ZM71.72,195.6l28.49-28.5a47.84,47.84,0,0,0,55.58,0l28.49,28.5a87.83,87.83,0,0,1-112.56,0Z\"/>"};
  function ic(n, c) { if (PH[n]) return '<svg viewBox="0 0 256 256" fill="currentColor" class="ic2" aria-hidden="true"' + (c ? ' style="color:' + c + '"' : '') + '>' + PH[n] + '</svg>'; return '<svg viewBox="0 0 24 24" fill="none" stroke="' + (c || "currentColor") + '" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">' + (P[n] || "") + '</svg>'; }
  var CATICON = {"geológica": "mount", "meteorológica": "sun", "hidrológica": "water", "climatológica": "fire", "biológica": "virus", "tecnológica": "bolt", "antropogénica": "car"};
  var NIVCOL = ["#2e9e5b", "#f5b700", "#f26a1b", "#d7263d"];
  var NIVTXT = ["Verde", "Amarilla", "Naranja", "Roja"];

  var PAGINA = (location.pathname.split("/").pop() || "index.html");
  function header(activo, tabs) {
    var ctx = NAVUI.contexto(PAGINA, location.hash.slice(1), location.search), nvh = NAVUI.html(ctx);   /* el menú sale del manifiesto único de nav.js */
    var segs = function (k, arr) { return '<div class="nx-seg" data-k="' + k + '">' + arr.map(function (a) { return '<button type="button" data-v="' + a[0] + '">' + a[1] + '</button>'; }).join("") + '</div>'; };
    var ap = '<div class="nx-g nx-ap"><button class="ghost" id="btnAp" type="button" aria-haspopup="true" aria-expanded="false" data-tip="Tema, estilo de los botones, fondo y movimiento">' + ic("palette") + '<span class="nx-lb">Apariencia</span></button><div class="nx-p nx-app" role="dialog" aria-label="Apariencia">' +
      '<div class="nx-aps"><b>Tema</b>' + segs("tema", [["dark", "Oscuro"], ["light", "Claro"]]) + '</div>' +
      '<div class="nx-aps"><b>Estilo de botones</b>' + segs("estilo", [["cristal", "Cristal"], ["globmaps", "GlobMaps"], ["relieve", "Relieve 3D"], ["plano", "Plano"]]) + '</div>' +
      '<div class="nx-aps"><b>Fondo</b>' + segs("fondo", [["auto", "Automático"], ["lluvia", "Lluvias"], ["inundacion", "Inundaciones"], ["sequia", "Sequías"], ["granizo", "Granizadas"], ["sismo", "Sismos"], ["deslizamiento", "Derrumbes"], ["calor", "Olas de calor"], ["incendio", "Incendios"], ["volcan", "Volcanes"], ["mundo", "Mundo"], ["globo", "Globo"], ["relieve", "Relieve"], ["red", "Red"], ["off", "Sin fondo"]]) + '<small>Automático cambia de fondo cada cierto tiempo.</small></div>' +
      '<div class="nx-aps"><b>Movimiento</b>' + segs("mov", [["on", "Animado"], ["off", "Reducido"]]) + '</div></div></div>';
    var h = '<div class="hdr"><div class="hdr-row"><a class="logo" href="index.html" aria-label="Sala de Situación Bolivia · ir al parte de situación"><img src="marca/marca.svg" alt="" width="40" height="40"></a>' +
      '<div class="ttl"><h1>Sala de Situación · Bolivia</h1><div class="sub">Vigilancia de eventos con datos abiertos · actualización automática cada 30 min</div></div><span class="live off" id="live"><i></i><span id="liveT">cargando…</span></span><span class="sp"></span>' +
      '<nav class="nv" aria-label="Menú principal">' + nvh + '</nav>' +
      '<span class="util">' + NAVUI.botonBuscar() + ap + '<button class="ghost" id="btnTour" type="button" data-tip="Recorrido guiado de esta página (1 minuto)">' + ic("help") + '<span class="nx-lb">Guía de uso</span></button></span></div>';
    document.getElementById("hdr").innerHTML = h + '</div>'; (function () { var e = document.getElementById("hdr"); function hh() { document.documentElement.style.setProperty("--hh", e.offsetHeight + "px"); } hh(); setTimeout(hh, 250); setTimeout(hh, 1200); window.addEventListener("resize", hh); if (window.ResizeObserver) new ResizeObserver(hh).observe(e); var mn = false; window.addEventListener("scroll", function () { var v = window.scrollY > 160; if (v !== mn) { mn = v; e.classList.toggle("min", v); } }, {passive: true}); })(); if (!window.__tips) { window.__tips = 1; tips(); }
    menus(); NAVUI.init();
    /* indicador de actualización en todas las páginas, aunque no usen el cargador común */
    setTimeout(function () { try { S.cargar("eventos_unificados.json").then(function (d) { if (d && d.generado) live(d.generado); var ev = eventos(d); NAVUI.datos(ev, conteoTipos(ev, Date.now())); }).catch(function () {}); } catch (e) {} }, 0);
    var bg = document.getElementById("btnTour"); if (bg) bg.onclick = function () { (window.SALA_GUIA || guiaPagina)(); };
  }
  /* ruta de migas de las páginas: la genera nav.js desde el manifiesto (si no cargó, al menos el inicio) */
  function migas(extra) { return (window.NAVUI && NAVUI.migas) ? NAVUI.migas(extra) : '<a href="index.html">Hoy</a>'; }
  /* menús desplegables del encabezado y panel de apariencia */
  function menus() {
    var root = document.documentElement, grupos = [].slice.call(document.querySelectorAll(".hdr .nx-g")), tmo = null;
    function cierra(salvo) { grupos.forEach(function (g) { if (g !== salvo) { g.classList.remove("open"); var b = g.querySelector("button"); b && b.setAttribute("aria-expanded", "false"); } }); }
    function ajusta(g) {
      var p = g.querySelector(".nx-p"); if (!p) return; p.style.left = ""; p.style.right = ""; p.style.transformOrigin = "";
      var w = p.offsetWidth, r = g.getBoundingClientRect(), W = document.documentElement.clientWidth;
      if (r.left + w > W - 12) { if (r.right - w >= 12) { p.style.left = "auto"; p.style.right = "0"; p.style.transformOrigin = "top right"; } else p.style.left = (12 - r.left) + "px"; }
    }
    function abre(g) { cierra(g); ajusta(g); g.classList.add("open"); var b = g.querySelector("button"); b && b.setAttribute("aria-expanded", "true"); }
    /* los paneles cerrados también deben quedar dentro de la ventana (si no, aparece una barra de desplazamiento horizontal) */
    var reajusta = function () { grupos.forEach(function (g) { if (!g.classList.contains("open")) ajusta(g); }); };
    reajusta(); window.addEventListener("load", reajusta); window.addEventListener("resize", reajusta);
    grupos.forEach(function (g) {
      var b = g.querySelector("button");
      b.addEventListener("click", function (e) { e.stopPropagation(); g.classList.contains("open") ? cierra() : abre(g); });
      g.addEventListener("mouseenter", function () { if (g.classList.contains("ap") || !window.matchMedia("(hover:hover)").matches) return; clearTimeout(tmo); tmo = setTimeout(function () { abre(g); }, 90); });
      g.addEventListener("mouseleave", function () { if (g.classList.contains("ap")) return; clearTimeout(tmo); tmo = setTimeout(function () { g.classList.remove("open"); b.setAttribute("aria-expanded", "false"); }, 240); });
      g.addEventListener("click", function (e) { if (e.target.closest(".nx-i")) cierra(); });
      /* teclado (patrón «disclosure» del W3C): ↓ abre y entra al panel · ←/→ cambian de área · ↑/↓ recorren el panel · Esc cierra y devuelve el foco · Tab hacia afuera cierra */
      function enfocables() { return [].slice.call(g.querySelectorAll(".nx-p a[href], .nx-p input, .nx-p button")).filter(function (x) { return !x.disabled && x.getClientRects().length; }); }
      /* el panel recién abierto sigue «invisible» durante la transición y el navegador no deja enfocarlo: se reintenta hasta que entre el foco */
      function entra() { var n = 0; (function intenta() { var f = enfocables()[0]; if (f) f.focus(); if (g.contains(document.activeElement) && document.activeElement !== b) return; if (++n < 10) setTimeout(intenta, 30); })(); }
      g.addEventListener("keydown", function (e) {
        var k = e.key, dentro = !!e.target.closest(".nx-p");
        if (k === "Escape" && g.classList.contains("open")) { e.stopPropagation(); cierra(); b.focus(); }
        else if (!dentro && e.target === b && k === "ArrowDown") { e.preventDefault(); abre(g); entra(); }
        else if (!dentro && e.target === b && (k === "ArrowRight" || k === "ArrowLeft")) {
          var o = grupos[(grupos.indexOf(g) + (k === "ArrowRight" ? 1 : -1) + grupos.length) % grupos.length], ob = o.querySelector("button"); if (ob) { e.preventDefault(); ob.focus(); }
        } else if (dentro && (k === "ArrowDown" || k === "ArrowUp")) {
          var L = enfocables(), i = L.indexOf(e.target); if (i >= 0) { e.preventDefault(); L[(i + (k === "ArrowDown" ? 1 : -1) + L.length) % L.length].focus(); }
        }
      });
      g.addEventListener("focusout", function () { setTimeout(function () { if (g.classList.contains("open") && !g.contains(document.activeElement) && !g.matches(":hover")) { g.classList.remove("open"); b.setAttribute("aria-expanded", "false"); } }, 0); });
    });
    document.addEventListener("click", function (e) { if (!e.target.closest(".hdr .nx-g")) cierra(); });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape") cierra(); });
    function get(k, d) { try { return localStorage.getItem(k) || d; } catch (e) { return d; } }
    function set(k, v) { try { localStorage.setItem(k, v); } catch (e) {} }
    function marca() {
      var cur = {tema: root.getAttribute("data-theme") || "dark", estilo: root.getAttribute("data-estilo") || "cristal", fondo: (window.FONDO && FONDO.modo && FONDO.modo()) || get("sala_fondo", "auto"), mov: root.getAttribute("data-mov") || "on"};
      [].forEach.call(document.querySelectorAll(".nx-app .nx-seg"), function (sg) { [].forEach.call(sg.querySelectorAll("button"), function (b) { b.classList.toggle("on", b.dataset.v === cur[sg.dataset.k]); }); });
    }
    var P = document.querySelector(".nx-app"); if (P) P.addEventListener("click", function (e) {
      var b = e.target.closest("button[data-v]"); if (!b) return; var k = b.parentNode.dataset.k, v = b.dataset.v;
      if (k === "tema") { if (root.getAttribute("data-theme") === v) return; set("sala_theme", v); location.reload(); return; }
      if (k === "estilo") { root.setAttribute("data-estilo", v); set("sala_estilo", v); }
      if (k === "mov") { root.setAttribute("data-mov", v); set("sala_mov", v); if (window.FONDO && FONDO.set) FONDO.set(get("sala_fondo", "auto")); }
      if (k === "fondo") { set("sala_fondo", v); if (window.FONDO && FONDO.set) FONDO.set(v); }
      marca();
    });
    marca(); setTimeout(marca, 600);
  }
  /* guía contextual: funciona en todas las páginas; solo muestra los pasos cuyos elementos existen */
  function guiaPagina() {
    var G = {
      "modulo.html": [["#tiposnav", "Cambiar de tipo de evento", "Estos botones pequeños solo sirven para <b>pasar de un módulo a otro</b>. «Impacto en salud» es una vista transversal: reúne las víctimas de todos los tipos."], [".mhero", "Qué es este módulo", "Define el tipo de evento y de dónde vienen sus datos."], ["#mbar", "Barra del módulo", "Izquierda: <b>saltar a una sección</b> de esta página. Derecha: <b>acciones</b> (informe del período, buscar un hecho, imprimir, descargar)."], ["#s-mapa", "Mapa", "Capas, mapa base y vista 3D. El punto muestra cada hecho con ubicación."], ["#s-graf", "Gráficos", "Cada gráfico dice qué mide y su período."], ["#s-reg", "Registro", "Tabla completa de los eventos del período."]],
      "informes.html": [["#opciones", "Tres tipos de informe", "Elija según lo que necesite: de <b>un hecho</b> puntual, de <b>un tema</b> (enfermedad, lugar, tipo de hecho) o de un <b>período</b> consolidado."], ["#s1", "Informe de un hecho", "Busque el hecho y ábralo: mapa, tabla, gráficos y PDF."], ["#s2", "Informe de un período", "Consolidado por fechas, departamento, fuente y tipo."]],
      "tema.html": [["#q", "Escriba el tema", "Una enfermedad, un lugar o un tipo de hecho. Ej.: sarampión, dengue Caranavi, bloqueo."], ["#go", "Buscar", "Reúne todo lo registrado, une las notas del mismo hecho y calcula la confianza."]],
      "fuentes.html": [[".wrap", "Estado de las fuentes", "Cada fuente indica si funciona y cuándo respondió por última vez."]]
    }[PAGINA] || [];
    var pasos = [{t: "Menú principal", x: "Cinco áreas: <b>Hoy</b> (qué pasa ahora), <b>Amenazas</b> (un tipo de evento a fondo), <b>Territorio</b> (un lugar), <b>Informes</b> y <b>Datos y fuentes</b>. Cada menú dice para qué sirve cada opción; <b>Buscar</b> (Ctrl+K) encuentra cualquier cosa.", sel: ".hdr .nv"}].concat(G.map(function (g) { return {t: g[1], x: g[2], sel: g[0]}; })).filter(function (p) { return document.querySelector(p.sel); });
    tour(pasos);
  }
  function tips() {
    var el = document.createElement("div"); el.className = "tipbox"; document.body.appendChild(el);
    function ocultar() { el.style.display = "none"; }
    document.addEventListener("mouseover", function (e) {
      var t = e.target.closest && e.target.closest("[data-tip]"); if (!t || !t.dataset.tip) return ocultar();
      el.textContent = t.dataset.tip; el.style.display = "block";
      var r = t.getBoundingClientRect(), w = el.offsetWidth, x = Math.min(Math.max(8, r.left + r.width / 2 - w / 2), innerWidth - w - 8), y = r.bottom + 10;
      if (y + el.offsetHeight > innerHeight - 8) y = r.top - el.offsetHeight - 10; el.style.left = x + "px"; el.style.top = y + "px";
    });
    document.addEventListener("mouseout", function (e) { if (!e.relatedTarget || !(e.relatedTarget.closest && e.relatedTarget.closest("[data-tip]"))) ocultar(); });
    document.addEventListener("scroll", ocultar, true); document.addEventListener("click", ocultar, true);
  }
  function ago(ms) { var m = Math.round((Date.now() - ms) / 60000); if (m < 1) return "hace instantes"; if (m < 60) return "hace " + m + " min"; if (m < 2880) return "hace " + Math.round(m / 60) + " h"; return "hace " + Math.round(m / 1440) + " días"; }
  function live(ms) { var el = document.getElementById("live"); if (!el || !ms) return; var v = (Date.now() - ms) < 3 * 3600e3; el.className = "live" + (v ? "" : " off"); document.getElementById("liveT").textContent = "Datos " + ago(ms); el.title = "Última actualización: " + S.fecha(ms) + " (hora La Paz)"; }

  function opt(p) { return S.cargar(p).catch(function () { return null; }); }
  /* ---- Una sola construcción y un solo conteo de eventos para TODAS las páginas (el menú y las tarjetas del inicio muestran los mismos números) ---- */
  var DIA_MS = 864e5, EVC = {g: null, n: -1, ev: null};
  function eventos(ud) {   /* reclasificados, sin lo ajeno a Bolivia y con las notas del mismo hecho unidas; se recuerda por «generado» */
    var A = (ud && ud.eventos) || [];
    if (!EVC.ev || EVC.g !== (ud && ud.generado) || EVC.n !== A.length) EVC = {g: ud && ud.generado, n: A.length, ev: unirHechos(A.filter(function (e) { return !fueraDeAlcance(e); }).map(reclasifica))};
    return EVC.ev.slice();
  }
  function unico(A) {   /* los focos de calor cuentan una vez por municipio (el registro más reciente): no importa el orden de la lista */
    var mejor = {};
    A.forEach(function (e) { if (e.origen === "foco") { var k = e.lugar || e.id; if (!mejor[k] || (e.ts || 0) > (mejor[k].ts || 0)) mejor[k] = e; } });
    return A.filter(function (e) { return e.origen !== "foco" || mejor[e.lugar || e.id] === e; });
  }
  function listaTipo(ev, c, ahora) { return unico(ev.filter(function (e) { return e.categoria === c && e.origen !== "modelo" && e.ts > ahora - 30 * DIA_MS; })); }
  function resumenTipo(L, ahora) {
    var d24 = L.filter(function (e) { return e.ts > ahora - DIA_MS; });
    function mx(A) { return A.reduce(function (a, e) { return Math.max(a, e.nivel == null ? -1 : e.nivel); }, -1); }
    return {n30: L.length, n24: d24.length, mx: mx(L), mx24: mx(d24)};
  }
  function conteoTipos(ev, ahora) { var r = {}; S.CAT.slice(0, 7).forEach(function (c) { r[c] = resumenTipo(listaTipo(ev, c, ahora), ahora); }); return r; }
  function datos(avance) {   /* avance(n, total): cuántos archivos llegaron (la portada lo muestra mientras carga) */
    var k = ["eventos_unificados", "transito", "data", "focos_puntos", "focos_complejos", "sequia", "caudales", "sismos_oficiales", "senamhi_alertas", "epidemio_oficial", "focos_propension", "focos_detectados", "estado_fuentes", "textos_hechos"];
    var rutas = k.map(function (n) { return n + ".json"; }).concat(["geo_dep.geojson", "geo_mun.geojson", "geo_pais.geojson"]), hechos = 0;
    return Promise.all(rutas.map(function (ru) { return opt(ru).then(function (x) { if (avance) { try { avance(++hechos, rutas.length); } catch (e) {} } return x; }); })).then(function (r) {
      var o = {}; k.forEach(function (n, i) { o[n] = r[i]; }); o.geoDep = r[k.length]; o.geoMun = r[k.length + 1]; o.geoPais = r[k.length + 2]; o.ev = unirHechos(((o.eventos_unificados && o.eventos_unificados.eventos) || []).filter(function (e) { return !fueraDeAlcance(e); }).map(reclasifica)); try { live(o.eventos_unificados && o.eventos_unificados.generado); } catch (e) {} return o;
    });
  }
  function css(v) { return getComputedStyle(document.documentElement).getPropertyValue(v).trim(); }
  /* ECharts en toda la Sala, lo cree quien lo cree (varios módulos crean los suyos): letra mínima de 11 px y fechas en español («13/12», no «Dec») */
  (function () {
    var MIN = 11;
    function dia(v) { var d = new Date(v); return ("0" + d.getDate()).slice(-2) + "/" + ("0" + (d.getMonth() + 1)).slice(-2); }
    function sanea(o, n) {
      if (!o || typeof o !== "object" || n > 7) return;
      if (Array.isArray(o)) { o.forEach(function (x) { sanea(x, n + 1); }); return; }
      Object.keys(o).forEach(function (k) {
        if (k === "data" || k === "source" || k === "dataset") return;   /* los datos no llevan estilo de letra */
        var v = o[k];
        if (k === "fontSize" && typeof v === "number" && v < MIN) o[k] = MIN;
        else if (v && typeof v === "object") sanea(v, n + 1);
      });
    }
    function opcion(o) {
      if (!o || typeof o !== "object") return;
      sanea(o, 0);
      [].concat(o.xAxis || [], o.yAxis || [], o.singleAxis || []).forEach(function (a) {
        if (a && a.type === "time") { a.axisLabel = a.axisLabel || {}; if (!a.axisLabel.formatter) a.axisLabel.formatter = dia; if (a.axisLabel.hideOverlap == null) a.axisLabel.hideOverlap = true; }
      });
    }
    if (window.echarts && !echarts.__sala) {
      echarts.__sala = 1; var ini = echarts.init;
      echarts.init = function () {
        var c = ini.apply(this, arguments), so = c.setOption;
        c.setOption = function (o) { try { opcion(o); } catch (e) {} return so.apply(this, arguments); };
        return c;
      };
    }
  })();
  var CH = [];
  function chart(el, option, h) {
    if (typeof el === "string") el = document.getElementById(el); if (!el) return null;
    var dark = document.documentElement.getAttribute("data-theme") === "dark", ink = css("--ink") || "#0f1b2d", mut = css("--mut") || "#5b6b82", line = css("--line") || "#e1e7f0";
    var c = echarts.init(el, null, {renderer: "canvas"});
    var base = {textStyle: {fontFamily: "Inter,system-ui,sans-serif", color: ink}, animationDuration: 600, tooltip: {confine: true, backgroundColor: dark ? "#1b2433" : "#fff", borderColor: line, textStyle: {color: ink, fontSize: 12.5}}, legend: {textStyle: {color: mut}, type: "scroll"}};
    Object.keys(option).forEach(function (k) { base[k] = option[k]; });
    [].concat(base.xAxis || [], base.yAxis || []).forEach(function (a) { a.axisLabel = Object.assign({color: mut}, a.axisLabel || {}); a.axisLine = a.axisLine || {lineStyle: {color: line}}; a.splitLine = a.splitLine || {lineStyle: {color: line, opacity: .7}}; });
    if (base.legend && !base.legend.textStyle) base.legend.textStyle = {color: ink}; if (base.legend && !base.legend.type) base.legend.type = "scroll";
    c.setOption(base); CH.push(c); return c;
  }
  window.addEventListener("resize", function () { CH.forEach(function (c) { try { c.resize(); } catch (e) {} }); });
  window.addEventListener("beforeprint", function () { CH.forEach(function (c) { try { c.resize({width: "auto"}); } catch (e) {} }); });
  try { matchMedia("print").addListener(function () { CH.forEach(function (c) { try { c.resize(); } catch (e) {} }); }); } catch (e) {}
  function resizeAll() { setTimeout(function () { CH.forEach(function (c) { try { c.resize(); } catch (e) {} }); }, 30); }

  function confBadge(e) {
    var c = e && e.confianza; if (!c) return "";
    var cl = {Alta: "ba", Media: "bm", Baja: "bb"}[c.nivel] || "bb";
    var tit = "Triangulación: " + S.esc((c.familias || []).join(" + ")) + (c.fuentes_independientes ? " · " + c.fuentes_independientes + " fuente(s) independiente(s)" : "") + (c.copias ? " · " + c.copias + " copia(s) de agencia, no suman" : "");
    if (e.oficial && c.nivel === "Baja") return '<span class="badge bo" title="Aviso de una fuente oficial; todavía ninguna otra fuente independiente lo respalda. ' + tit + '">Oficial · sin otra fuente</span>';
    return '<span class="badge ' + cl + '" title="' + tit + '">Confianza ' + c.nivel.toLowerCase() + '</span>';
  }
  function badgeOrigen(e) {
    var o = e.origen;
    if (o === "prensa") return '<span class="badge bp">Prensa · preliminar</span>';
    if (o === "foco") return '<span class="badge bo">Satélite NASA FIRMS</span>';
    if (o === "modelo" || o === "sequia" || o === "caudal") return '<span class="badge bn">Modelo abierto · indicador</span>';
    if (o === "gdacs" || o === "usgs") return '<span class="badge bo">Sistema internacional</span>';
    return '<span class="badge bo">Fuente oficial</span>';
  }
  function nivBadge(e) { return S.badgeNivel(e); }
  function catChip(c) { return '<span style="display:inline-flex;align-items:center;gap:5px"><span style="width:10px;height:10px;border-radius:3px;background:' + (S.COLCAT[c] || "#999") + '"></span>' + S.esc(c) + '</span>'; }

  /* guía interactiva */
  function tour(steps) {
    var i = 0, bg, hl, box;
    function fin() { [bg, hl, box].forEach(function (x) { x && x.remove(); }); try { localStorage.setItem("sala_tour", "1"); } catch (e) {} }
    function paso() {
      var s = steps[i], el = s.sel && document.querySelector(s.sel);
      if (s.antes) s.antes();
      setTimeout(function () {
        el = s.sel && document.querySelector(s.sel);
        if (el) el.scrollIntoView({block: "center", behavior: "instant"});
        var r = el ? el.getBoundingClientRect() : null;
        if (!hl) { bg = document.createElement("div"); hl = document.createElement("div"); hl.className = "tour-hl"; box = document.createElement("div"); box.className = "tour-box"; document.body.appendChild(hl); document.body.appendChild(box); }
        if (r) { hl.style.cssText = "left:" + (r.left - 6) + "px;top:" + (r.top - 6) + "px;width:" + (r.width + 12) + "px;height:" + (r.height + 12) + "px"; } else { hl.style.cssText = "left:50%;top:40%;width:0;height:0"; }
        box.innerHTML = '<h3>' + S.esc(s.t) + '</h3><p>' + s.x + '</p><div class="row"><span class="st">' + (i + 1) + ' de ' + steps.length + '</span><button class="btn s" id="tSalir">Salir</button>' + (i ? '<button class="btn s" id="tAnt">Anterior</button>' : '') + '<button class="btn p s" id="tSig">' + (i < steps.length - 1 ? "Siguiente" : "Terminar") + '</button></div>';
        var bw = Math.min(380, innerWidth - 24), top = r ? (r.bottom + 14 + 230 < innerHeight ? r.bottom + 14 : Math.max(12, r.top - 14 - 210)) : innerHeight * .3, left = r ? Math.min(Math.max(12, r.left), innerWidth - bw - 12) : (innerWidth - bw) / 2;
        box.style.cssText = "width:" + bw + "px;left:" + left + "px;top:" + top + "px";
        document.getElementById("tSalir").onclick = fin; document.getElementById("tSig").onclick = function () { if (i < steps.length - 1) { i++; paso(); } else fin(); };
        var a = document.getElementById("tAnt"); if (a) a.onclick = function () { i--; paso(); };
      }, s.antes ? 250 : 0);
    }
    paso();
  }
  function descargarXlsx(nombre, filas, hoja) {
    function go() { var ws = XLSX.utils.json_to_sheet(filas), wb = XLSX.utils.book_new(); XLSX.utils.book_append_sheet(wb, ws, hoja || "Datos"); XLSX.writeFile(wb, nombre); }
    if (window.XLSX) return go(); var s = document.createElement("script"); s.src = "https://cdnjs.cloudflare.com/ajax/libs/xlsx/0.18.5/xlsx.full.min.js"; s.onload = go; s.onerror = function () { alert("No se pudo cargar el generador de Excel. Use CSV."); }; document.head.appendChild(s);
  }
  function filasXls(evs) { return evs.map(function (e) { return {ID: e.id, "Fecha (La Paz)": S.fecha(e.ts), Origen: S.ORIGEN[e.origen] || e.origen, Categoría: e.categoria, Título: e.titulo, Nivel: e.nivel_txt, Oficial: e.oficial ? "sí" : "no", Confianza: e.confianza ? e.confianza.nivel : "", Lugar: e.lugar, Departamentos: (e.departamentos || []).join("; "), Latitud: e.lat, Longitud: e.lon, Fuente: e.fuente, Enlace: e.url, Detalle: (e.detalle || "").slice(0, 500)}; }); }
  return {tips: tips, S: S, ic: ic, migas: migas, eventos: eventos, unico: unico, listaTipo: listaTipo, resumenTipo: resumenTipo, conteoTipos: conteoTipos, CATICON: CATICON, NIVCOL: NIVCOL, NIVTXT: NIVTXT, header: header, guia: guiaPagina, tour: tour, live: live, ago: ago, datos: datos, chart: chart, resizeAll: resizeAll, confBadge: confBadge, badgeOrigen: badgeOrigen, nivBadge: nivBadge, catChip: catChip, tour: tour, descargarXlsx: descargarXlsx, filasXls: filasXls, css: css};
})();
