/* Ecosistema (portada): cuenta de qué se trata el sistema con cifras reales — qué es, para qué sirve, de dónde toma la información,
   cómo la gestiona, cómo la triangula y qué rastro deja — y mide su crecimiento.
   Datos: ecosistema.json (lo escribe ecosistema.py en cada ciclo) y los eventos de 30 días que ya calcula app.js (la misma base que
   las tarjetas por tipo, para que ninguna cifra contradiga a otra). Nada se estima: sin dato → «sin dato».
   Cada indicador tiene su ficha de metadatos (botón ⓘ): qué mide, cómo se calcula, fuente, actualización y límites. */
var ECO = (function () {
  "use strict";
  var S = window.SALA, X = window.S2, DIA = 864e5;
  var ST = {ctx: null, json: undefined, pidio: false};

  /* ---------- fichas de metadatos: una por indicador y por etapa ---------- */
  var LAB_I = ["Qué mide", "Cómo se calcula", "Fuente", "Se actualiza", "Límites"];
  var LAB_E = ["Qué hace", "Cómo lo hace", "Archivo", "Se actualiza", "Límites"];
  var META = {
    portales: {t: "Portales con lectura vigente", k: "i",
      a: "Portales de medios e instituciones que la sala logró leer en su última corrida, sobre el total registrado.",
      b: "Con lectura = tiene método de lectura y ningún fallo seguido. El total es el registro de portales: prensa, radio, televisión, agencias, instituciones, gobernaciones, SEDES, municipios, cooperación y ONG.",
      c: "captacion_estado.json · captacion.py",
      d: "En cada ciclo (≈ 15 min). Cada corrida lee el núcleo de medios y, por turnos, el resto del registro.",
      e: "Un portal sin lectura puede estar caído, haber cambiado de formato o bloquear servidores: su contenido no se estima. Tras 4 fallos seguidos se reintenta una vez al día."},
    plataformas: {t: "Plataformas epidemiológicas con lectura", k: "i",
      a: "Plataformas de vigilancia epidemiológica (SEDES, instituciones nacionales, organismos internacionales, redes humanitarias) que la sala logró leer, sobre las registradas.",
      b: "Con lectura = la corrida recuperó al menos un documento o boletín de esa plataforma. Los boletines en PDF se leen para extraer enfermedades, departamentos y frases del propio documento.",
      c: "epidemio_oficial.json · epidemio_fuentes.py",
      d: "En el ciclo completo (cada 3 h).",
      e: "Las plataformas que cargan con JavaScript o bloquean a servidores aparecen como «sin lectura»; no se inventa su contenido."},
    eventos30: {t: "Eventos únicos, 30 días", k: "i",
      a: "Eventos distintos registrados en los últimos 30 días, de todas las fuentes y de los siete tipos de amenaza.",
      b: "Cuenta de la base unificada sin pronósticos de modelo; los focos de calor cuentan una vez por municipio. Es la misma base de las tarjetas por tipo de amenaza.",
      c: "eventos_unificados.json · unificar.py",
      d: "En cada ciclo (≈ 15 min).",
      e: "Un evento es un registro distinto, no una persona ni un caso confirmado. Las notas de prensa y los modelos son información preliminar."},
    confianza: {t: "Eventos con confianza media o alta", k: "i",
      a: "Parte de los eventos respaldados por dos o más fuentes independientes.",
      b: "Cada medio de prensa distinto que cuenta el hecho suma 1 y cada familia no periodística (oficial nacional, satélite, internacional, modelo) con un evento relacionado (misma categoría, departamento compatible, ≤ 72 h) suma 1. Alta = 3 o más · Media = 2 · Baja = 1.",
      c: "eventos_unificados.json, campo confianza · unificar.py",
      d: "En cada ciclo; un evento reciente puede subir de nivel cuando otras fuentes lo recogen.",
      e: "Baja no significa falso: significa sin confirmar. Los modelos son indicadores, no alertas oficiales."},
    enlace: {t: "Eventos con enlace a su fuente", k: "i",
      a: "Eventos que conservan el enlace a la página o al registro de donde salieron.",
      b: "Eventos de los últimos 30 días con una dirección http(s) en el campo url, sobre el total de esa misma base.",
      c: "eventos_unificados.json, campo url",
      d: "En cada ciclo (≈ 15 min).",
      e: "El enlace prueba de dónde salió el dato, no que sea cierto: eso lo evalúa la triangulación."},
    hechos: {t: "Hechos unificados", k: "i",
      a: "Hechos distintos que resultan de agrupar las notas de prensa y los reportes oficiales que cuentan lo mismo.",
      b: "Cuenta de hechos frente a la suma de notas agrupadas en ellos (campo n). Los medios son los distintos citados en esos hechos.",
      c: "hechos.json · motor_hechos.py",
      d: "En cada ciclo (≈ 15 min).",
      e: "Agrupar es automático (mismo tipo, lugar, fechas y titulares parecidos): puede unir o separar de más. Los hechos dudosos se listan para revisión."},
    clasificador: {t: "Acierto del clasificador", k: "i",
      a: "Con qué frecuencia el clasificador acierta el tipo de amenaza (y el estado: ocurrido, alerta, prevención u opinión) de un titular.",
      b: "Exactitud en validación cruzada de 5 vueltas sobre titulares revisados; en cada vuelta, los ejemplos de prueba no se usan para entrenar.",
      c: "ml_estado.json · aprender.py",
      d: "Se reentrena y se vuelve a medir una vez al día.",
      e: "Los titulares fueron etiquetados por Claude y están por validar con el CCES: la cifra describe al sistema sobre esos ejemplos, no sobre la realidad."},
    puerta: {t: "Peligros que pasan la puerta de captación", k: "i",
      a: "De los titulares que sí son peligro, cuántos deja pasar la puerta de captación.",
      b: "Sensibilidad = peligros detectados / peligros reales, con solo palabras clave y con el modelo; misma validación cruzada.",
      c: "puerta_metricas.json · aprender.py",
      d: "Se vuelve a medir una vez al día.",
      e: "Contrapartida: con el modelo también pasan más titulares que no son peligro; el motor de hechos los descarta después."},
    cobertura: {t: "Cobertura de la captación por tipo de institución", k: "i",
      a: "Qué parte de los portales registrados de cada tipo se pudo leer en la última corrida.",
      b: "Con lectura / registrados, por categoría. Donde hay poca lectura hay un punto ciego: ahí el sistema depende de otras fuentes.",
      c: "captacion_estado.json · captacion.py",
      d: "En cada ciclo (≈ 15 min).",
      e: "Mide si se pudo leer, no la calidad del contenido. Un portal sin lectura no se descarta: se reintenta."},
    rastro: {t: "Rastro de un dato", k: "i",
      a: "Muestra, para un evento real, lo que guarda el sistema: fuente, enlace, fecha, clasificación, ubicación y fuentes que lo respaldan.",
      b: "Entre los eventos de 30 días con enlace, de tipo conocido y respaldados por dos o más familias, se elige el de más familias y fuentes en los últimos 7 días. Cada campo sale del propio registro; si falta uno, no se muestra.",
      c: "eventos_unificados.json",
      d: "En cada ciclo; el ejemplo cambia con los datos.",
      e: "El rastro prueba de dónde salió el dato, no que sea cierto."},
    crecimiento: {t: "Crecimiento del ecosistema", k: "i",
      a: "Cómo evolucionan en el tiempo las fuentes registradas, las que se leen, los eventos, los hechos y lo aprendido (medios consolidados y hechos cerrados).",
      b: "Una fila por día (hora de Bolivia) con el último estado del día. Fuentes registradas = portales + plataformas epidemiológicas. Las barras parten de cero.",
      c: "ecosistema.json · ecosistema.py",
      d: "En cada ciclo; la fila del día se reemplaza.",
      e: "Las filas anteriores al primer ciclo con este módulo se reconstruyeron del historial de versiones del repositorio, con las mismas definiciones. «Eventos en la base» cuenta lo que hay en eventos_unificados.json cada día. Las series de aprendizaje empiezan el día en que se activó el módulo: antes no existían y no se reconstruyen."},
    a_medios: {t: "Medios que consolidan", k: "i",
      a: "Con qué frecuencia otra fuente independiente respalda los hechos en que aparece cada medio de prensa, y en qué etapa de consolidación está su historial.",
      b: "Cuando un hecho se cierra (7 días sin actividad) se suma una sola vez a los contadores de cada medio que lo publicó. Respaldo = (hechos respaldados + 6 × promedio de todos los medios) / (hechos + 6): con pocos casos un medio se parece al promedio. «Respaldado» = lo recogió otro medio independiente o una fuente oficial, satelital o internacional (un modelo no confirma). Etapas: en prueba (menos de 8 hechos), en consolidación (8 a 24) y consolidada (25 o más). Desde 8 hechos, el respaldo ajusta entre 0,75 y 1,25 el peso del medio en el puntaje de credibilidad (no cambia el nivel Alta, Media o Baja, que solo cuenta fuentes).",
      c: "aprendizaje.json · aprendizaje.py",
      d: "En cada ciclo (≈ 15 min). Los contadores se acumulan y nunca se reinician.",
      e: "Mide respaldo posterior, no veracidad: un hecho sin respaldo no es falso, y un medio local sin competencia puede parecer poco respaldado. No hay verdad de referencia validada por el CCES. La copia solo se detecta si el titular es casi idéntico."},
    a_variables: {t: "Variables críticas", k: "i",
      a: "Qué características de un hecho se asocian con que termine respaldado por una fuente oficial, satelital o internacional.",
      b: "Información mutua, en bits, entre cada variable (tipo de peligro, departamento, medios independientes, clase del primer medio, cifras, rapidez de la segunda fuente y fiabilidad media de los medios) y el respaldo posterior: 0 = la variable no ayuda a anticiparlo. Se calcula con hechos cerrados de los tipos que tienen canal oficial (geológica, meteorológica, hidrológica, climatológica y biológica). Una variable solo se llama «crítica» si su relación con el respaldo supera al azar (prueba G de independencia, con corrección de Bonferroni por las siete variables comparadas, p < 0,05); con pocos casos casi cualquier variable parece útil por casualidad. Solo se nombran categorías con 15 hechos o más.",
      c: "aprendizaje.json · aprendizaje.py",
      d: "En cada ciclo; crece con cada hecho que se cierra.",
      e: "Asociación, no causa. El tipo de peligro pesa en parte porque algunas amenazas (por ejemplo, los focos de calor) siempre las registra un satélite. Etiquetas débiles: no hay verdad de referencia validada por el CCES."},
    a_calibracion: {t: "Calibración del nivel de confianza", k: "i",
      a: "Qué tan bien separa el criterio «n medios independientes o más» a los hechos que luego respalda una fuente oficial, satelital o internacional de los que no.",
      b: "Para n = 2, 3 y 4: sensibilidad = respaldados que el criterio ya marcaba / respaldados; especificidad = no respaldados que dejó fuera / no respaldados; VPP = respaldados entre los que marcó. J de Youden = sensibilidad + especificidad − 1 (0 = no discrimina, 1 = perfecto). Solo se sugiere otro umbral con 60 hechos resueltos o más, 15 o más de cada clase y una mejora de J de 0,10 o más. Bajo 0,2 se lee como «discrimina poco» (criterio del sistema).",
      c: "aprendizaje.json · aprendizaje.py",
      d: "En cada ciclo; crece con cada hecho que se cierra.",
      e: "Etiquetas débiles: «respaldo posterior» no es «verdad». Los umbrales vigentes (Alta: 3 o más, Media: 2) no se cambian solos: el sistema mide y sugiere; cambiarlos exige validación del CCES."},
    e_captar: {t: "Etapa 1 · Captar", k: "e",
      a: "Lee portales de medios e instituciones, plataformas epidemiológicas y fuentes técnicas (sismos, satélite, modelos, avisos oficiales).",
      b: "Cada corrida lee el núcleo de medios y, por turnos, el resto del registro (los menos recientes primero). Lo que bloquea la lectura automática se declara «sin acceso»: no se rellena.",
      c: "captacion.py · ejecutar.py → captacion_estado.json",
      d: "Ciclo rápido cada ≈ 15 min; ciclo completo cada 3 h.",
      e: "Las redes sociales sin sesión iniciada no se leen: se registra la cuenta, no su contenido."},
    e_clasificar: {t: "Etapa 2 · Clasificar", k: "e",
      a: "Decide si una nota es un peligro, de qué tipo y si ya ocurrió, es alerta, prevención u opinión.",
      b: "Reglas de palabras clave y un clasificador estadístico entrenado con titulares revisados: entra la nota que detectan las palabras o que el modelo reconoce. Un agente de IA revisa solo los casos dudosos y queda marcado.",
      c: "clasificador.py · aprender.py → ml_estado.json",
      d: "Cada ciclo; el modelo se reentrena una vez al día.",
      e: "Los ejemplos de validación fueron etiquetados por Claude y están por validar con el CCES."},
    e_unificar: {t: "Etapa 3 · Unificar", k: "e",
      a: "Agrupa en un solo hecho las notas que cuentan lo mismo, para contar cada hecho una vez.",
      b: "Mismo tipo de amenaza, mismo lugar, actividad cercana y titulares parecidos. Los focos de calor cuentan una vez por municipio.",
      c: "unificar.py · motor_hechos.py → eventos_unificados.json, hechos.json",
      d: "En cada ciclo (≈ 15 min).",
      e: "Agrupar es automático y puede unir o separar de más; los hechos dudosos se listan para que una persona los revise."},
    e_triangular: {t: "Etapa 4 · Triangular", k: "e",
      a: "Cuenta cuántas fuentes independientes respaldan cada evento.",
      b: "Cada medio de prensa distinto suma 1 (un medio con dos nombres cuenta uno y los que repiten el mismo titular de agencia cuentan uno) y cada familia no periodística (oficial nacional, satélite, internacional, modelo) con un evento relacionado suma 1. Alta = 3 o más · Media = 2 · Baja = 1. La misma regla vale para eventos y hechos.",
      c: "triangulacion.py (regla única) → campo confianza de eventos_unificados.json y nc de hechos.json",
      d: "En cada ciclo (≈ 15 min).",
      e: "Baja significa que aún no la respalda otra fuente, no que sea falsa. La copia solo se detecta si el titular es casi idéntico. Los modelos son indicadores, no alertas oficiales."},
    e_publicar: {t: "Etapa 5 · Trazar y publicar", k: "e",
      a: "Pone la información a disposición con su rastro: web, boletines PDF y datos abiertos.",
      b: "Cada evento conserva fuente, enlace, método de ubicación y fecha. Se publican GeoJSON (RFC 7946), CAP 1.2, CSV y Data Package, y boletines diarios (07:00), semanales, mensuales y anuales.",
      c: "exportar_abiertos.py · reporte_pdf.py → docs/",
      d: "En cada ciclo (≈ 15 min).",
      e: "Información preliminar de fuentes abiertas: no reemplaza los comunicados oficiales."}
  };

  /* ---------- utilidades ---------- */
  function esc(s) { return S.esc(s == null ? "" : String(s)); }
  function nf(n) { return n == null || isNaN(n) ? null : Number(n).toLocaleString("es-BO"); }
  function sd() { return '<span class="eco-sd">sin dato</span>'; }
  function ph() { return '<span class="eco-sk" role="img" aria-label="calculando"></span>'; }   /* cifra que aún se calcula (llegan los eventos) */
  function num(n, suf) { var s = nf(n); return s == null ? sd() : esc(s) + (suf ? "<small>" + esc(suf) + "</small>" : ""); }
  /* porcentaje de una razón 0–1; con «abajo» nunca redondea hacia 100 (99,97 % se muestra 99,9 %) */
  function pct(x, dec, abajo) {
    if (x == null || isNaN(x)) return null;
    var v = x * 100, s;
    if (abajo && v < 100) s = (Math.floor(v * 10 + 1e-9) / 10).toFixed(1); else s = dec ? (Math.round(v * 10) / 10).toFixed(1) : String(Math.round(v));
    return s.replace(".", ",").replace(/,0$/, "");
  }
  function pnum(x, dec, abajo) { var s = pct(x, dec, abajo); return s == null ? sd() : s + "<small>%</small>"; }
  function ib(id) { return '<button type="button" class="eco-i" data-m="' + id + '" aria-expanded="false" aria-label="Ficha del indicador: ' + esc((META[id] || {}).t || "") + '" title="Ficha del indicador">i</button>'; }
  function ok(u) { return /^https?:\/\//i.test(u || ""); }
  function dm(d) { return d ? String(d).slice(8, 10) + "/" + String(d).slice(5, 7) : ""; }
  function get(o, ruta) { var r = ruta.split("."), c = o; for (var i = 0; i < r.length; i++) { if (c == null) return null; c = c[r[i]]; } return c == null ? null : c; }

  /* ---------- fichas (ventana emergente accesible) ---------- */
  var pop = null, popBtn = null;
  function cerrar() {
    if (pop && pop.parentNode) pop.parentNode.removeChild(pop);
    if (popBtn) popBtn.setAttribute("aria-expanded", "false");
    pop = null; popBtn = null;
  }
  function abrir(btn) {
    var id = btn.getAttribute("data-m"), m = META[id]; if (!m) return;
    if (popBtn === btn) { cerrar(); return; }
    cerrar();
    var L = m.k === "e" ? LAB_E : LAB_I;
    pop = document.createElement("div"); pop.className = "eco-pop"; pop.setAttribute("role", "dialog"); pop.setAttribute("aria-label", "Ficha: " + m.t);
    pop.innerHTML = '<button type="button" class="eco-cz" aria-label="Cerrar la ficha">×</button><h4>' + esc(m.t) + "</h4><dl>" +
      ["a", "b", "c", "d", "e"].map(function (k, i) { return "<dt>" + L[i] + "</dt><dd>" + esc(m[k]) + "</dd>"; }).join("") + "</dl>";
    document.body.appendChild(pop);
    var r = btn.getBoundingClientRect(), W = document.documentElement.clientWidth, w = pop.offsetWidth, h = pop.offsetHeight, px = window.pageXOffset, py = window.pageYOffset;
    var left = Math.min(Math.max(px + 8, px + r.right - w), px + W - w - 8), top = py + r.bottom + 8;
    if (r.bottom + h + 16 > window.innerHeight && r.top > h + 16) top = py + r.top - h - 8;
    pop.style.left = left + "px"; pop.style.top = top + "px";
    btn.setAttribute("aria-expanded", "true"); popBtn = btn;
    pop.querySelector(".eco-cz").onclick = function () { cerrar(); btn.focus(); };
  }
  document.addEventListener("click", function (ev) {
    var b = ev.target && ev.target.closest ? ev.target.closest(".eco-i") : null;
    if (b) { abrir(b); return; }
    if (pop && !pop.contains(ev.target)) cerrar();
  });
  document.addEventListener("keydown", function (ev) { if (ev.key === "Escape" && pop) { var b = popBtn; cerrar(); if (b) b.focus(); } });
  window.addEventListener("resize", cerrar);

  /* ---------- datos ---------- */
  function cargar() {
    if (ST.pidio) return;
    ST.pidio = true;
    SALA.cargar("ecosistema.json")
      .then(function (j) { ST.json = j && j.actual ? j : null; }, function () { ST.json = null; }).then(pintarYa);
  }
  /* cifras que salen de los eventos de 30 días (misma base que las tarjetas) */
  function cliente(c) {
    c = c || {};   /* sin eventos todavía: la presentación ya se muestra y estas cifras llegan después */
    var A = c.ev30 || [], n = A.length, conf = c.conf || {}, con = A.filter(function (e) { return ok(e.url); }).length;
    return {n: n, ma: (conf.Alta || 0) + (conf.Media || 0), alta: conf.Alta || 0, media: conf.Media || 0, baja: conf.Baja || 0, enlaces: con, base: (c.ev || []).length};
  }

  /* ---------- presentación ---------- */
  var PROP = [
    ["radar", "#4da3ff", "Vigilar", "Las siete amenazas de la Ley 602 en los 9 departamentos y 339 municipios, en un solo lugar."],
    ["target", "#f5b700", "Corroborar", "Cada evento se contrasta con fuentes independientes: oficiales, satélite, modelos y prensa."],
    ["search", "#35c98a", "Trazar", "Cada dato conserva fuente, enlace, método y fecha. Lo que falta se muestra como «sin dato»."],
    ["plant", "#a67cff", "Crecer", "Suma fuentes, aprende de cada corrección y mide su propia calidad a la vista de todos."]
  ];
  function vital(id, col, valor, etiqueta, detalle) {
    return '<div class="eco-v" style="--c:' + col + '">' + ib(id) + '<div class="eco-n">' + valor + '</div><div class="eco-l">' + etiqueta + '</div><div class="eco-d">' + detalle + "</div></div>";
  }
  function hero(c, J) {
    var esp = !c, K = cliente(c), cap = get(J, "actual.captacion") || {}, P = cap.portales, E = cap.plataformas_epi, Hh = get(J, "actual.hechos"), Cl = get(J, "actual.clasificador");
    var v = [
      vital("portales", "#4da3ff", P ? num(P.con_lectura, "/ " + nf(P.registrados)) : sd(), "Portales con lectura vigente", E ? nf(E.con_lectura) + " de " + nf(E.registradas) + " plataformas epidemiológicas" : "plataformas epidemiológicas: sin dato"),
      vital("eventos30", "#19b8a6", K.n ? num(K.n) : (esp ? ph() : sd()), "Eventos únicos, 30 días", (get(J, "actual.base.eventos") != null ? nf(get(J, "actual.base.eventos")) : (esp ? "…" : nf(K.base))) + " en la base completa"),
      vital("confianza", "#f5b700", K.n ? pnum(K.ma / K.n) : (esp ? ph() : sd()), "Con confianza media o alta", K.n ? nf(K.ma) + " de " + nf(K.n) + " eventos: 2 o más fuentes independientes" : (esp ? "calculando con los eventos de 30 días…" : "sin dato")),
      vital("enlace", "#35c98a", K.n ? pnum(K.enlaces / K.n, 0, true) : (esp ? ph() : sd()), "Con enlace a su fuente", "cada evento guarda su fuente y su fecha"),
      vital("hechos", "#a67cff", Hh ? num(Hh.total) : sd(), "Hechos unificados", Hh ? "de " + nf(Hh.notas) + " notas de " + nf(Hh.medios) + " medios" : "sin dato"),
      vital("clasificador", "#ff8a3d", Cl && Cl.tipo ? pnum(Cl.tipo.exactitud, 1) : sd(), "Acierto del clasificador", Cl ? "tipo de amenaza · " + nf(Cl.revisados) + " titulares revisados" : "sin dato")
    ].join("");
    var Hs = (J && J.historial) || [], crec = "";
    if (Hs.length > 1) {
      var fs = Hs.map(function (x) { return x.portales == null ? null : x.portales + (x.plataformas || 0); }), i0 = -1, i1 = -1;
      fs.forEach(function (y, i) { if (y != null) { if (i0 < 0) i0 = i; i1 = i; } });
      var sp = i0 >= 0 && i1 > i0 ? spark(fs) : null;
      if (sp) crec = '<a class="eco-gs" href="#ecoCrec" data-act="ir" data-to="ecoCrec" style="--c:#4da3ff"><div><b>El ecosistema crece solo</b><span>' + nf(fs[i0]) + " → " + nf(fs[i1]) + " fuentes registradas desde el " + dm(Hs[i0].dia) + '</span></div><div class="eco-sp" role="img" aria-label="Fuentes registradas: de ' + nf(fs[i0]) + " a " + nf(fs[i1]) + '"><svg viewBox="0 0 100 40" preserveAspectRatio="none" aria-hidden="true"><path class="a" d="' + sp.a + '"/><path class="l" d="' + sp.l + '"/></svg><i style="left:' + sp.x.toFixed(1) + "%;top:" + sp.y.toFixed(1) + '%"></i></div></a>';
    }
    var pr = PROP.map(function (p) { return '<div class="eco-p" style="--c:' + p[1] + '"><span class="eco-pi">' + X.ic(p[0]) + '</span><div><b>' + p[2] + "</b><span>" + esc(p[3]) + "</span></div></div>"; }).join("");
    var h = '<div class="eco-h"><div class="eco-h-l"><div class="eco-eye"><span class="eco-live"><i></i>Ecosistema automático</span><span>Vigilancia de amenazas que afectan la salud pública</span>' +
      '<button type="button" class="eco-x" data-act="ocultar">Ocultar presentación</button></div>' +
      '<h2 class="eco-t" id="ecoT">Qué está pasando en Bolivia, <em>quién lo confirma</em> y de dónde sale cada dato</h2>' +
      '<p class="eco-sub">Sistema que capta información abierta de instituciones, sensores, satélites, modelos y prensa; la unifica en eventos, mide cuántas fuentes independientes los respaldan y guarda el rastro de cada dato. Funciona solo y se amplía con cada fuente nueva.</p>' +
      '<div class="eco-prop">' + pr + '</div><div class="eco-cta"><a class="btn p" href="#ecoSecT" data-act="ir">Cómo funciona</a><a class="btn" href="fuentes.html">Fuentes y método</a></div></div>' +
      '<div class="eco-h-r"><div class="eco-ph"><b>Pulso del ecosistema</b><span>cifras reales del último ciclo</span></div><div class="eco-vit">' + v + "</div>" + crec + "</div></div>" +
      '<div class="eco-min"><b>Sala de Situación · Bolivia</b><span>vigilancia automática de amenazas que afectan la salud pública</span><button type="button" class="btn s" data-act="mostrar">Mostrar presentación</button></div>';
    var el = document.getElementById("ecoHero"); if (!el) return;
    el.innerHTML = h;
    var min = false; try { min = localStorage.getItem("sala_eco_hero") === "min"; } catch (e) {}
    el.className = "eco-hero" + (min ? " min" : ""); el.style.minHeight = "";   /* el alto reservado en index.html solo evita el salto mientras llegan los datos */
    el.setAttribute("aria-labelledby", "ecoT");
  }

  /* ---------- sección «Cómo trabaja la sala» ---------- */
  function etapa(n, col, icono, titulo, id, valor, etiqueta, texto, extra, pie) {
    return '<article class="eco-st" style="--c:' + col + '">' + ib(id) + '<div class="eco-sh"><span class="eco-no">' + n + '</span><span class="eco-si">' + X.ic(icono) + "</span><h3>" + titulo + "</h3></div>" +
      '<div class="eco-n">' + valor + '</div><div class="eco-l">' + etiqueta + "</div>" + (extra || "") + "<p>" + texto + "</p>" + (pie ? '<div class="eco-f">' + pie + "</div>" : "") + "</article>";
  }
  function flujo(c, J) {
    var K = cliente(c), cap = get(J, "actual.captacion") || {}, P = cap.portales, E = cap.plataformas_epi, T = cap.fuentes_tecnicas, U = cap.ultima_corrida, Hh = get(J, "actual.hechos"), Cl = get(J, "actual.clasificador");
    var e1 = etapa(1, "#4da3ff", "broadcast", "Captar", "e_captar", U ? num(U.notas_leidas) : sd(), "notas leídas en la última corrida",
      (P ? nf(P.registrados) + " portales de medios e instituciones" : "Portales de medios e instituciones") + (E ? ", " + nf(E.registradas) + " plataformas epidemiológicas" : "") + (T ? " y " + nf(T.n) + " fuentes técnicas" : "") + " (sismos, satélite, modelos, avisos oficiales).", "",
      U ? "Corrida de <b>" + nf(Math.round(U.segundos)) + " s</b> · " + nf(U.portales_en_turno) + " portales en turno" : "");
    var resc = U && U.rescatadas_por_modelo != null ? nf(U.rescatadas_por_modelo) + " de " + nf((U.pasan_por_palabras || 0) + U.rescatadas_por_modelo) : null;
    var e2 = etapa(2, "#19b8a6", "sparkle", "Clasificar", "e_clasificar", Cl && Cl.tipo ? pnum(Cl.tipo.exactitud, 1) : sd(), "acierto en el tipo de amenaza",
      "Un clasificador entrenado con titulares revisados decide si la nota es un peligro, de qué tipo y si ya ocurrió, es alerta, prevención u opinión.", "",
      resc ? "<b>" + resc + "</b> notas de peligro las rescató el modelo (las palabras clave no las veían)" : "");
    var e3 = etapa(3, "#a67cff", "stack", "Unificar", "e_unificar", Hh ? num(Hh.notas) + "<small>→ " + esc(nf(Hh.total)) + "</small>" : sd(), "notas agrupadas en hechos",
      "Las notas que cuentan lo mismo (tipo, lugar, fechas y titulares parecidos) se unen: cada hecho se cuenta una vez, con todos sus medios.", "",
      Hh ? "<b>" + nf(Hh.medios) + "</b> medios distintos · " + nf(Hh.con_corroboracion) + " hechos corroborados por otra fuente" : "");
    var tot = K.n || 1, seg = K.n ? '<div class="eco-seg" role="img" aria-label="Alta ' + K.alta + ', media ' + K.media + ", baja " + K.baja + '"><i style="width:' + K.alta / tot * 100 + '%;background:#0b9d6b"></i><i style="width:' + K.media / tot * 100 + '%;background:#d9a400"></i><i style="width:' + K.baja / tot * 100 + '%;background:#7a8aa3"></i></div>' +
      '<div class="eco-leg"><span><i style="background:#0b9d6b"></i>Alta <b>' + nf(K.alta) + '</b></span><span><i style="background:#d9a400"></i>Media <b>' + nf(K.media) + '</b></span><span><i style="background:#7a8aa3"></i>Baja <b>' + nf(K.baja) + "</b></span></div>" : "";
    var e4 = etapa(4, "#f5b700", "compass", "Triangular", "e_triangular", K.n ? pnum(K.ma / K.n) : sd(), "con confianza media o alta",
      "Se cuentan las fuentes independientes que respaldan cada evento: cada medio distinto y cada familia oficial, satélite, internacional o modelo.", seg, "<b>Alta</b>: 3 o más · <b>Media</b>: 2 · <b>Baja</b>: 1 fuente");
    var e5 = etapa(5, "#35c98a", "files", "Trazar y publicar", "e_publicar", K.n ? pnum(K.enlaces / K.n, 0, true) : sd(), "con enlace a su fuente",
      "Cada evento guarda fuente, enlace, método de ubicación y fecha, y se publica en la web, en boletines PDF y en datos abiertos.",
      '<div class="eco-std"><span>GeoJSON</span><span>CAP 1.2</span><span>CSV</span><span>Data Package</span></div>', '<a href="fuentes.html">Ver datos abiertos y método →</a>');
    return '<div class="eco-flow">' + e1 + e2 + e3 + e4 + e5 + "</div>";
  }
  var CAT = {prensa: "Prensa", television: "Televisión", radio: "Radio", agencia: "Agencias", oficial: "Instituciones nacionales", gobernacion: "Gobernaciones", sedes: "SEDES", internacional: "Cooperación internacional", ong: "ONG y redes", municipio: "Municipios"};
  function fila(txt, frac, col, val) {
    return '<div class="eco-r" style="--c:' + col + '"><span>' + txt + '</span><span class="eco-tr"><i style="width:' + Math.max(0, Math.min(100, frac * 100)).toFixed(1) + '%"></i></span><em>' + val + "</em></div>";
  }
  function vacio(txt) { return '<p class="eco-nota">' + esc(txt) + "</p>"; }
  function tCobertura(J) {
    var P = get(J, "actual.captacion.portales"), cab = '<h2><span class="i">' + X.ic("broadcast") + "</span>¿Qué tan completa es la captación?" + "</h2>";
    var body;
    if (!P || !P.por_categoria) body = vacio("El estado de la captación aún no está disponible: se genera en el próximo ciclo.");
    else {
      var K = Object.keys(P.por_categoria).sort(function (a, b) { return P.por_categoria[b].n - P.por_categoria[a].n || a.localeCompare(b); });
      body = '<div class="eco-rows">' + K.map(function (k) {
        var c = P.por_categoria[k], f = c.n ? c.con_lectura / c.n : 0;
        return fila(esc(CAT[k] || k), f, f >= .7 ? "#2e9e5b" : f >= .4 ? "#d9a400" : "#f26a1b", nf(c.con_lectura) + " de " + nf(c.n));
      }).join("") + "</div>" + '<p class="eco-nota"><b>' + nf(P.con_lectura) + " de " + nf(P.registrados) + "</b> portales con lectura vigente. Los que no responden se muestran, no se rellenan: ahí el sistema depende de otras fuentes. " + '<a href="fuentes.html#cob">Ver portal por portal →</a></p>';
    }
    return '<div class="card eco-card">' + ib("cobertura") + cab + '<div class="cap">Portales registrados de cada tipo y los que se pudieron leer en la última corrida.</div>' + body + "</div>";
  }
  function tCalidad(J) {
    var Cl = get(J, "actual.clasificador"), cab = '<h2><span class="i">' + X.ic("sparkle") + "</span>¿Cuánto acierta el clasificador?" + "</h2>", body;
    if (!Cl || !Cl.tipo) body = vacio("La calidad medida aún no está disponible: se calcula una vez al día.");
    else {
      var pu = Cl.puerta;
      body = '<div class="eco-rows">' + fila("Tipo de amenaza", Cl.tipo.exactitud, "#19b8a6", pct(Cl.tipo.exactitud, 1) + " %") + fila("Estado del hecho", (Cl.estado || {}).exactitud || 0, "#19b8a6", pct((Cl.estado || {}).exactitud, 1) + " %") + "</div>" +
        (pu ? '<div class="eco-sub2">Peligros reales que pasan la puerta</div><div class="eco-rows">' + fila("Solo palabras clave", pu.sensibilidad_palabras, "#7a8aa3", pct(pu.sensibilidad_palabras, 1) + " %") + fila("Con modelo", pu.sensibilidad_modelo, "#4da3ff", pct(pu.sensibilidad_modelo, 1) + " %") + "</div>" : "") +
        '<p class="eco-nota">Validación cruzada con <b>' + nf(Cl.revisados) + "</b> titulares revisados, etiquetados por Claude y <b>por validar con el CCES</b>: miden al sistema sobre esos ejemplos, no sobre la realidad." +
        (pu ? " Contrapartida: con el modelo pasan más titulares que no son peligro (" + pct(pu.falsos_positivos_modelo, 1) + " % de los difíciles, frente a " + pct(pu.falsos_positivos_palabras, 1) + " %); el motor de hechos los descarta después." : "") + ' <a href="fuentes.html#ia-c">Método y medidas →</a></p>';
    }
    return '<div class="card eco-card">' + ib("clasificador") + cab + '<div class="cap">Exactitud medida sobre titulares revisados; se vuelve a medir cada día.</div>' + body + "</div>";
  }
  function elegir(A) {
    var ahora = Date.now(), B = A.filter(function (e) { return ok(e.url) && e.categoria !== "otra" && e.confianza && (e.confianza.familias || []).length >= 2; });
    if (!B.length) B = A.filter(function (e) { return ok(e.url) && e.confianza; });
    if (!B.length) return null;
    var R = B.filter(function (e) { return (e.ts || 0) > ahora - 7 * DIA; }); if (R.length) B = R;
    B.sort(function (a, b) { return (b.confianza.familias || []).length - (a.confianza.familias || []).length || (b.confianza.fuentes_independientes || 0) - (a.confianza.fuentes_independientes || 0) || (b.ts || 0) - (a.ts || 0); });
    return B[0];
  }
  var FILTRO = {regla: "reglas de palabras clave", modelo: "modelo estadístico", ia: "agente de IA"};
  function tRastro(c) {
    var e = elegir(c.ev30 || []), cab = '<h2><span class="i">' + X.ic("search") + "</span>Siga el rastro de un dato" + "</h2>", body;
    if (!e) body = vacio("Aún no hay un evento con varias fuentes para mostrar.");
    else {
      var cf = e.confianza || {}, tipo = e.categoria ? e.categoria.charAt(0).toUpperCase() + e.categoria.slice(1) : "";
      var li = function (k, v) { return "<li><b>" + k + "</b>" + v + "</li>"; };
      body = '<a class="eco-tt" href="evento.html?id=' + encodeURIComponent(e.id) + '">' + esc(String(e.titulo || "").replace(/\s+/g, " ").slice(0, 150)) + "</a>" +
        '<ol class="eco-tz" style="list-style:none">' +
        li("Origen", esc(e.fuente || "sin dato") + (ok(e.url) ? ' · <a href="' + esc(e.url) + '" target="_blank" rel="noopener">abrir la fuente ↗</a>' : "")) +
        li("Captado", esc(S.fecha(e.ts))) +
        li("Clasificado", esc(tipo) + (e.filtro && FILTRO[e.filtro] ? " · por " + FILTRO[e.filtro] : "")) +
        li("Ubicado", esc(e.lugar || "sin ubicar") + (e.metodo ? " · " + esc(e.metodo) : "")) +
        li("Respaldado por", (cf.familias || []).map(function (f) { return '<span class="eco-chip">' + esc(f) + "</span>"; }).join("") + "<br>" + nf(cf.fuentes_independientes) + " fuentes independientes" + (cf.medios ? " (" + nf(cf.medios) + " medios de prensa)" : "") + (cf.puntaje != null ? " · puntaje " + nf(cf.puntaje) : "")) +
        li("Identificador", '<span class="eco-id">' + esc(e.id) + "</span>") + "</ol>" +
        '<p class="eco-nota"><a href="evento.html?id=' + encodeURIComponent(e.id) + '">Abrir la ficha completa del evento →</a></p>';
    }
    return '<div class="card eco-card">' + ib("rastro") + cab + '<div class="cap">Un evento real, con todo lo que el sistema guarda de él.</div>' + body + "</div>";
  }
  function spark(v) {
    var mx = 0, n = v.length, W = 100, H = 40, pad = 4, pts = [];
    v.forEach(function (y) { if (y != null && y > mx) mx = y; });
    if (!mx) return null;
    v.forEach(function (y, i) { if (y != null) pts.push([n > 1 ? i / (n - 1) * W : W, H - pad - y / mx * (H - 2 * pad)]); });
    if (!pts.length) return null;
    var d = pts.map(function (p, i) { return (i ? "L" : "M") + p[0].toFixed(2) + " " + p[1].toFixed(2); }).join(" "), u = pts[pts.length - 1], p0 = pts[0];
    return {l: d, a: d + " L" + u[0].toFixed(2) + " " + H + " L" + p0[0].toFixed(2) + " " + H + " Z", x: u[0] / W * 100, y: u[1] / H * 100};
  }
  function tCrece(J) {
    var Hs = (J && J.historial) || [], cab = '<h2><span class="i">' + X.ic("plant") + "</span>El ecosistema crece solo" + "</h2>";
    if (Hs.length < 2) return '<div class="card eco-card" id="ecoCrec">' + ib("crecimiento") + cab + vacio("El historial se acumula con cada día de funcionamiento: aún no hay dos días para comparar.") + "</div>";
    var def = [
      ["Fuentes registradas", "#4da3ff", function (f) { return f.portales == null ? null : f.portales + (f.plataformas || 0); }, "portales + plataformas epidemiológicas"],
      ["Con lectura vigente", "#19b8a6", function (f) { return f.con_lectura; }, "portales que se pudieron leer ese día"],
      ["Eventos en la base", "#f5b700", function (f) { return f.eventos; }, "eventos unificados de todas las fuentes"],
      ["Hechos unificados", "#a67cff", function (f) { return f.hechos; }, "notas de prensa y reportes agrupados"],
      ["Medios consolidados", "#1d6fb8", function (f) { return f.consolidados == null ? null : f.consolidados; }, "medios con 25 o más hechos cerrados"],
      ["Hechos cerrados aprendidos", "#e0559a", function (f) { return f.hechos_cerrados == null ? null : f.hechos_cerrados; }, "hechos que ya enseñaron a la sala (acumulado)"]
    ];
    var d0 = Hs[0].dia, d1 = Hs[Hs.length - 1].dia, nt = 0;
    var t = def.map(function (q) {
      var v = Hs.map(q[2]), idx = []; v.forEach(function (y, i) { if (y != null) idx.push(i); });
      if (!idx.length) return "";
      nt++;
      var a = v[idx[0]], z = v[idx[idx.length - 1]], sp = spark(v), da = Hs[idx[0]].dia, dz = Hs[idx[idx.length - 1]].dia, dl = z - a;
      return '<div class="eco-g" style="--c:' + q[1] + '"><div class="eco-gl">' + q[0] + '</div><div class="eco-n">' + num(z) + '</div><div class="eco-gd">' + (idx.length === 1 ? "primer día de medición" : (dl === 0 ? "sin cambios" : (dl > 0 ? "+" : "−") + nf(Math.abs(dl))) + " desde el " + dm(da)) + "</div>" +
        (sp ? '<div class="eco-sp" role="img" aria-label="' + esc(q[0]) + ": de " + nf(a) + " el " + dm(da) + " a " + nf(z) + " el " + dm(dz) + '"><svg viewBox="0 0 100 40" preserveAspectRatio="none" aria-hidden="true"><path class="a" d="' + sp.a + '"/><path class="l" d="' + sp.l + '"/></svg><i style="left:' + sp.x.toFixed(1) + "%;top:" + sp.y.toFixed(1) + '%"></i></div>' : "") +
        '<div class="eco-sf"><span>' + dm(da) + "</span><span>" + dm(dz) + "</span></div></div>";
    }).join("");
    return '<div class="card eco-card" id="ecoCrec">' + ib("crecimiento") + cab + '<div class="cap">' + Hs.length + " días de historia (" + dm(d0) + " – " + dm(d1) + "). Las fuentes y los eventos se suman solos; nadie los carga a mano. " + '<span style="color:var(--mut)">Las barras parten de cero.</span></div><div class="eco-gr' + (nt > 4 ? " g6" : "") + '">' + t + "</div></div>";
  }
  /* ---------- aprender y consolidar ---------- */
  var ETAPA = [["En prueba", "#9fb4d1"], ["En consolidación", "#4da3ff"], ["Consolidada", "#1d6fb8"]];
  function dec(x, n) { return x == null || isNaN(x) ? "s/d" : Number(x).toFixed(n == null ? 2 : n).replace(".", ","); }
  function cap1(t) { t = String(t || ""); return t.charAt(0).toUpperCase() + t.slice(1); }
  function tMedios(J) {
    var A = get(J, "actual.aprendizaje"), M = A && A.medios, body;
    var cab = '<h2><span class="i">' + X.ic("news") + "</span>¿Qué medios consolidan?</h2>";
    if (!M || !M.con_historial) body = vacio("El aprendizaje empieza con los hechos que se cierran (7 días sin actividad): aún no hay medios con historial.");
    else {
      var E = M.etapas || {}, tot = ETAPA.reduce(function (a, e) { return a + (E[e[0]] || 0); }, 0) || 1;
      var seg = '<div class="eco-seg" role="img" aria-label="' + esc(ETAPA.map(function (e) { return e[0] + " " + (E[e[0]] || 0); }).join(", ")) + '">' +
        ETAPA.map(function (e) { return '<i style="width:' + (E[e[0]] || 0) / tot * 100 + "%;background:" + e[1] + '"></i>'; }).join("") + "</div>" +
        '<div class="eco-leg">' + ETAPA.map(function (e) { return '<span><i style="background:' + e[1] + '"></i>' + e[0] + " <b>" + nf(E[e[0]] || 0) + "</b></span>"; }).join("") + "</div>";
      var C = A.consolidados || [];
      var filas = C.length ? '<div class="eco-sub2">Más respaldados entre los consolidados</div><div class="eco-rows">' + C.map(function (m) {
        var ic = m.ic || [];
        return '<div class="eco-r" style="--c:#1d6fb8" title="Intervalo de confianza 95 %: ' + esc(pct(ic[0]) + " a " + pct(ic[1])) + ' %"><span>' + esc(m.nom) + "<small>" + nf(m.n) + ' hechos</small></span><span class="eco-tr"><i style="width:' + Math.max(0, Math.min(100, (m.resp || 0) * 100)).toFixed(1) + '%"></i></span><em>' + pct(m.resp) + " %</em></div>";
      }).join("") + "</div>" : '<p class="eco-nota">Ningún medio llega aún a 25 hechos cerrados: todos están en prueba o en consolidación.</p>';
      body = seg + filas + '<p class="eco-nota"><b>' + nf(M.con_historial) + "</b> medios con historial, a partir de <b>" + nf(A.hechos_cerrados) + "</b> hechos cerrados" + (A.desde ? " desde el " + dm(S.diaKey(A.desde)) : "") + ". Respaldo = parte de sus hechos que otra fuente independiente también recogió; <b>no mide si dicen la verdad</b>. " +
        (M.candidatos ? "Otros " + nf(M.candidatos) + " medios aparecen en las notas y aún no se siguen: la sala busca su sitio y los suma si sus notas son de Bolivia. " : "") + '<a href="fuentes.html#apr">Ranking de todos los medios →</a></p>';
    }
    return '<div class="card eco-card">' + ib("a_medios") + cab + '<div class="cap">Cuántos de sus hechos respaldó después otra fuente independiente; cada medio gana peso con su historial.</div>' + body + "</div>";
  }
  function tVariables(J) {
    var A = get(J, "actual.aprendizaje"), V = (A && A.variables) || [], body;
    var cab = '<h2><span class="i">' + X.ic("cube") + "</span>¿Qué variables importan?</h2>";
    if (!V.length) body = vacio("Las variables críticas se calculan con hechos cerrados de tipos que tienen canal oficial (hace falta un mínimo de 15): aún no alcanzan.");
    else {
      var mx = Math.max.apply(null, V.map(function (v) { return v.info || 0; })) || 1, nc = A.variables_criticas || 0, ne = A.variables_evaluadas || V.length;
      body = '<div class="eco-rows">' + V.map(function (v) {
        var d = v.sig ? "<b>señal</b>" + (v.alto ? " · más respaldado: <b>" + esc(v.alto.c) + "</b> " + pct(v.alto.p) + " % (" + nf(v.alto.n) + ")" : "") + (v.bajo ? "<br>menos: <b>" + esc(v.bajo.c) + "</b> " + pct(v.bajo.p) + " % (" + nf(v.bajo.n) + ")" : "") : "dentro del ruido: con estos casos no se distingue del azar";
        return '<div class="eco-vr' + (v.sig ? "" : " ruido") + '"><div class="eco-r" style="--c:' + (v.sig ? "#a67cff" : "#9aa5b8") + '"><span>' + esc(cap1(v.v)) + '</span><span class="eco-tr"><i style="width:' + Math.max(2, (v.info || 0) / mx * 100).toFixed(1) + '%"></i></span><em>' + dec(v.info, 2) + " bits</em></div>" + '<p class="eco-vd">' + d + "</p></div>";
      }).join("") + "</div>" +
        '<p class="eco-nota"><b>' + nf(nc) + " de " + nf(ne) + "</b> variables superan al azar" + (nc ? " y se consideran críticas" : ": aún ninguna es crítica") + ". Se mide cuánto ayuda cada una a anticipar que un hecho será respaldado por una fuente oficial, satelital o internacional (0 bits = no ayuda), con <b>" + nf(V[0].n) + "</b> hechos cerrados de tipos con canal oficial. Es asociación, no causa; el ranking se reordena solo con más casos.</p>";
    }
    return '<div class="card eco-card">' + ib("a_variables") + cab + '<div class="cap">Qué características se asocian con que un hecho quede respaldado, separando la señal del ruido.</div>' + body + "</div>";
  }
  function tCalibra(J) {
    var A = get(J, "actual.aprendizaje"), K = A && A.calibracion, U = K && K.por_umbral ? Object.keys(K.por_umbral).sort() : [], body;
    var cab = '<h2><span class="i">' + X.ic("target") + "</span>¿Discrimina bien el nivel?</h2>";
    if (!U.length) body = vacio("La calibración necesita hechos cerrados de tipos con canal oficial: aún no hay.");
    else {
      var jmax = 0, nmax = 0, mn = K.minimos || {};
      var tb = '<div class="eco-tb" role="table" aria-label="Calibración del criterio de medios independientes"><div class="eco-rw h" role="row"><span role="columnheader">Medios independientes</span><span role="columnheader" title="Sensibilidad">Sens.</span><span role="columnheader" title="Especificidad">Esp.</span><span role="columnheader" title="Valor predictivo positivo">VPP</span><span role="columnheader" title="Índice J de Youden">J</span></div>' + U.map(function (u) {
        var d = K.por_umbral[u] || {}, vig = Number(u) === K.vigente;
        jmax = Math.max(jmax, d.j || 0); nmax = Math.max(nmax, d.n || 0);
        return '<div class="eco-rw' + (vig ? " vig" : "") + '" role="row"><span role="cell">' + esc(u) + " o más" + (vig ? ' <span class="eco-tag">Alta · vigente</span>' : Number(u) === 2 ? ' <span class="eco-tag">Media</span>' : "") + '</span><span role="cell">' + pnum(d.sens) + '</span><span role="cell">' + pnum(d.esp) + '</span><span role="cell">' + pnum(d.vpp) + '</span><span role="cell">' + dec(d.j, 2) + "</span></div>";
      }).join("") + "</div>";
      var estado = K.sugerido ? "Umbral sugerido: <b>" + esc(K.sugerido) + " medios</b>, porque mejora J en " + dec(mn.margen_j, 2) + " o más. La decisión es del CCES: el sistema no lo cambia solo."
        : K.suficiente ? "Se mantiene el umbral vigente: ninguna alternativa mejora J en " + dec(mn.margen_j, 2) + " o más."
        : "Aún no hay casos para sugerir un umbral: hacen falta " + nf(mn.resueltos) + " hechos resueltos, con " + nf(mn.por_clase) + " o más de cada clase (van " + nf(nmax) + ").";
      var lect = "Con <b>" + nf(nmax) + "</b> hechos resueltos, contar medios " + (jmax < .2 ? "<b>discrimina poco</b> el respaldo oficial" : "separa el respaldo oficial") + " (J máximo " + dec(jmax, 2) + "; 0 = no discrimina, 1 = perfecto). ";
      body = tb + '<p class="eco-nota">' + lect + estado + " Respaldo posterior no es verdad: son etiquetas débiles.</p>";
    }
    return '<div class="card eco-card">' + ib("a_calibracion") + cab + '<div class="cap">Qué tan bien separa el número de medios a los hechos que luego respalda una fuente oficial.</div>' + body + "</div>";
  }
  function aprender(J) {
    return '<div class="eco-aph"><h3>Aprender y consolidar</h3><p>La sala aprende de cada hecho que se cierra: qué medios lo respaldan, qué variables lo anticipan y qué tan bien separa su escala de confianza. Con eso reordena la lectura de portales (ninguno queda más de 12 horas sin leerse), ajusta el peso de cada medio en la credibilidad y propone medios nuevos a seguir. Mide y sugiere: los umbrales de la escala solo los cambia el CCES.</p></div>' +
      '<div class="grid g3" style="margin-bottom:16px">' + tMedios(J) + tVariables(J) + tCalibra(J) + "</div>";
  }
  function seccion(c, J) {
    var el = document.getElementById("ecoSec"); if (!el) return;
    el.innerHTML = flujo(c, J) + '<div class="grid g3" style="margin-bottom:16px">' + tCobertura(J) + tCalidad(J) + tRastro(c) + "</div>" + aprender(J) + tCrece(J);
    el.querySelectorAll(".eco-card").forEach(function (x) { x.style.position = "relative"; });
    el.querySelectorAll(".eco-card > .eco-i").forEach(function (x) { x.style.top = "14px"; x.style.right = "14px"; });
  }

  /* ---------- montaje ---------- */
  function pintarYa() {
    if (ST.json === undefined) return;   /* la presentación no espera a los eventos (1,3 MB): sale con ecosistema.json y se completa cuando llegan */
    cerrar();
    try { hero(ST.ctx, ST.json); if (ST.ctx) seccion(ST.ctx, ST.json); } catch (e) { if (window.console) console.error("ecosistema:", e); }
  }
  function pintar(ctx) { ST.ctx = ctx; if (ST.json === undefined) cargar(); else pintarYa(); }

  document.addEventListener("click", function (ev) {
    var b = ev.target && ev.target.closest ? ev.target.closest("[data-act]") : null; if (!b) return;
    var a = b.getAttribute("data-act"), h = document.getElementById("ecoHero");
    if (a === "ocultar" || a === "mostrar") { if (h) h.classList.toggle("min", a === "ocultar"); try { localStorage.setItem("sala_eco_hero", a === "ocultar" ? "min" : "abierto"); } catch (e) {} }
    if (a === "ir") {
      var t = document.getElementById(b.getAttribute("data-to") || "ecoSecT"); if (t) { ev.preventDefault(); var red = window.matchMedia && matchMedia("(prefers-reduced-motion:reduce)").matches; t.scrollIntoView({behavior: red ? "auto" : "smooth", block: "start"}); }
    }
  });

  if (document.getElementById("ecoHero")) cargar();   /* arranca ya: no espera a que lleguen los eventos */

  return {pintar: pintar, META: META, pct: pct, spark: spark, elegir: elegir, cliente: cliente, aprender: aprender, crece: tCrece};
})();
window.ECO = ECO;
