/* Sala de Situación Bolivia — perfil de riesgo de un territorio (PRF)
   Al abrir un departamento o municipio, en vez de mostrar lo mismo para todos, el sistema ordena las amenazas según SU perfil y muestra los
   indicadores que mejor describen cada una (cada indicador con su menú de gráficas, ver indgraf.js).
   Relevancia de una amenaza (0–100) = 50 % historial + 25 % señal actual + 25 % rasgo geográfico:
     historial        DesInventar (1970–2015): peso relativo de esa amenaza entre los registros del territorio (la más registrada = 100)
     señal actual     SPI de sequía, sismos del Observatorio San Calixto, focos de calor, avisos SENAMHI vigentes y caudales (modelo GloFAS)
     rasgo geográfico referencia general del departamento (relieve, clima, cuencas), por validar con el CCES/SENAMHI
   Nada se inventa: cuando un dato falta, se dice. El peso de cada componente se muestra al usuario («Cómo se calcula»).                          */
var PRF = (function () {
  "use strict";
  var S = SALA, A = TERR.api, fmt = A.fmt, esc = S.esc, DIA = 864e5, MES = IG.MESES, HOY = S.diaKey(Date.now());
  var W = {h: .5, a: .25, g: .25};

  /* ───────── amenazas: familias de tipos de evento de DesInventar y de avisos SENAMHI ───────── */
  var HZ = [
    {id: "sequia", n: "Sequía y déficit hídrico", s: "Sequía", ev: ["Sequía"], c: "#c9822b"},
    {id: "helada", n: "Heladas, nevadas y descenso de temperatura", s: "Heladas", ev: ["Helada", "Nevada"], c: "#4f8fd6", al: /descenso|helada|nevad|fr[ií]o|friaje/i},
    {id: "granizo", n: "Granizo, tormentas y vientos fuertes", s: "Granizo", ev: ["Granizada", "Tormenta eléctrica", "Vientos fuertes", "Tempestad", "Tornado"], c: "#7e63c9", al: /granizo|tormenta|viento|temporal/i},
    {id: "inund", n: "Inundaciones, riadas y crecidas", s: "Inundación", ev: ["Inundación", "Riada", "Desbordamiento", "Lluvias"], c: "#2677b8", al: /inundaci|crecida|riada|desborde|lluvia/i},
    {id: "desliz", n: "Deslizamientos y flujos de lodo", s: "Deslizam.", ev: ["Deslizamiento", "Flujo Lodo", "Aluvión", "Alud"], c: "#8c6e5d", al: /desliz|mazamorra|alud/i},
    {id: "incendio", n: "Incendios y focos de calor", s: "Incendios", ev: ["Incendio forestal", "Incendio"], c: "#d6501a", al: /incendio/i},
    {id: "sismo", n: "Sismos", s: "Sismos", ev: ["Sismo"], c: "#6b7280"},
    {id: "epid", n: "Epidemias y plagas", s: "Epidemias", ev: ["Epidemia", "Plaga", "Biológico"], c: "#2e9e5b"},
    {id: "calor", n: "Calor extremo", s: "Calor", ev: ["Ola de calor"], c: "#dc3545", al: /temperaturas m[aá]ximas|calor|ascenso/i},
    {id: "contam", n: "Contaminación y accidentes", s: "Contaminación", ev: ["Contaminación", "Explosión", "Colapso estructural", "Accidente"], c: "#4b5563"}
  ];

  /* ───────── rasgos geográficos por departamento (referencia general del equipo, por validar) ─────────
     p = qué tanto caracteriza esa amenaza al departamento (0–1); r = frase que explica el porqué */
  var GEO = {
    "La Paz": {z: "Altiplano norte, cordillera Real, Yungas y llanura amazónica", t: "Del altiplano (≈3.800 m) y los nevados de la cordillera Real a los Yungas y la llanura amazónica del norte: laderas muy pendientes con lluvias intensas, ríos que se desbordan en la llanura y un altiplano con heladas y granizo.",
      p: {desliz: 1, inund: .9, granizo: .8, helada: .8, sequia: .6, incendio: .4, epid: .4, sismo: .3, calor: .2, contam: .3},
      r: {desliz: "laderas de fuerte pendiente en Yungas y valles con lluvia de verano", inund: "ríos de la llanura norte que crecen cada verano", granizo: "tormentas de verano en el altiplano y los valles", helada: "altiplano sobre 3.800 m", sequia: "altiplano sur y valles secos"}},
    "Cochabamba": {z: "Valles interandinos, cordillera, trópico del Chapare y altiplano alto", t: "Valles semiáridos con granizo y sequía, trópico húmedo del Chapare con ríos crecientes y deslizamientos, puna fría en las alturas y una zona de sismicidad cortical hacia el sur (sismo de Aiquile, 1998).",
      p: {inund: .9, desliz: .8, sequia: .8, granizo: .8, sismo: .7, helada: .6, incendio: .5, epid: .4, calor: .3, contam: .3},
      r: {inund: "ríos del trópico y del valle que se desbordan en verano", desliz: "laderas del trópico y de la cordillera", sequia: "valles semiáridos", granizo: "tormentas de verano en los valles", sismo: "antecedente de sismo cortical en el sur del departamento"}},
    "Santa Cruz": {z: "Llanura, Chiquitania, Chaco y valles cruceños", t: "Época seca con quemas y sequía en la Chiquitania y el Chaco; ríos de la llanura que desbordan en verano; vientos fuertes y surazos.",
      p: {incendio: 1, inund: .9, sequia: .9, calor: .8, epid: .7, granizo: .6, sismo: .4, desliz: .3, helada: .2, contam: .3},
      r: {incendio: "quemas y sequedad de julio a octubre en Chiquitania y Chaco", inund: "ríos de llanura que crecen en verano", sequia: "Chaco y Chiquitania con meses secos", calor: "tierras bajas con máximas altas", epid: "tierras bajas cálidas (arbovirosis)"}},
    "Oruro": {z: "Altiplano central, lago Poopó y salares", t: "Altiplano semiárido y frío (≈3.700 m) con el lago Poopó y los salares de Coipasa y Uyuni; sequía y heladas frecuentes, desbordes de ríos en verano y actividad minera.",
      p: {sequia: 1, helada: 1, granizo: .7, inund: .7, contam: .7, sismo: .3, desliz: .1, incendio: .2, epid: .2, calor: .1},
      r: {sequia: "altiplano semiárido con lluvia concentrada en verano", helada: "altiplano sobre 3.700 m", inund: "desborde de ríos y del lago Poopó en verano", contam: "minería"}},
    "Potosí": {z: "Altiplano sur y puna, Salar de Uyuni y valles interandinos", t: "Puna y altiplano sur (3.700–5.000 m) con el Salar de Uyuni, cordillera con volcanes y valles hacia el este; clima árido a semiárido, heladas casi todo el año en altura, lluvias de verano que traen granizo y riadas, sismicidad registrada y minería histórica.",
      p: {helada: 1, sequia: .9, granizo: .9, inund: .6, sismo: .6, contam: .6, desliz: .3, epid: .2, incendio: .2, calor: .1},
      r: {helada: "puna y altiplano sobre 3.700 m", sequia: "clima árido a semiárido con lluvia solo en verano", granizo: "tormentas convectivas de verano en altura", inund: "ríos torrenciales de régimen estacional (riadas)", sismo: "sismicidad registrada bajo el altiplano sur", contam: "minería histórica (relaves y aguas ácidas)"}},
    "Chuquisaca": {z: "Valles y serranías del centro-sur y Chaco chuquisaqueño", t: "Valles y serranías (≈2.000–3.000 m) con lluvia estacional que trae granizo y riadas; sequía en valles y Chaco; deslizamientos en laderas.",
      p: {sequia: .9, granizo: .9, inund: .7, helada: .5, desliz: .5, sismo: .5, incendio: .4, epid: .5, calor: .4, contam: .2},
      r: {sequia: "valles y Chaco con meses secos", granizo: "tormentas de verano en valles y serranías", inund: "ríos de régimen torrencial", desliz: "laderas de valles"}},
    "Tarija": {z: "Valles de Tarija, Subandino y Chaco", t: "Lluvias de verano con riadas y granizo en valles y Subandino; sequía en valles y Chaco; calor extremo en el Chaco; surazos y friaje.",
      p: {sequia: .9, granizo: .8, inund: .8, calor: .6, desliz: .5, helada: .5, epid: .6, incendio: .4, sismo: .4, contam: .2},
      r: {sequia: "valles y Chaco con meses secos", granizo: "tormentas de verano", inund: "ríos del Subandino y del Chaco que crecen en verano", calor: "Chaco con máximas altas", epid: "Chaco cálido (arbovirosis)"}},
    "Beni": {z: "Llanura amazónica inundable", t: "Sabanas inundables con ríos que se desbordan cada verano; quemas de pastizal en época seca; calor y enfermedades transmitidas por vectores.",
      p: {inund: 1, incendio: .8, calor: .8, epid: .8, sequia: .6, granizo: .4, helada: .1, desliz: .05, sismo: .1, contam: .2},
      r: {inund: "llanura plana con ríos que desbordan cada verano", incendio: "quema de pastizales en época seca", calor: "tierras bajas cálidas", epid: "dengue y malaria en tierras bajas"}},
    "Pando": {z: "Selva amazónica del norte", t: "Selva con ríos de gran caudal (Madre de Dios, Orthon, Tahuamanu) que crecen en verano; quemas en época seca; calor y enfermedades transmitidas por vectores.",
      p: {inund: 1, incendio: .6, epid: .8, calor: .7, sequia: .4, granizo: .3, helada: .05, desliz: .05, sismo: .05, contam: .2},
      r: {inund: "ríos de gran caudal con crecidas estacionales", incendio: "quemas en época seca", epid: "dengue y malaria en la selva"}}
  };

  /* ───────── utilidades de datos ───────── */
  function cl(x) { return x < 0 ? 0 : x > 1 ? 1 : x; }
  function hv(T) { return T.hid || {dep: {}, mun: {}}; }
  function recs(T, d, m) {   /* registros de desastres con municipio: los del municipio o la unión de los del departamento */
    if (m) return (T.dh && T.dh.municipios[m.k]) || [];
    var o = []; (T.DEP[d] || []).forEach(function (x) { var R = T.dh && T.dh.municipios[x.k]; if (R) o = o.concat(R); }); return o;
  }
  function total(T, d, m) {
    if (m) return recs(T, d, m).length;
    var E = (T.dh && T.dh.departamentos[d]) || {}, n = 0; Object.keys(E).forEach(function (t) { n += E[t][0]; }); return n;
  }
  function fam(T, d, m, hz) {
    var o = {n: 0, mu: 0, af: 0, ult: 0, tipos: {}};
    if (m) { recs(T, d, m).forEach(function (r) { if (hz.ev.indexOf(r[2]) >= 0) { o.n++; o.mu += r[3]; o.af += r[5]; if (r[0] > o.ult) o.ult = r[0]; o.tipos[r[2]] = (o.tipos[r[2]] || 0) + 1; } }); return o; }
    var E = (T.dh && T.dh.departamentos[d]) || {};
    hz.ev.forEach(function (t) { if (E[t]) { o.n += E[t][0]; o.mu += E[t][1]; o.af += E[t][2]; o.tipos[t] = E[t][0]; } });
    recs(T, d, null).forEach(function (r) { if (hz.ev.indexOf(r[2]) >= 0 && r[0] > o.ult) o.ult = r[0]; });
    return o;
  }
  function nivA(a) { var n = a.nivel_num; if (n == null) { var t = (a.nivel || "").toUpperCase(); n = t === "ROJO" || t === "ROJA" ? 3 : t === "NARANJA" ? 2 : t.indexOf("AMARIL") === 0 ? 1 : 0; } return n; }
  function alertas(T, d, m, hz) { return hz.al ? A.avisosT(T, d, m).filter(function (a) { return hz.al.test((a.fenomeno || "") + " " + (a.titulo || "")); }) : []; }
  function sismos(T, d, m) {
    var L = ((T.D.sismos_oficiales || {}).sismos) || [];
    if (!m) return L.filter(function (s) { return s.departamento === d; });
    var c = A.centroM(m); return L.filter(function (s) { return A.hav(c[0], c[1], s.lat, s.lon) <= 100; });
  }
  function focos(T, d, m) { return m ? m.foc : (T.DEP[d] || []).reduce(function (s, x) { return s + x.foc; }, 0); }
  function puntosCaudal(T, d, m) {
    var P = ((T.D.caudales || {}).puntos) || [], H = m ? hv(T).mun[m.k] : hv(T).dep[d], out = [];
    if (!H) return out;
    P.forEach(function (p) {
      var ap = (H.aport || []).filter(function (x) { return x[0] === p.nombre; })[0], pct = ap ? ap[1] : 0, aqui = !m && p.departamento === d;
      if (aqui || pct >= (m ? 50 : 20)) out.push({p: p, pct: pct, aqui: aqui});
    });
    return out.sort(function (a, b) { return (b.aqui - a.aqui) || (b.pct - a.pct); });
  }
  function clsSpi(v) { return v <= -2 ? ["Sequía extrema", "#b91c1c"] : v <= -1.5 ? ["Sequía severa", "#d9482b"] : v <= -1 ? ["Sequía moderada", "#e08a2e"] : v < 1 ? ["Normal", "#7b8aa0"] : v < 1.5 ? ["Moderadamente húmedo", "#6aa9dd"] : v < 2 ? ["Muy húmedo", "#3b82c4"] : ["Extremadamente húmedo", "#1d4e9c"]; }
  function f2(v) { return fmt(v, 2); }
  function pc(a, b) { return b ? Math.round(100 * a / b) : 0; }
  function nombre(d, m) { return m ? m.n : d; }

  /* ───────── señal actual de cada amenaza ───────── */
  function senal(T, d, m, hz) {
    var o = {v: 0, t: []}, al = alertas(T, d, m, hz);
    if (hz.id === "sequia") {
      var q = T.sq && T.sq[d];
      if (q && q.spi3 != null) {
        o.v = Math.max(cl((-q.spi3 - .3) / 1.7), cl((-(q.spi6 || 0) - .3) / 1.7), .8 * cl((-(q.spi12 || 0) - .3) / 1.7), .5 * cl((-(q.spi1 || 0) - .5) / 2));
        o.t.push("SPI-3 " + f2(q.spi3) + " (" + clsSpi(q.spi3)[0].toLowerCase() + ")" + (q.spi1 != null && q.spi1 <= -1 ? " · SPI-1 " + f2(q.spi1) + " (" + clsSpi(q.spi1)[0].toLowerCase() + ")" : "") + (m ? " · dato del departamento" : ""));
      }
    } else if (hz.id === "sismo") {
      var L = sismos(T, d, m), mx = L.reduce(function (a, s) { return Math.max(a, s.mag || 0); }, 0);
      o.v = L.length >= 40 ? 1 : L.length >= 15 ? .7 : L.length >= 5 ? .45 : L.length >= 1 ? .25 : 0; if (mx >= 5.5) o.v = Math.max(o.v, .8);
      if (L.length) o.t.push(L.length + " sismo(s) registrados " + (m ? "a ≤100 km " : "") + "desde oct. de 2026 (máx. M " + fmt(mx, 1) + ")");
    } else if (hz.id === "incendio") {
      var nf = focos(T, d, m); o.v = nf >= 100 ? 1 : nf >= 30 ? .7 : nf >= 10 ? .45 : nf >= 1 ? .2 : 0;
      if (nf) o.t.push(fmt(nf) + " foco(s) de calor en " + T.dias.length + " días");
    }
    if (al.length) {
      var mxn = Math.max.apply(0, al.map(nivA)); o.v = Math.max(o.v, [.15, .4, .7, 1][mxn]);
      o.t.push("aviso SENAMHI vigente: " + al.slice(0, 2).map(function (a) { return (a.fenomeno || "").trim().toLowerCase() + " (" + (a.nivel || "").toLowerCase() + ")"; }).join("; "));
    }
    if (hz.id === "inund" || hz.id === "sequia") {
      puntosCaudal(T, d, m).slice(0, 2).forEach(function (q) {
        var nv = q.p.nivel || 0;
        if (hz.id === "inund" && nv >= 1) { o.v = Math.max(o.v, [0, .35, .7, 1][Math.min(3, nv)] * .8); o.t.push("caudal " + q.p.nombre + " (" + q.p.rio + "): " + String(q.p.estado || "").toLowerCase()); }
      });
    }
    return o;
  }

  /* ───────── perfil: ordena las amenazas del territorio ───────── */
  function perfil(T, d, m) {
    var G = GEO[d] || {p: {}, r: {}, z: "", t: ""}, tt = total(T, d, m), tD = total(T, d, null), pocos = !!m && tt < 5, maxS = 0, maxD = 0;
    var H = HZ.map(function (hz) { var f = fam(T, d, m, hz), fd = m ? fam(T, d, null, hz) : f; maxS = Math.max(maxS, tt ? f.n / tt : 0); maxD = Math.max(maxD, tD ? fd.n / tD : 0); return {hz: hz, f: f, fd: fd}; });
    var L = H.map(function (x) {
      var hz = x.hz, sh = tt ? x.f.n / tt : 0, hm = maxS ? sh / maxS : 0, hd = maxD && tD ? (x.fd.n / tD) / maxD : 0, h = pocos ? .5 * hm + .5 * hd : hm;
      var se = senal(T, d, m, hz), g = G.p[hz.id] || 0, sc = Math.round(100 * (W.h * h + W.a * se.v + W.g * g));
      var why = [];
      if (x.f.n) why.push(fmt(x.f.n) + " registro(s) históricos (" + pc(x.f.n, tt) + " % de los " + fmt(tt) + ")" + (x.f.mu ? ", " + fmt(x.f.mu) + " fallecido(s)" : "") + (x.f.ult ? ", el último en " + x.f.ult : ""));
      else if (pocos && x.fd.n) why.push("sin registros propios; en el departamento: " + fmt(x.fd.n) + " (" + pc(x.fd.n, tD) + " %)");
      se.t.forEach(function (t) { why.push(t); });
      if (g >= .6 && G.r[hz.id]) why.push("zona: " + G.r[hz.id]);
      return {id: hz.id, hz: hz, n: hz.n, s: hz.s, c: hz.c, f: x.f, fd: x.fd, H: h, A: se.v, G: g, score: sc, why: why, sen: se, share: sh};
    });
    L.sort(function (a, b) { return b.score - a.score || b.f.n - a.f.n; }); L.forEach(function (x, i) { x.rank = i + 1; });
    return {d: d, m: m, nombre: nombre(d, m), tot: tt, totD: tD, pocos: pocos, geo: G, hz: L};
  }

  /* ───────── indicadores (especificaciones para IG) ───────── */
  function metaDI(T, def) { var M = (T.dh && T.dh.meta) || {}; return {def: def, fuente: M.fuente || "DesInventar", periodo: M.periodo || "1970–2015", unidad: "registros de desastre (no personas)", limite: M.aviso || "Subregistro; sin actualizar desde 2015."}; }
  function dest(P) { return P.m ? P.m.n + " (" + P.d + ")" : P.d; }

  function specMes(T, P, x, R, alt) {
    var v = Array(12).fill(0), n = 0; R.forEach(function (r) { if (x.hz.ev.indexOf(r[2]) >= 0 && r[1] >= 1 && r[1] <= 12) { v[r[1] - 1]++; n++; } });
    if (n < 4) return null;
    var ix = v.map(function (_, i) { return i; }).sort(function (a, b) { return v[b] - v[a]; }).slice(0, 3), s3 = ix.reduce(function (s, i) { return s + v[i]; }, 0);
    return {id: "prf-" + x.id + "-mes", t: "¿En qué meses ocurre?", sub: x.s + " · " + (alt ? "patrón del departamento de " + P.d + " (el municipio tiene pocos registros)" : dest(P)), forma: "mes", datos: {v: v, unidad: "registros", dec: 0},
      valor: {v: MES[ix[0]], t: "mes con más registros", c: x.c}, lectura: "Los tres meses con más registros (" + ix.slice().sort(function (a, b) { return a - b; }).map(function (i) { return MES[i]; }).join(", ") + ") reúnen el " + pc(s3, n) + " % de los " + n + " registros con mes conocido.",
      meta: metaDI(T, "Número de desastres registrados en cada mes calendario, sumando todos los años del periodo.")};
  }
  function specAnio(T, P, x, R, alt) {
    var c = {}, n = 0; R.forEach(function (r) { if (x.hz.ev.indexOf(r[2]) >= 0 && r[0]) { c[r[0]] = (c[r[0]] || 0) + 1; n++; } });
    if (n < 6) return null;
    var ys = Object.keys(c).map(Number), a = Math.min.apply(0, ys), b = Math.max.apply(0, ys), xs = [], vs = []; for (var y = a; y <= b; y++) { xs.push(String(y)); vs.push(c[y] || 0); }
    var top = ys.sort(function (p, q) { return c[q] - c[p]; })[0];
    return {id: "prf-" + x.id + "-anio", t: "Registros por año", sub: x.s + " · " + (alt ? "departamento de " + P.d : dest(P)), forma: "serie", vistas: ["linea", "barras", "area", "acum", "rayas"], datos: {x: xs, series: [{n: "Registros", v: vs, c: x.c}], unidad: "registros", dec: 0, acumulable: true},
      valor: {v: String(top), t: "año con más registros (" + c[top] + ")", c: x.c}, lectura: "Años con más registros: " + ys.slice(0, 3).sort(function (p, q) { return p - q; }).join(", ") + ". La base termina en 2015: los años siguientes no están.",
      meta: metaDI(T, "Número de desastres registrados por año.")};
  }
  function specTipo(T, P, x) {
    var it = x.hz.ev.filter(function (t) { return x.f.tipos[t]; }).map(function (t) { return {n: t, v: x.f.tipos[t]}; }).sort(function (a, b) { return b.v - a.v; });
    if (it.length < 2) return null;
    return {id: "prf-" + x.id + "-tipo", t: "Tipos de evento", sub: x.s + " · " + dest(P), forma: "cat", datos: {items: it, unidad: "registros", dec: 0}, lectura: it[0].n + " es el tipo más registrado (" + pc(it[0].v, x.f.n) + " % de los " + fmt(x.f.n) + ").",
      meta: metaDI(T, "Registros de esta familia de amenazas, separados por tipo de evento de DesInventar.")};
  }
  function specRank(T, P, x, sobreFocos) {
    var L = T.DEP[P.d] || [], it = L.map(function (u) {
      var v = sobreFocos ? u.foc : recs(T, P.d, u).filter(function (r) { return x.hz.ev.indexOf(r[2]) >= 0; }).length;
      return {n: u.n, v: v, sel: !!(P.m && P.m.k === u.k)};
    }).filter(function (q) { return q.v > 0 || q.sel; }).sort(function (a, b) { return b.v - a.v; });
    if (it.filter(function (q) { return q.v > 0; }).length < 3) return null;
    var top = it.slice(0, 12); if (P.m) { var s = it.filter(function (q) { return q.sel; })[0]; if (s && top.indexOf(s) < 0) top.push(s); }
    var G = A.geoDep(T, P.d), todos = L.map(function (u) { return {n: u.n, k: u.k, v: sobreFocos ? u.foc : recs(T, P.d, u).filter(function (r) { return x.hz.ev.indexOf(r[2]) >= 0; }).length, sel: !!(P.m && P.m.k === u.k)}; });
    return {id: "prf-" + x.id + (sobreFocos ? "-focos" : "-rank"), t: sobreFocos ? "Municipios con más focos de calor" : "Municipios con más registros", sub: x.s + " · dentro de " + P.d, forma: "rank", alto: 300, datos: {items: top, unidad: sobreFocos ? "focos" : "registros", dec: 0, todos: todos, geo: G.geo, geoId: (sobreFocos ? "f" : "h") + x.id + G.id, bbox: G.bbox, color: x.c},
      lectura: top[0].n + " encabeza la lista (" + fmt(top[0].v) + ")." + (P.m ? " El municipio abierto aparece resaltado." : ""),
      meta: sobreFocos ? {def: "Focos de calor detectados por satélite dentro de cada municipio en la ventana reciente.", fuente: (T.D.focos_puntos || {}).fuente || "NASA FIRMS", periodo: "últimos " + T.dias.length + " días con detección", unidad: "focos", limite: "Un foco es una anomalía térmica de ~375 m; no todo foco es un incendio ni toda quema genera foco."} : metaDI(T, "Número de registros de la amenaza en cada municipio del departamento.")};
  }

  /* sequía */
  var UM_SPI = [{desde: -9, c: "#b91c1c"}, {desde: -2, c: "#d9482b"}, {desde: -1.5, c: "#e08a2e"}, {desde: -1, c: "#9aa7b8"}, {desde: 1, c: "#6aa9dd"}, {desde: 1.5, c: "#3b82c4"}, {desde: 2, c: "#1d4e9c"}];
  function mesTxt(k) { var p = String(k).split("-"); return MES[+p[1] - 1] + " " + p[0].slice(2); }
  function metaSeq(T) { var Q = T.D.sequia || {}; return {def: "Índice Estandarizado de Precipitación (SPI): cuántas desviaciones estándar se aparta la lluvia acumulada de un periodo respecto de lo normal. ≤ −1 sequía moderada, ≤ −1,5 severa, ≤ −2 extrema; ≥ 1 húmedo.", fuente: Q.metodo || "SPI (OMM, McKee 1993), ERA5 vía Open-Meteo", periodo: "referencia " + (Q.referencia || "1991–2020") + "; último mes " + (Q.ultimo_mes || "—"), unidad: "desviaciones estándar (adimensional)", limite: "Es dato de reanálisis (modelo) del departamento, no de estaciones; en meses secos el SPI-1 es muy variable. No mide el impacto en cultivos ni en el agua para consumo."}; }
  function specsSequia(T, P, x) {
    var q = T.sq && T.sq[P.d], out = [];
    if (q && q.spi3 != null) {
      var c3 = clsSpi(q.spi3), nota = P.m ? " Dato del departamento de " + P.d + " (no hay SPI municipal)." : "";
      out.push({id: "prf-sequia-spi", t: "Índice de sequía (SPI): últimos meses", sub: "SPI-3 y SPI-1 · " + dest(P) + (P.m ? " (departamento)" : ""), forma: "serie", alto: 280, vistas: ["linea", "barras", "rayas"],
        datos: (function () {
          var s3 = q.serie_spi3 || [], s1 = {}; (q.serie_spi1 || []).forEach(function (r) { s1[r[0]] = r[1]; }); s3 = s3.slice(-24);
          return {x: s3.map(function (r) { return mesTxt(r[0]); }), series: [{n: "SPI-3 (3 meses)", v: s3.map(function (r) { return r[1]; })}, {n: "SPI-1 (1 mes)", v: s3.map(function (r) { return s1[r[0]] == null ? null : s1[r[0]]; }), c: "#8a6fd1"}], unidad: "SPI", dec: 2, signo: true, umbrales: UM_SPI, escala: true, polos: ["Húmedo", "Sequía"], ref: [{y: -1, t: "sequía moderada", c: "#e08a2e"}, {y: -2, t: "extrema", c: "#b91c1c"}]};
        })(),
        valor: {v: f2(q.spi3), t: c3[0] + " (SPI-3)", c: c3[1]}, lectura: "Último mes con dato: " + (T.D.sequia.ultimo_mes || "—") + ". Lluvia del mes: " + fmt(q.precip_mes_mm, 1) + " mm frente a " + fmt(q.normal_mes_mm, 1) + " mm normales (" + fmt(q.pct_normal) + " %)." + nota, meta: metaSeq(T)});
      out.push({id: "prf-sequia-esc", t: "Sequía según el plazo", sub: "SPI a 1, 3, 6 y 12 meses · " + dest(P) + (P.m ? " (departamento)" : ""), forma: "serie", vistas: ["palitos", "barras", "linea", "area"],
        datos: {x: ["1 mes", "3 meses", "6 meses", "12 meses"], series: [{n: "SPI", v: [q.spi1, q.spi3, q.spi6, q.spi12]}], unidad: "SPI", dec: 2, signo: true, umbrales: UM_SPI, escala: true, ref: [{y: -1, t: "sequía moderada", c: "#e08a2e"}]},
        lectura: "Un déficit corto (1 mes) con valores normales a 6–12 meses indica un mes seco aislado; si todos los plazos son negativos, la sequía es prolongada.", meta: metaSeq(T)});
      out.push({id: "prf-sequia-med", t: "Estado actual frente a la escala", sub: "SPI-3 · " + dest(P) + (P.m ? " (departamento)" : ""), forma: "medidor",
        datos: {v: q.spi3, min: -3, max: 3, dec: 2, unidad: "SPI", bandas: [{hasta: -2, c: "#b91c1c", t: "Sequía extrema"}, {hasta: -1.5, c: "#d9482b", t: "Sequía severa"}, {hasta: -1, c: "#e08a2e", t: "Sequía moderada"}, {hasta: 1, c: "#9aa7b8", t: "Normal"}, {hasta: 1.5, c: "#6aa9dd", t: "Húmedo"}, {hasta: 2, c: "#3b82c4", t: "Muy húmedo"}, {hasta: 3, c: "#1d4e9c", t: "Extremo húmedo"}]},
        valor: {v: c3[0], t: "clase actual", c: c3[1]}, meta: metaSeq(T)});
    }
    /* lagos y salares dentro del territorio con su serie satelital */
    var H = P.m ? hv(T).mun[P.m.k] : hv(T).dep[P.d], LG = (T.lag && T.lag.lagos) || [];
    ((H && H.lagos) || []).filter(function (lk) { return lk[2] >= (P.m ? 20 : 100) || (lk[3] || 0) >= 25; }).slice(0, 2).forEach(function (lk) {
      var z = LG.filter(function (g) { return g.nombre === lk[0]; })[0]; if (!z) return;
      var s = (z.serie || []).filter(function (r) { return r.estado === "ok" && r.agua_km2 != null; }); if (s.length < 4) return;
      var salar = z.tipo === "salar", ult = s[s.length - 1];
      out.push({id: "prf-sequia-lago-" + z.id, t: z.nombre + ": superficie de agua", sub: "Satélite Sentinel-2 · " + (salar ? "salar (la superficie sube en la época de lluvias)" : "lago") + " · " + dest(P), forma: "serie", alto: 260,
        datos: {x: s.map(function (r) { return mesTxt(r.mes); }), series: [{n: "Agua (km²)", v: s.map(function (r) { return r.agua_km2; }), c: "#2677b8"}], unidad: "km²", dec: 0, escala: !salar,
          ref: salar ? undefined : [{y: z.ref_km2, t: "contorno de referencia", c: "#8a96a8"}]},
        valor: {v: fmt(ult.agua_km2) + " km²", t: (z.variacion_pct != null ? (z.variacion_pct > 0 ? "+" : "") + fmt(z.variacion_pct, 1) + " % vs mes anterior" : mesTxt(ult.mes)), c: "#2677b8"},
        lectura: salar ? "En los salares el agua es una lámina delgada que aparece con las lluvias de verano; una superficie muy baja en esa época sería señal de poca lluvia." : "Superficie del espejo de agua medida por satélite mes a mes; una caída sostenida frente al contorno de referencia indica pérdida de agua.",
        meta: {def: "Área de píxeles clasificados como agua dentro de la zona de medición del lago o salar.", fuente: ((T.lag.meta || {}).fuente) || "Sentinel-2 L2A (Copernicus/ESA)", periodo: s[0].mes + " a " + ult.mes + " (un punto por mes, mejor escena)", unidad: "km² de espejo de agua", limite: (((T.lag.meta || {}).limitaciones) || []).slice(0, 3).join(" ")}});
    });
    /* ríos que cruzan el territorio */
    if (H && H.rios && H.rios.length) {
      var rv = H.rios.slice(0, 12).map(function (r) { return {n: r[0] + (r[1] === "A" ? " (principal)" : ""), v: r[2]}; });
      var rel = puntosCaudal(T, P.d, P.m), rt = rel.length ? " El punto de caudal más relacionado es " + rel[0].p.nombre + " (" + rel[0].p.rio + "), cuya cuenca cubre " + (rel[0].aqui ? "este territorio" : rel[0].pct + " % de él") + "." : " No hay estación ni punto de caudal conectado para estos ríos: su nivel no se puede vigilar desde aquí.";
      out.push({id: "prf-sequia-rios", t: "Ríos que cruzan el territorio", sub: "Longitud dentro de " + dest(P) + " · ríos con nombre", forma: "rank", datos: {items: rv, unidad: "km", dec: 0},
        valor: {v: String(H.rios.length), t: "ríos con nombre (≥ 40 km)", c: "#2677b8"}, lectura: "Los ríos de la zona alta suelen ser de régimen estacional: bajan en la época seca." + rt,
        meta: {def: "Longitud aproximada de cada río con nombre dentro del territorio (intersección geométrica).", fuente: ((T.hid.meta || {}).fuente) || "OpenStreetMap", periodo: "generado " + String((T.hid.meta || {}).generado || "").slice(0, 10), unidad: "km", limite: ((T.hid.meta || {}).metodo) || ""}});
    }
    if (H && H.cuencas && H.cuencas.length > 1) {
      out.push({id: "prf-sequia-cuencas", t: "Cuencas del territorio", sub: "% de la superficie de " + dest(P), forma: "cat", datos: {items: H.cuencas.map(function (c) { return {n: c[0].replace("Cuenca ", "").replace("endorreica del ", "endorreica ").replace("del ", ""), v: c[1]}; }), unidad: "%", dec: 0},
        lectura: "El agua del territorio drena hacia más de una gran cuenca; las endorreicas (Altiplano) no tienen salida al mar y acumulan agua y sales en lagos y salares.", meta: {def: "Porcentaje de la superficie del territorio dentro de cada gran cuenca.", fuente: "HydroBASINS (HydroSHEDS)", periodo: "estático", unidad: "% del territorio", limite: "Los límites de las cuencas y del territorio están generalizados; el resto corresponde a áreas sin cuenca asignada."}});
    }
    return out;
  }

  /* caudal modelado de un punto relacionado */
  function specCaudal(T, P, x, q) {
    var p = q.p, h = p.hoy, i = (p.fechas || []).indexOf(h), c = i >= 0 ? p.caudal_m3s[i] : null, m50 = i >= 0 ? p.p50[i] : null;
    return {id: "prf-" + x.id + "-q-" + p.nombre.toLowerCase().replace(/[^a-z]/g, ""), t: p.rio + " en " + p.nombre + ": caudal", sub: "Modelo GloFAS · " + (q.aqui ? "dentro del departamento" : "su cuenca cubre " + q.pct + " % de " + dest(P)), forma: "serie", alto: 260, vistas: ["banda", "nivel", "linea"],
      datos: {x: p.fechas.map(function (f) { return f.slice(8, 10) + "/" + f.slice(5, 7); }), series: [{n: "Caudal", v: p.caudal_m3s, c: "#2677b8"}, {n: "Mediana (P50)", v: p.p50, c: "#8a96a8"}, {n: "P90", v: p.p90, c: "#c2455a"}], unidad: "m³/s", dec: 0, banda: [1, 2], marca: i >= 0 ? {i: i, t: "hoy"} : undefined},
      valor: {v: p.estado ? String(p.estado).replace(/ \(.*\)/, "") : "—", t: c != null && m50 ? fmt(100 * c / m50) + " % de la mediana de hoy" : "", c: ["#6aa86a", "#e0a82e", "#e08a2e", "#c2455a"][Math.min(3, p.nivel || 0)]},
      lectura: "Caudal modelado de los últimos días y de los próximos días frente a su mediana (P50) y su P90 de " + ((T.D.caudales || {}).climatologia || "1993–2022") + ". Un caudal muy por debajo de la mediana indica estiaje; por encima del P90, crecida.",
      meta: {def: "Caudal diario simulado por el modelo GloFAS en el punto indicado.", fuente: (T.D.caudales || {}).fuente || "GloFAS (Copernicus EMS)", periodo: "últimos días y pronóstico de 10 días", unidad: "m³/s", limite: (T.D.caudales || {}).nota || "Indicador de modelo, no alerta oficial."}};
  }

  /* sismos: cronología — profundidad (eje vertical invertido) en el tiempo; tamaño y color = magnitud */
  function vCron(D, t) {
    var H = IG.H, P = D.pts.filter(function (p) { return p.ts && !isNaN(p.ts); }), ms = P.map(function (p) { return p.r || 0; }), mn = Math.min.apply(0, ms), mx = Math.max.apply(0, ms) || 1;
    return H.base(t, {grid: {left: 6, right: 62, top: 34, bottom: 6, containLabel: true}, tooltip: H.ttp(t, {formatter: function (p) { return "<b>" + esc(p.data.n) + "</b><br>Magnitud M " + fmt(p.data.value[2], 1) + "<br>Profundidad " + fmt(p.data.value[1], 0) + " km"; }}),
      xAxis: H.eX(t, {type: "time", axisLabel: {color: t.mut, fontSize: 11.5, hideOverlap: true}}), yAxis: H.eY(t, {type: "value", inverse: true, name: "profundidad (km)", nameLocation: "start", nameTextStyle: {color: t.mut, fontSize: 11, align: "left"}}),
      visualMap: {dimension: 2, min: mn, max: mx, orient: "vertical", right: 0, top: "middle", itemHeight: 110, itemWidth: 10, calculable: false, text: ["M " + fmt(mx, 1), "M " + fmt(mn, 1)], textStyle: {color: t.mut, fontSize: 11}, inRange: {color: H.RAMPA}},
      series: [{type: "scatter", symbolSize: function (v) { return 6 + 24 * Math.pow(Math.max(0, (v[2] - mn) / ((mx - mn) || 1)), 1.4); }, itemStyle: {opacity: .82, borderColor: t.card, borderWidth: 1}, emphasis: {focus: "self"}, data: P.map(function (p) { return {value: [p.ts, p.x, p.r], n: p.n}; })}]});
  }
  /* sismos */
  var PRO = [["Superficial <70", 0, 70, "#d9482b"], ["Intermedio 70–300", 70, 300, "#e08a2e"], ["Profundo >300", 300, 9999, "#4f8fd6"]];
  function metaSis(T) { var Z = T.D.sismos_oficiales || {}; return {def: "Sismos localizados por la red sísmica nacional (magnitud y profundidad preliminares).", fuente: "Observatorio San Calixto — " + (Z.fuente || "boletín sísmico"), periodo: "desde octubre de 2026 (historial del sistema)", unidad: "número de sismos, magnitud M, profundidad en km", limite: "Ventana corta (pocas semanas): no describe la sismicidad de largo plazo ni la amenaza sísmica. Magnitudes y profundidades preliminares y sujetas a revisión."}; }
  function specsSismo(T, P, x) {
    var L = sismos(T, P.d, P.m), out = []; if (!L.length) return out;
    var mx = L.reduce(function (a, s) { return Math.max(a, s.mag || 0); }, 0), prof = PRO.map(function (r) { return {n: r[0], v: L.filter(function (s) { return s.prof_km >= r[1] && s.prof_km < r[2]; }).length, c: r[3]}; }),
      prof2 = prof[1].v + prof[2].v, mg = [["< 3", 0, 3], ["3 a 3,9", 3, 4], ["4 a 4,9", 4, 5], ["5 a 5,9", 5, 6], ["≥ 6", 6, 99]].map(function (r) { return {n: "M " + r[0], v: L.filter(function (s) { return s.mag >= r[1] && s.mag < r[2]; }).length}; }).filter(function (r) { return r.v; });
    var sub = "Observatorio San Calixto · " + dest(P) + (P.m ? " · sismos a ≤100 km del centro del municipio" : "");
    out.push({id: "prf-sismo-prof", t: "Sismos según su profundidad", sub: sub, forma: "cat", datos: {items: prof.filter(function (r) { return r.v; }), unidad: "sismos", dec: 0}, valor: {v: fmt(L.length), t: "sismos · máx. M " + fmt(mx, 1), c: x.c},
      lectura: pc(prof2, L.length) + " % son de profundidad intermedia o profunda (> 70 km)" + (prof2 / L.length >= .5 ? ": a igual magnitud suelen causar menos daño en superficie que los sismos superficiales." : ".") + " La profundidad cambia el daño que produce un sismo.", meta: metaSis(T)});
    if (mg.length) out.push({id: "prf-sismo-mag", t: "Sismos según su magnitud", sub: sub, forma: "cat", datos: {items: mg, unidad: "sismos", dec: 0}, lectura: "Mayor magnitud registrada: M " + fmt(mx, 1) + ". Los sismos pequeños son los más numerosos.", meta: metaSis(T)});
    var sem = {}, ts = L.map(function (s) { return new Date(String(s.fecha_local).replace(" ", "T")).getTime(); }).filter(function (t) { return !isNaN(t); });
    if (ts.length > 3) {
      var t0 = Math.min.apply(0, ts), nS = Math.floor((Math.max.apply(0, ts) - t0) / (7 * DIA)) + 1, xs = [], vs = Array(nS).fill(0); ts.forEach(function (t) { vs[Math.floor((t - t0) / (7 * DIA))]++; });
      for (var i = 0; i < nS; i++) { var dd = new Date(t0 + i * 7 * DIA); xs.push(("0" + dd.getDate()).slice(-2) + "/" + ("0" + (dd.getMonth() + 1)).slice(-2)); }
      if (nS >= 3) out.push({id: "prf-sismo-tiempo", t: "Sismos por semana", sub: sub + " · semanas desde el " + xs[0], forma: "serie", vistas: ["barras", "linea", "area", "acum"], datos: {x: xs, series: [{n: "Sismos", v: vs, c: x.c}], unidad: "sismos", dec: 0, acumulable: true}, lectura: "Una semana con muchos más sismos que las demás puede indicar un enjambre o una réplica.", meta: metaSis(T)});
    }
    out.push({id: "prf-sismo-xy", t: "Magnitud y profundidad", sub: sub, forma: "xy", vistas: ["cronologia", "burbujas", "matriz"], extra: {cronologia: {t: "Cronología", f: vCron}}, datos: {pts: L.map(function (s) { return {n: String(s.fecha_local).slice(0, 10) + " · " + (s.provincia || s.departamento || ""), x: s.prof_km, y: s.mag, r: s.mag || 0, ts: new Date(String(s.fecha_local).replace(" ", "T")).getTime()}; }), ex: "Profundidad (km)", ey: "Magnitud", dec: 1},
      lectura: "Cada punto es un sismo: más a la derecha, más profundo; más arriba y más grande, mayor magnitud.", meta: metaSis(T)});
    return out;
  }

  /* incendios: focos por día */
  function specFocos(T, P, x) {
    var dias = T.dias || [], c = {}; dias.forEach(function (dd) { c[dd] = 0; });
    var n = 0; (T.focos || []).forEach(function (p) { var ok = P.m ? (p[4] === P.d && p[5] === P.m.n) : p[4] === P.d; if (ok) { c[p[3]] = (c[p[3]] || 0) + 1; n++; } });
    if (!n) return null;
    return {id: "prf-incendio-dia", t: "Focos de calor por día", sub: "Satélite · " + dest(P) + " · " + dias.length + " días con detección", forma: "serie", vistas: ["barras", "linea", "area", "acum"], datos: {x: dias.map(function (f) { return f.slice(8, 10) + "/" + f.slice(5, 7); }), series: [{n: "Focos", v: dias.map(function (f) { return c[f] || 0; }), c: x.c}], unidad: "focos", dec: 0, acumulable: true},
      valor: {v: fmt(n), t: "focos en el periodo", c: x.c}, lectura: "Un aumento sostenido de focos en la época seca (julio–octubre) anuncia temporada de incendios.", meta: {def: "Focos de calor (anomalías térmicas) detectados por satélite, contados por día.", fuente: (T.D.focos_puntos || {}).fuente || "NASA FIRMS", periodo: "días con detección en la ventana reciente", unidad: "focos por día", limite: "No todo foco es un incendio ni toda quema genera foco; las nubes ocultan detecciones."}};
  }

  /* arma la lista de indicadores de una amenaza */
  function indicadores(T, P, x) {
    var out = [], Rm = recs(T, P.d, P.m), alt = !!P.m && Rm.filter(function (r) { return x.hz.ev.indexOf(r[2]) >= 0; }).length < 4, R = alt ? recs(T, P.d, null) : Rm, Hh = x.hz.id;
    function add(s) { if (s) out.push(s); }
    var GP = P.geo.p || {}, caud = puntosCaudal(T, P.d, P.m);
    if (Hh === "sequia") { specsSequia(T, P, x).forEach(add); if ((GP.sequia || 0) > (GP.inund || 0) && caud.length) add(specCaudal(T, P, x, caud[0])); add(specMes(T, P, x, R, alt)); add(specAnio(T, P, x, R, alt)); }
    else if (Hh === "sismo") { specsSismo(T, P, x).forEach(add); }
    else if (Hh === "incendio") { add(specFocos(T, P, x)); add(specRank(T, P, x, true)); add(specMes(T, P, x, R, alt)); add(specAnio(T, P, x, R, alt)); }
    else if (Hh === "inund") { if ((GP.inund || 0) >= (GP.sequia || 0)) caud.slice(0, 2).forEach(function (q) { add(specCaudal(T, P, x, q)); }); add(specMes(T, P, x, R, alt)); add(specTipo(T, P, x)); add(specAnio(T, P, x, R, alt)); add(specRank(T, P, x)); }
    else { add(specMes(T, P, x, R, alt)); add(specAnio(T, P, x, R, alt)); add(specTipo(T, P, x)); add(specRank(T, P, x)); }
    return out;
  }

  /* ───────── dibujo ───────── */
  function css() {
    if (document.getElementById("prf-css")) return;
    var s = document.createElement("style"); s.id = "prf-css";
    s.textContent = ".prf{margin-top:14px}.prf-hd h2{margin:0 0 2px;font-size:18px}.prf-hd .cap{margin-bottom:10px}" +
      ".prf-top{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.15fr);gap:14px;align-items:start}@media(max-width:900px){.prf-top{grid-template-columns:1fr}}" +
      ".prf-box>.ig{border:1px solid var(--line,#d5dbe5);border-radius:14px;background:var(--card,#fff);padding:14px 16px}" +
      ".prf-ol{list-style:none;margin:0;padding:0;display:grid;gap:8px}.prf-ol li{display:grid;grid-template-columns:30px minmax(0,1fr) auto;gap:10px;align-items:start;padding:9px 10px;border:1px solid var(--line,#d5dbe5);border-radius:11px;background:var(--card,#fff)}" +
      ".prf-ol li.baja{opacity:.62}.prf-ol a{color:inherit;text-decoration:none}.prf-ol a:hover b{text-decoration:underline}" +
      ".prf-no{width:26px;height:26px;border-radius:50%;display:grid;place-items:center;font-weight:800;font-size:12.5px;color:#fff}" +
      ".prf-ol b{font-size:14px}.prf-ol p{margin:2px 0 0;font-size:12.5px;line-height:1.4;color:var(--mut,#5b6678)}" +
      ".prf-sc{text-align:right;font-weight:800;font-size:19px;line-height:1}.prf-sc small{display:block;font-size:11px;font-weight:600;color:var(--mut,#5b6678);margin-top:2px}" +
      ".prf-bar{height:5px;border-radius:3px;background:rgba(128,140,160,.22);margin-top:6px;overflow:hidden;display:flex}.prf-bar i{display:block;height:100%}" +
      ".prf-blk{border:1px solid var(--line,#d5dbe5);border-radius:14px;background:var(--card,#fff);padding:14px 16px;margin-top:14px;border-top:4px solid var(--c,#888)}" +
      ".prf-bh{display:flex;gap:12px;align-items:flex-start;justify-content:space-between;flex-wrap:wrap}.prf-bh h3{margin:0;font-size:16.5px}.prf-bh .why{margin:4px 0 0;font-size:13px;line-height:1.5;color:var(--mut,#5b6678);max-width:880px}.prf-bh .why b{color:var(--ink,#0f1b2d)}" +
      ".prf-g{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(430px,1fr));margin-top:12px}@media(max-width:520px){.prf-g{grid-template-columns:minmax(0,1fr)}}" +
      ".prf-g>.ig{border:1px solid var(--line,#d5dbe5);border-radius:12px;padding:11px 13px;background:var(--card,#fff)}" +
      ".prf-more>summary{cursor:pointer;font-weight:700;padding:12px 4px;font-size:14px}.prf-calc table{width:100%;border-collapse:collapse;font-size:12.5px}.prf-calc th,.prf-calc td{padding:5px 8px;border-bottom:1px solid var(--line,#d5dbe5);text-align:right}.prf-calc th:first-child,.prf-calc td:first-child{text-align:left}" +
      ".prf-nota{font-size:12.5px;color:var(--mut,#5b6678);margin:8px 0 0;line-height:1.5}.prf-vacio{font-size:13px;color:var(--mut,#5b6678);padding:8px 0}";
    document.head.appendChild(s);
  }
  function chips(x) {
    var h = '<div class="prf-bar" title="Aporte al puntaje: historial · señal actual · rasgo geográfico"><i style="width:' + (W.h * x.H * 100) + '%;background:' + x.c + '"></i><i style="width:' + (W.a * x.A * 100) + '%;background:' + x.c + ';opacity:.65"></i><i style="width:' + (W.g * x.G * 100) + '%;background:' + x.c + ';opacity:.35"></i></div>';
    return h;
  }
  function why(x) { return x.why.length ? x.why.map(esc).join(" · ") : "sin antecedentes ni señales actuales"; }
  function bloque(P, x, abierto) {
    return '<section class="prf-blk" id="prf-' + x.id + '" style="--c:' + x.c + '"><div class="prf-bh"><div><h3>' + x.rank + '. ' + esc(x.n) + '</h3><p class="why"><b>Por qué aparece:</b> ' + why(x) + '.</p></div><div class="prf-sc" style="color:' + x.c + '">' + x.score + '<small>de 100</small></div></div><div class="prf-g" data-h="' + x.id + '"></div></section>';
  }
  function llena(T, P, x, host) {
    if (host.getAttribute("data-ok")) return; host.setAttribute("data-ok", "1");
    var L = [];
    try { L = indicadores(T, P, x); } catch (e) { console.error(e); }
    if (!L.length) { host.innerHTML = '<p class="prf-vacio">Sin datos suficientes para dibujar indicadores de esta amenaza en ' + esc(dest(P)) + '. Lo que falta no se estima.</p>'; return; }
    L.forEach(function (s) { try { IG.tarjeta(host, s); } catch (e) { console.error(e); } });
  }

  /* host: contenedor donde se dibuja. Parte 1: resumen del perfil (arriba). Parte 2: indicadores por amenaza (después del mapa). */
  function resumen(host, T, P) {
    css(); var top = P.hz.filter(function (x) { return x.score > 0; });
    var G = P.geo, h = '<div class="prf-hd"><h2>Perfil de riesgo de ' + esc(P.nombre) + (P.m ? ' <small style="font-weight:500;color:var(--mut,#5b6678)">(' + esc(P.d) + ')</small>' : "") + '</h2><div class="cap">Las amenazas que más caracterizan a ' + esc(dest(P)) + ', ordenadas según su historial, lo que se observa hoy y su geografía. <b>Lectura automática por validar con el CCES.</b></div></div>' +
      '<div class="prf-top"><div class="prf-box" id="prf-cab"></div><div><ol class="prf-ol">' + top.slice(0, 7).map(function (x) {
        return '<li class="' + (x.score < 25 ? "baja" : "") + '"><span class="prf-no" style="background:' + x.c + '">' + x.rank + '</span><div><a href="#prf-' + x.id + '"><b>' + esc(x.n) + '</b></a><p>' + why(x) + '</p>' + chips(x) + '</div><div class="prf-sc" style="color:' + x.c + '">' + x.score + '<small>de 100</small></div></li>';
      }).join("") + '</ol></div></div>';
    if (G.t) h += '<p class="prf-nota"><b>Contexto geográfico (referencia general):</b> ' + esc(G.t) + '</p>';
    if (P.pocos) h += '<p class="prf-nota"><b>Pocos registros propios:</b> ' + esc(P.m.n) + ' tiene ' + P.tot + ' registro(s) en DesInventar; el historial se complementa con el del departamento (mitad y mitad). Que no haya registro no significa que no haya amenaza.</p>';
    h += '<details class="prf-calc prf-nota"><summary style="cursor:pointer"><b>Cómo se calcula la relevancia</b></summary><p>Relevancia (0–100) = ' + Math.round(W.h * 100) + ' % historial + ' + Math.round(W.a * 100) + ' % señal actual + ' + Math.round(W.g * 100) + ' % rasgo geográfico. <b>Historial:</b> peso de esa amenaza entre los registros de DesInventar del territorio (la más registrada vale 100; 1970–2015, con subregistro). <b>Señal actual:</b> SPI de sequía, sismos del Observatorio San Calixto, focos de calor, avisos SENAMHI vigentes y caudales del modelo GloFAS. <b>Rasgo geográfico:</b> referencia general del departamento (relieve, clima y cuencas), por validar con el CCES y el SENAMHI. Es un orden de lectura, no una probabilidad.</p><table><tr><th>Amenaza</th><th>Historial</th><th>Señal actual</th><th>Rasgo geográfico</th><th>Relevancia</th></tr>' +
      P.hz.map(function (x) { return '<tr><td>' + esc(x.n) + '</td><td>' + Math.round(x.H * 100) + '</td><td>' + Math.round(x.A * 100) + '</td><td>' + Math.round(x.G * 100) + '</td><td><b>' + x.score + '</b></td></tr>'; }).join("") + '</table></details>';
    host.className = "prf"; host.innerHTML = h;
    var cab = document.getElementById("prf-cab");
    IG.tarjeta(cab, {id: "prf-perfil", t: "Perfil de amenazas", sub: "Relevancia 0–100 · " + dest(P), forma: "cat", alto: 300, vistas: ["radar", "barras", "rosa", "radial", "lolli"],
      datos: {items: top.slice(0, 9).map(function (x) { return {n: x.s, v: x.score, c: x.c}; }), unidad: "puntos", dec: 0},
      lectura: top.length ? top[0].n + " es la amenaza más relevante (" + top[0].score + " de 100)" + (top[1] ? ", seguida de " + top[1].n.toLowerCase() + " (" + top[1].score + ")" : "") + "." : "",
      meta: {def: "Puntaje de relevancia de cada amenaza para el territorio: 50 % historial, 25 % señal actual, 25 % rasgo geográfico.", fuente: "DesInventar (UNDRR/PNUD); SPI (ERA5/Open-Meteo); Observatorio San Calixto; NASA FIRMS; SENAMHI; GloFAS; referencia geográfica general", periodo: "historial 1970–2015 y señales vigentes", unidad: "puntos (0–100)", limite: "Orden de lectura relativo, por validar con el CCES; no es una probabilidad de ocurrencia."}});
  }
  function detalle(host, T, P) {
    css(); var vis = P.hz.filter(function (x, i) { return x.score >= 30 && i < 5; }), res = P.hz.filter(function (x) { return vis.indexOf(x) < 0; });
    host.className = "prf";
    host.innerHTML = '<div class="prf-hd"><h2>Indicadores por amenaza</h2><div class="cap">Para cada amenaza, los indicadores que mejor la describen en ' + esc(dest(P)) + '. <b>Cada gráfico se puede ver de varias formas</b> con el menú «Ver como»; la ficha «Fuente y método» explica de dónde sale el dato y sus límites.</div></div>' +
      vis.map(function (x) { return bloque(P, x, true); }).join("") +
      (res.length ? '<details class="prf-more"><summary>Otras amenazas con menor relevancia (' + res.length + ')</summary>' + res.map(function (x) { return bloque(P, x, false); }).join("") + '</details>' : "");
    vis.forEach(function (x) { llena(T, P, x, host.querySelector('.prf-g[data-h="' + x.id + '"]')); });
    var det = host.querySelector(".prf-more");
    if (det) det.addEventListener("toggle", function () { if (!det.open) return; res.forEach(function (x) { llena(T, P, x, host.querySelector('.prf-g[data-h="' + x.id + '"]')); }); });
  }
  return {perfil: perfil, resumen: resumen, detalle: detalle, indicadores: indicadores, recs: recs, dest: dest, why: why, W: W, GEO: GEO, HZ: HZ};
})();
