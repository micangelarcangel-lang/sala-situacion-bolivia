/* Sala de Situación Bolivia — indicadores con menú de gráficas (IG)
   Un indicador se puede mirar de varias formas: cada tarjeta ofrece al menos tres gráficas del MISMO dato y quien visita elige la que le sirve
   (se recuerda la elección). Los datos se declaran una sola vez según su «forma» y cada forma sabe dibujarse de varias maneras:
     serie     valores en el tiempo                → línea · barras · área · franjas · mapa de calor (mes × año) · acumulado · banda de referencia · por nivel · palitos
     cat       partes de un total (por tipo)       → barras · rosa de Nightingale · rosca · mapa de árbol · cuadros (1 de cada 100) · anillos · palitos · radar
     mes       estacionalidad (12 meses)           → rueda estacional · columnas · rosa polar · línea · radar
     medidor   un valor frente a una escala        → velocímetro · arco · barra con bandas · termómetro · anillo
     rank      el territorio frente a sus pares    → barras · mapa por municipio · palitos · mapa de árbol · caja · histograma · puntos
     xy        dos variables a la vez              → burbujas · cuadrantes · matriz de conteo · barras dobles
   Cada tarjeta lleva su ficha de método (definición, fuente, periodo, unidad y límites).                                                        */
var IG = (function () {
  "use strict";
  var ACT = [], PAL = ["#3b82c4", "#e08a2e", "#2fa37a", "#c2455a", "#8a6fd1", "#d4b020", "#4aa3b5", "#9a7b5a", "#7a8fa6", "#b5527f"];
  var MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]; }); }
  function fm(n, d) { return n == null || isNaN(n) ? "—" : Number(n).toLocaleString("es-BO", {minimumFractionDigits: d || 0, maximumFractionDigits: d || 0}); }
  function tk() {
    var cs = getComputedStyle(document.documentElement), dark = document.documentElement.getAttribute("data-theme") === "dark";
    function g(v, d) { return (cs.getPropertyValue(v) || "").trim() || d; }
    return {dark: dark, ink: g("--ink", dark ? "#e8eef7" : "#0f1b2d"), mut: g("--mut", dark ? "#93a3ba" : "#5b6b82"), line: g("--line", dark ? "#26313f" : "#e1e7f0"), card: g("--card", dark ? "#151d29" : "#fff"), ac: g("--brand2", "#5aa9f0")};
  }
  function quant(a, p) { var s = a.slice().sort(function (x, y) { return x - y; }), i = (s.length - 1) * p, lo = Math.floor(i), hi = Math.ceil(i); return s[lo] + (s[hi] - s[lo]) * (i - lo); }
  function base(t, o) {
    var b = {textStyle: {fontFamily: "Inter,system-ui,sans-serif", color: t.ink}, animationDuration: 420, color: PAL,
      tooltip: {confine: true, backgroundColor: t.dark ? "#1b2433" : "#fff", borderColor: t.line, textStyle: {color: t.ink, fontSize: 12.5}},
      grid: {left: 6, right: 16, top: 28, bottom: 6, containLabel: true}};
    Object.keys(o).forEach(function (k) { b[k] = o[k]; });
    if (b.legend && b.yAxis && !o.grid) b.grid = {left: 6, right: 16, top: 58, bottom: 6, containLabel: true};
    return b;
  }
  function eX(t, o) { return Object.assign({axisLabel: {color: t.mut, fontSize: 11.5, hideOverlap: true}, axisLine: {lineStyle: {color: t.line}}, axisTick: {show: false}, splitLine: {show: false}}, o || {}); }
  function eY(t, o) { return Object.assign({axisLabel: {color: t.mut, fontSize: 11.5}, axisLine: {show: false}, axisTick: {show: false}, splitLine: {lineStyle: {color: t.line, opacity: .7}}}, o || {}); }
  function colorUm(v, um, def) { var c = def; (um || []).forEach(function (u) { if (v >= u.desde) c = u.c; }); return c; }
  function unid(D) { return D.unidad ? " " + D.unidad : ""; }
  function tip(D, d) { return function (p) { return esc(p.name || p.seriesName || "") + ": <b>" + fm(p.value, d == null ? (D.dec || 0) : d) + "</b>" + unid(D); }; }

  /* ───────── formas de dibujar cada tipo de dato ───────── */
  var V = {};

  /* serie: {x:[etiquetas], series:[{n,v}], unidad, dec, ref:[{y,t,c}], umbrales:[{desde,c}], signo} */
  V.serie = {
    linea: {t: "Línea", f: function (D, t) {
      return base(t, {legend: D.series.length > 1 ? {top: 0, textStyle: {color: t.mut}} : undefined, tooltip: {trigger: "axis", confine: true, backgroundColor: t.dark ? "#1b2433" : "#fff", borderColor: t.line, textStyle: {color: t.ink, fontSize: 12.5}, valueFormatter: function (v) { return fm(v, D.dec || 0) + unid(D); }},
        xAxis: eX(t, {type: "category", data: D.x, boundaryGap: false}), yAxis: eY(t, {type: "value", scale: !!D.escala, name: D.unidad || "", nameTextStyle: {color: t.mut, fontSize: 11, align: "left"}}),
        series: D.series.map(function (s, i) {
          var o = {type: "line", name: s.n, data: s.v, smooth: .22, showSymbol: s.v.length < 40, symbolSize: 5, lineStyle: {width: 2.4}, itemStyle: {color: s.c || PAL[i % PAL.length]}};
          if (D.series.length === 1) o.areaStyle = {opacity: .14};
          if (i === 0 && D.ref && D.ref.length) o.markLine = {silent: true, symbol: "none", data: D.ref.map(function (r) { return {yAxis: r.y, lineStyle: {color: r.c || t.mut, type: "dashed", opacity: .85}, label: {formatter: r.t, color: r.c || t.mut, fontSize: 11, position: "insideEndTop"}}; })};
          return o;
        })});
    }},
    barras: {t: "Barras", f: function (D, t) {
      return base(t, {legend: D.series.length > 1 ? {top: 0, textStyle: {color: t.mut}} : undefined, tooltip: {trigger: "axis", confine: true, backgroundColor: t.dark ? "#1b2433" : "#fff", borderColor: t.line, textStyle: {color: t.ink, fontSize: 12.5}, valueFormatter: function (v) { return fm(v, D.dec || 0) + unid(D); }},
        xAxis: eX(t, {type: "category", data: D.x}), yAxis: eY(t, {type: "value", name: D.unidad || "", nameTextStyle: {color: t.mut, fontSize: 11, align: "left"}}),
        series: D.series.map(function (s, i) {
          return {type: "bar", name: s.n, data: s.v.map(function (v) { var c = D.umbrales ? colorUm(v, D.umbrales, PAL[0]) : (D.signo ? (v >= 0 ? "#3b82c4" : "#d9822b") : (s.c || PAL[i % PAL.length])); return {value: v, itemStyle: {color: c, borderRadius: v >= 0 ? [3, 3, 0, 0] : [0, 0, 3, 3]}}; }), barMaxWidth: 26};
        })});
    }},
    area: {t: "Área", f: function (D, t) {
      return base(t, {legend: D.series.length > 1 ? {top: 0, textStyle: {color: t.mut}} : undefined, tooltip: {trigger: "axis", confine: true, backgroundColor: t.dark ? "#1b2433" : "#fff", borderColor: t.line, textStyle: {color: t.ink, fontSize: 12.5}, valueFormatter: function (v) { return fm(v, D.dec || 0) + unid(D); }},
        xAxis: eX(t, {type: "category", data: D.x, boundaryGap: false}), yAxis: eY(t, {type: "value", scale: !!D.escala}),
        series: D.series.map(function (s, i) { return {type: "line", name: s.n, data: s.v, symbol: "none", lineStyle: {width: 1.6}, areaStyle: {opacity: .38}, stack: D.series.length > 1 ? "t" : undefined, itemStyle: {color: s.c || PAL[i % PAL.length]}}; })});
    }},
    calor: {t: "Mapa de calor", ok: function (D) { return D.x.length >= 13 && /^\d{4}-\d{2}/.test(D.x[0]) && D.series.length >= 1; }, f: function (D, t) {
      var s = D.series[0], años = [], dat = [], mn = Infinity, mx = -Infinity;
      D.x.forEach(function (l, i) { var a = l.slice(0, 4), m = +l.slice(5, 7) - 1; if (años.indexOf(a) < 0) años.push(a); var v = s.v[i]; if (v != null) { mn = Math.min(mn, v); mx = Math.max(mx, v); dat.push([m, años.indexOf(a), v]); } });
      var ab = Math.max(Math.abs(mn), Math.abs(mx)), div = D.signo || mn < 0;
      return base(t, {grid: {left: 6, right: 56, top: 14, bottom: 6, containLabel: true}, tooltip: {confine: true, backgroundColor: t.dark ? "#1b2433" : "#fff", borderColor: t.line, textStyle: {color: t.ink, fontSize: 12.5}, formatter: function (p) { return MESES[p.value[0]] + " " + años[p.value[1]] + ": <b>" + fm(p.value[2], D.dec || 0) + "</b>" + unid(D); }},
        xAxis: eX(t, {type: "category", data: MESES, splitArea: {show: false}}), yAxis: eY(t, {type: "category", data: años, inverse: true, splitLine: {show: false}}),
        visualMap: {min: div ? -ab : mn, max: div ? ab : mx, calculable: false, orient: "vertical", right: 0, top: "middle", itemHeight: 110, itemWidth: 10, textStyle: {color: t.mut, fontSize: 11}, inRange: {color: div ? ["#c0392b", "#f0b36a", "#f3f1e7", "#8fc1e8", "#1f5fa8"] : ["#eef5fb", "#9fc8ea", "#3b82c4", "#1b3f73"]}},
        series: [{type: "heatmap", data: dat, itemStyle: {borderColor: t.card, borderWidth: 2, borderRadius: 3}}]});
    }}
  };

  /* cat: {items:[{n,v,c}], unidad, dec} */
  V.cat = {
    barras: {t: "Barras", f: function (D, t) {
      var it = D.items.slice().sort(function (a, b) { return b.v - a.v; }).slice(0, 12).reverse();
      return base(t, {grid: {left: 6, right: 52, top: 8, bottom: 6, containLabel: true}, tooltip: {trigger: "item", confine: true, backgroundColor: t.dark ? "#1b2433" : "#fff", borderColor: t.line, textStyle: {color: t.ink, fontSize: 12.5}, formatter: tip(D)},
        xAxis: eX(t, {type: "value", splitLine: {lineStyle: {color: t.line, opacity: .7}}}), yAxis: eY(t, {type: "category", data: it.map(function (x) { return x.n; }), splitLine: {show: false}, axisLabel: {color: t.ink, fontSize: 12}}),
        series: [{type: "bar", data: it.map(function (x, i) { return {name: x.n, value: x.v, itemStyle: {color: x.c || PAL[(it.length - 1 - i) % PAL.length], borderRadius: [0, 4, 4, 0]}}; }), barMaxWidth: 20, label: {show: true, position: "right", color: t.ink, fontSize: 11.5, formatter: function (p) { return fm(p.value, D.dec || 0); }}}]});
    }},
    rosca: {t: "Rosca", f: function (D, t) {
      var tot = D.items.reduce(function (a, x) { return a + x.v; }, 0);
      return base(t, {tooltip: {trigger: "item", confine: true, backgroundColor: t.dark ? "#1b2433" : "#fff", borderColor: t.line, textStyle: {color: t.ink, fontSize: 12.5}, formatter: function (p) { return esc(p.name) + ": <b>" + fm(p.value, D.dec || 0) + "</b>" + unid(D) + " (" + fm(p.percent, 0) + " %)"; }},
        legend: {orient: "vertical", right: 0, top: "middle", textStyle: {color: t.mut, fontSize: 12}, itemWidth: 10, itemHeight: 10, type: "scroll"},
        graphic: [{type: "text", left: "26%", top: "42%", style: {text: fm(tot, D.dec || 0), fill: t.ink, font: "700 22px Inter,system-ui,sans-serif", textAlign: "center"}}, {type: "text", left: "26%", top: "56%", style: {text: D.total || "total", fill: t.mut, font: "12px Inter,system-ui,sans-serif", textAlign: "center"}}],
        series: [{type: "pie", radius: ["46%", "72%"], center: ["32%", "52%"], avoidLabelOverlap: true, itemStyle: {borderColor: t.card, borderWidth: 2, borderRadius: 4}, label: {show: false}, emphasis: {scale: true, scaleSize: 4}, data: D.items.map(function (x, i) { return {name: x.n, value: x.v, itemStyle: {color: x.c || PAL[i % PAL.length]}}; })}]});
    }},
    arbol: {t: "Árbol", f: function (D, t) {
      return base(t, {tooltip: {confine: true, backgroundColor: t.dark ? "#1b2433" : "#fff", borderColor: t.line, textStyle: {color: t.ink, fontSize: 12.5}, formatter: tip(D)},
        series: [{type: "treemap", roam: false, nodeClick: false, breadcrumb: {show: false}, top: 4, bottom: 4, left: 4, right: 4, itemStyle: {borderColor: t.card, borderWidth: 2, gapWidth: 2, borderRadius: 4}, label: {color: "#fff", fontSize: 12.5, fontWeight: 600, formatter: function (p) { return p.name + "\n" + fm(p.value, D.dec || 0); }}, data: D.items.map(function (x, i) { return {name: x.n, value: x.v, itemStyle: {color: x.c || PAL[i % PAL.length]}}; })}]});
    }},
    radar: {t: "Radar", ok: function (D) { return D.items.length >= 3 && D.items.length <= 12; }, f: function (D, t) {
      var mx = Math.max.apply(0, D.items.map(function (x) { return x.v; })) || 1;
      return base(t, {tooltip: {confine: true, backgroundColor: t.dark ? "#1b2433" : "#fff", borderColor: t.line, textStyle: {color: t.ink, fontSize: 12.5}},
        radar: {indicator: D.items.map(function (x) { return {name: x.n, max: mx * 1.1}; }), radius: "62%", center: ["50%", "54%"], axisName: {color: t.ink, fontSize: 11.5}, splitLine: {lineStyle: {color: t.line}}, splitArea: {show: false}, axisLine: {lineStyle: {color: t.line}}},
        series: [{type: "radar", data: [{value: D.items.map(function (x) { return x.v; }), name: D.total || "valor"}], areaStyle: {opacity: .25}, lineStyle: {width: 2.2}, itemStyle: {color: PAL[0]}}]});
    }}
  };

  /* mes: {v:[12]} o {series:[{n,v:[12]}]}, unidad, dec */
  function sMes(D) { return D.series || [{n: D.n || "valor", v: D.v}]; }
  V.mes = {
    barras: {t: "Columnas", f: function (D, t) {
      var ss = sMes(D);
      return base(t, {legend: ss.length > 1 ? {top: 0, textStyle: {color: t.mut}} : undefined, tooltip: {trigger: "axis", confine: true, backgroundColor: t.dark ? "#1b2433" : "#fff", borderColor: t.line, textStyle: {color: t.ink, fontSize: 12.5}, valueFormatter: function (v) { return fm(v, D.dec || 0) + unid(D); }},
        xAxis: eX(t, {type: "category", data: MESES}), yAxis: eY(t, {type: "value", name: D.unidad || "", nameTextStyle: {color: t.mut, fontSize: 11, align: "left"}}),
        series: ss.map(function (s, i) { var mx = Math.max.apply(0, s.v); return {type: "bar", name: s.n, data: s.v.map(function (v) { return {value: v, itemStyle: {color: s.c || PAL[i % PAL.length], opacity: ss.length === 1 && v === mx ? 1 : (ss.length === 1 ? .68 : .9), borderRadius: [3, 3, 0, 0]}}; }), barMaxWidth: 24}; })});
    }},
    polar: {t: "Polar", f: function (D, t) {
      var ss = sMes(D), mx = Math.max.apply(0, [].concat.apply([], ss.map(function (s) { return s.v; }))) || 1;
      return base(t, {legend: ss.length > 1 ? {top: 0, textStyle: {color: t.mut}} : undefined, tooltip: {trigger: "item", confine: true, backgroundColor: t.dark ? "#1b2433" : "#fff", borderColor: t.line, textStyle: {color: t.ink, fontSize: 12.5}, formatter: function (p) { return esc(p.seriesName) + " · " + p.name + ": <b>" + fm(p.value, D.dec || 0) + "</b>" + unid(D); }},
        polar: {radius: ["12%", "78%"], center: ["50%", "54%"]}, angleAxis: {type: "category", data: MESES, startAngle: 90, axisLabel: {color: t.ink, fontSize: 11.5}, axisLine: {lineStyle: {color: t.line}}}, radiusAxis: {max: mx * 1.05, axisLabel: {show: false}, axisLine: {show: false}, splitLine: {lineStyle: {color: t.line, opacity: .7}}},
        series: ss.map(function (s, i) { return {type: "bar", coordinateSystem: "polar", name: s.n, data: s.v, stack: ss.length > 1 ? "p" : undefined, itemStyle: {color: s.c || PAL[i % PAL.length], opacity: .88}}; })});
    }},
    linea: {t: "Línea", f: function (D, t) {
      var ss = sMes(D);
      return base(t, {legend: ss.length > 1 ? {top: 0, textStyle: {color: t.mut}} : undefined, tooltip: {trigger: "axis", confine: true, backgroundColor: t.dark ? "#1b2433" : "#fff", borderColor: t.line, textStyle: {color: t.ink, fontSize: 12.5}, valueFormatter: function (v) { return fm(v, D.dec || 0) + unid(D); }},
        xAxis: eX(t, {type: "category", data: MESES, boundaryGap: false}), yAxis: eY(t, {type: "value", scale: !!D.escala, name: D.unidad || "", nameTextStyle: {color: t.mut, fontSize: 11, align: "left"}}),
        series: ss.map(function (s, i) { var o = {type: "line", name: s.n, data: s.v, smooth: .3, symbolSize: 6, lineStyle: {width: 2.6}, itemStyle: {color: s.c || PAL[i % PAL.length]}}; if (ss.length === 1) o.areaStyle = {opacity: .16}; return o; })});
    }},
    radar: {t: "Radar", f: function (D, t) {
      var ss = sMes(D), mx = Math.max.apply(0, [].concat.apply([], ss.map(function (s) { return s.v; }))) || 1;
      return base(t, {legend: ss.length > 1 ? {top: 0, textStyle: {color: t.mut}} : undefined, tooltip: {confine: true, backgroundColor: t.dark ? "#1b2433" : "#fff", borderColor: t.line, textStyle: {color: t.ink, fontSize: 12.5}},
        radar: {indicator: MESES.map(function (m) { return {name: m, max: mx * 1.1}; }), radius: "62%", center: ["50%", "54%"], axisName: {color: t.ink, fontSize: 11.5}, splitLine: {lineStyle: {color: t.line}}, splitArea: {show: false}, axisLine: {lineStyle: {color: t.line}}},
        series: [{type: "radar", data: ss.map(function (s, i) { return {value: s.v, name: s.n, areaStyle: {opacity: .22}, lineStyle: {width: 2.2}, itemStyle: {color: s.c || PAL[i % PAL.length]}}; })}]});
    }}
  };

  /* medidor: {v, min, max, bandas:[{hasta,c,t}], unidad, dec} */
  function bandasFr(D) { var a = D.min, out = []; D.bandas.forEach(function (b) { var h = Math.min(b.hasta, D.max); out.push({d: a, h: h, c: b.c, t: b.t}); a = h; }); return out; }
  function bandaDe(D, v) { var r = D.bandas[D.bandas.length - 1]; for (var i = 0; i < D.bandas.length; i++) if (v <= D.bandas[i].hasta) { r = D.bandas[i]; break; } return r; }
  V.medidor = {
    velocimetro: {t: "Velocímetro", f: function (D, t) {
      var span = D.max - D.min, cols = bandasFr(D).map(function (b) { return [(b.h - D.min) / span, b.c]; });
      return base(t, {series: [{type: "gauge", min: D.min, max: D.max, startAngle: 200, endAngle: -20, radius: "92%", center: ["50%", "62%"], splitNumber: 5, axisLine: {lineStyle: {width: 16, color: cols}}, pointer: {width: 5, length: "62%", itemStyle: {color: t.ink}}, anchor: {show: true, size: 10, itemStyle: {color: t.ink}}, axisTick: {show: false}, splitLine: {length: 8, lineStyle: {color: t.mut, width: 1}}, axisLabel: {color: t.mut, fontSize: 11, distance: 20, formatter: function (v) { return fm(v, D.dec || 0); }}, title: {show: true, offsetCenter: [0, "34%"], color: t.mut, fontSize: 12}, detail: {valueAnimation: true, offsetCenter: [0, "62%"], fontSize: 26, fontWeight: 700, color: t.ink, formatter: function (v) { return fm(v, D.dec || 0) + (D.unidad && D.unidad.length < 4 ? " " + D.unidad : ""); }}, data: [{value: D.v, name: bandaDe(D, D.v).t || ""}]}]});
    }},
    barra: {t: "Barra", f: function (D, t) {
      var bs = bandasFr(D);
      return base(t, {grid: {left: 14, right: 14, top: 44, bottom: 34}, tooltip: {show: false},
        xAxis: {type: "value", min: D.min, max: D.max, axisLabel: {color: t.mut, fontSize: 11.5, formatter: function (v) { return fm(v, D.dec || 0); }}, axisLine: {show: false}, axisTick: {show: false}, splitLine: {show: false}}, yAxis: {type: "category", data: [""], axisLine: {show: false}, axisTick: {show: false}},
        series: bs.map(function (b, i) { return {type: "bar", stack: "b", barWidth: 34, silent: true, data: [b.h - b.d], itemStyle: {color: b.c, opacity: .92, borderRadius: i === 0 ? [6, 0, 0, 6] : (i === bs.length - 1 ? [0, 6, 6, 0] : 0)}, label: {show: b.h - b.d > (D.max - D.min) * .12, position: "inside", formatter: b.t || "", color: "#fff", fontSize: 11, fontWeight: 600}, markLine: i === 0 ? {silent: true, symbol: ["none", "none"], lineStyle: {color: t.ink, width: 3}, label: {formatter: fm(D.v, D.dec || 0) + (D.unidad ? " " + D.unidad : ""), color: t.ink, fontSize: 14, fontWeight: 700, position: "start", distance: 6}, data: [{xAxis: D.v}]} : undefined}; })});
    }},
    termometro: {t: "Termómetro", f: function (D, t) {
      var bs = bandasFr(D);
      return base(t, {grid: {left: 52, right: "42%", top: 18, bottom: 14}, tooltip: {show: false},
        xAxis: {type: "category", data: [""], axisLine: {show: false}, axisTick: {show: false}}, yAxis: {type: "value", min: D.min, max: D.max, axisLabel: {color: t.mut, fontSize: 11.5, formatter: function (v) { return fm(v, D.dec || 0); }}, axisLine: {show: false}, axisTick: {show: false}, splitLine: {show: false}},
        graphic: [{type: "text", right: "8%", top: "34%", style: {text: fm(D.v, D.dec || 0) + (D.unidad ? " " + D.unidad : ""), fill: t.ink, font: "700 26px Inter,system-ui,sans-serif", textAlign: "right"}}, {type: "text", right: "8%", top: "52%", style: {text: bandaDe(D, D.v).t || "", fill: bandaDe(D, D.v).c, font: "600 14px Inter,system-ui,sans-serif", textAlign: "right"}}],
        series: bs.map(function (b, i) { return {type: "bar", stack: "b", barWidth: 38, silent: true, data: [b.h - b.d], itemStyle: {color: b.c, opacity: .92, borderRadius: i === 0 ? [0, 0, 8, 8] : (i === bs.length - 1 ? [8, 8, 0, 0] : 0)}, markLine: i === 0 ? {silent: true, symbol: ["none", "arrow"], lineStyle: {color: t.ink, width: 3}, label: {show: false}, data: [{yAxis: D.v}]} : undefined}; })});
    }},
    anillo: {t: "Anillo", f: function (D, t) {
      var b = bandaDe(D, D.v), fr = Math.max(0, Math.min(1, (D.v - D.min) / (D.max - D.min)));
      return base(t, {tooltip: {show: false}, graphic: [{type: "text", left: "center", top: "40%", style: {text: fm(D.v, D.dec || 0), fill: t.ink, font: "700 30px Inter,system-ui,sans-serif", textAlign: "center"}}, {type: "text", left: "center", top: "58%", style: {text: b.t || (D.unidad || ""), fill: b.c, font: "600 14px Inter,system-ui,sans-serif", textAlign: "center"}}],
        series: [{type: "pie", radius: ["62%", "80%"], center: ["50%", "52%"], silent: true, startAngle: 90, label: {show: false}, data: [{value: fr, itemStyle: {color: b.c}}, {value: 1 - fr, itemStyle: {color: t.dark ? "#26313f" : "#e5ebf3"}}]}]});
    }}
  };

  /* rank: {items:[{n,v,sel}], unidad, dec} — el territorio (sel) frente a sus pares */
  function selDe(D) { return D.items.filter(function (x) { return x.sel; })[0]; }
  V.rank = {
    barras: {t: "Barras", f: function (D, t) {
      var ord = D.items.slice().sort(function (a, b) { return b.v - a.v; }), top = ord.slice(0, 14), s = selDe(D);
      if (s && top.indexOf(s) < 0) top.push(s);
      top = top.reverse();
      return base(t, {grid: {left: 6, right: 52, top: 8, bottom: 6, containLabel: true}, tooltip: {trigger: "item", confine: true, backgroundColor: t.dark ? "#1b2433" : "#fff", borderColor: t.line, textStyle: {color: t.ink, fontSize: 12.5}, formatter: tip(D)},
        xAxis: eX(t, {type: "value", splitLine: {lineStyle: {color: t.line, opacity: .7}}}), yAxis: eY(t, {type: "category", data: top.map(function (x) { return x.n; }), splitLine: {show: false}, axisLabel: {color: t.ink, fontSize: 12}}),
        series: [{type: "bar", barMaxWidth: 18, data: top.map(function (x) { return {name: x.n, value: x.v, itemStyle: {color: x.sel ? "#e08a2e" : (t.dark ? "#4b6f98" : "#8fb3dc"), borderRadius: [0, 4, 4, 0]}}; }), label: {show: true, position: "right", color: t.ink, fontSize: 11.5, formatter: function (p) { return fm(p.value, D.dec || 0); }}}]});
    }},
    puntos: {t: "Puntos", f: function (D, t) {
      var s = selDe(D), vs = D.items.map(function (x) { return x.v; });
      return base(t, {grid: {left: 10, right: 20, top: 24, bottom: 26, containLabel: true}, tooltip: {confine: true, backgroundColor: t.dark ? "#1b2433" : "#fff", borderColor: t.line, textStyle: {color: t.ink, fontSize: 12.5}, formatter: function (p) { return esc(p.data[2]) + ": <b>" + fm(p.data[0], D.dec || 0) + "</b>" + unid(D); }},
        xAxis: eX(t, {type: "value", name: D.unidad || "", nameLocation: "end", nameTextStyle: {color: t.mut, fontSize: 11}, splitLine: {lineStyle: {color: t.line, opacity: .6}}}), yAxis: {type: "value", min: 0, max: 1, show: false},
        series: [{type: "scatter", symbolSize: 9, itemStyle: {color: t.dark ? "#6f9bd0" : "#6a9fd6", opacity: .65}, data: D.items.filter(function (x) { return !x.sel; }).map(function (x, i) { return [x.v, .08 + ((i * 37) % 100) / 100 * .6, x.n]; }),
          markArea: {silent: true, itemStyle: {color: t.dark ? "rgba(120,160,210,.10)" : "rgba(60,110,170,.08)"}, data: [[{xAxis: quant(vs, .25)}, {xAxis: quant(vs, .75)}]]}, markLine: {silent: true, symbol: "none", lineStyle: {color: t.mut, type: "dashed"}, label: {formatter: "mediana", color: t.mut, fontSize: 11}, data: [{xAxis: quant(vs, .5)}]}},
          s ? {type: "scatter", symbolSize: 18, itemStyle: {color: "#e08a2e", borderColor: "#fff", borderWidth: 2}, z: 5, data: [[s.v, .78, s.n]], label: {show: true, formatter: function (p) { return p.data[2] + " " + fm(p.data[0], D.dec || 0); }, position: "top", color: t.ink, fontSize: 12, fontWeight: 700}} : {type: "scatter", data: []}]});
    }},
    caja: {t: "Caja", f: function (D, t) {
      var vs = D.items.map(function (x) { return x.v; }), s = selDe(D), q1 = quant(vs, .25), q3 = quant(vs, .75), iq = q3 - q1, lo = Math.min.apply(0, vs.filter(function (v) { return v >= q1 - 1.5 * iq; })), hi = Math.max.apply(0, vs.filter(function (v) { return v <= q3 + 1.5 * iq; }));
      var out = D.items.filter(function (x) { return x.v < lo || x.v > hi; }).map(function (x) { return [x.v, 0, x.n]; });
      return base(t, {grid: {left: 10, right: 24, top: 30, bottom: 30, containLabel: true}, tooltip: {confine: true, backgroundColor: t.dark ? "#1b2433" : "#fff", borderColor: t.line, textStyle: {color: t.ink, fontSize: 12.5}},
        xAxis: eX(t, {type: "value", name: D.unidad || "", nameLocation: "end", nameTextStyle: {color: t.mut, fontSize: 11}, splitLine: {lineStyle: {color: t.line, opacity: .6}}}), yAxis: {type: "category", data: [""], show: false},
        series: [{type: "boxplot", data: [[lo, q1, quant(vs, .5), q3, hi]], boxWidth: [20, 60], itemStyle: {color: t.dark ? "rgba(90,140,200,.3)" : "rgba(90,140,200,.25)", borderColor: "#3b82c4", borderWidth: 2}, tooltip: {formatter: function () { return "Mínimo habitual " + fm(lo, D.dec || 0) + "<br>1.er cuartil " + fm(q1, D.dec || 0) + "<br>Mediana <b>" + fm(quant(vs, .5), D.dec || 0) + "</b><br>3.er cuartil " + fm(q3, D.dec || 0) + "<br>Máximo habitual " + fm(hi, D.dec || 0) + "<br>" + vs.length + " unidades"; }}},
          {type: "scatter", symbolSize: 7, itemStyle: {color: "#7a8fa6", opacity: .8}, data: out, tooltip: {formatter: function (p) { return esc(p.data[2]) + ": <b>" + fm(p.data[0], D.dec || 0) + "</b>"; }}},
          s ? {type: "scatter", symbolSize: 20, z: 6, itemStyle: {color: "#e08a2e", borderColor: "#fff", borderWidth: 2}, data: [[s.v, 0, s.n]], label: {show: true, formatter: function (p) { return p.data[2] + " " + fm(p.data[0], D.dec || 0); }, position: "top", distance: 14, color: t.ink, fontSize: 12, fontWeight: 700}} : {type: "scatter", data: []}]});
    }},
    hist: {t: "Histograma", f: function (D, t) {
      var vs = D.items.map(function (x) { return x.v; }), mn = Math.min.apply(0, vs), mx = Math.max.apply(0, vs), n = Math.min(10, Math.max(4, Math.round(Math.sqrt(vs.length)))), w = (mx - mn) / n || 1, bins = [], s = selDe(D), si = s ? Math.min(n - 1, Math.floor((s.v - mn) / w)) : -1, i;
      for (i = 0; i < n; i++) bins.push(0);
      vs.forEach(function (v) { bins[Math.min(n - 1, Math.floor((v - mn) / w))]++; });
      return base(t, {tooltip: {trigger: "axis", confine: true, backgroundColor: t.dark ? "#1b2433" : "#fff", borderColor: t.line, textStyle: {color: t.ink, fontSize: 12.5}, valueFormatter: function (v) { return v + " unidades"; }},
        xAxis: eX(t, {type: "category", data: bins.map(function (c, j) { return fm(mn + j * w, D.dec || 0) + "–" + fm(mn + (j + 1) * w, D.dec || 0); }), axisLabel: {color: t.mut, fontSize: 11, interval: 0, rotate: n > 7 ? 35 : 0}}), yAxis: eY(t, {type: "value", name: "unidades", nameTextStyle: {color: t.mut, fontSize: 11, align: "left"}, minInterval: 1}),
        series: [{type: "bar", data: bins.map(function (c, j) { return {value: c, itemStyle: {color: j === si ? "#e08a2e" : (t.dark ? "#4b6f98" : "#8fb3dc"), borderRadius: [3, 3, 0, 0]}}; }), barCategoryGap: "8%", label: {show: true, position: "top", color: t.mut, fontSize: 11}}]});
    }}
  };

  /* xy: {pts:[{n,x,y,r,sel}], ex, ey, er} */
  V.xy = {
    burbujas: {t: "Burbujas", f: function (D, t) {
      var mr = Math.max.apply(0, D.pts.map(function (p) { return p.r || 0; })) || 1, hay = D.pts.some(function (p) { return p.r; }), r0 = .8 * Math.min.apply(0, D.pts.map(function (p) { return p.r || 0; }));
      function pt(p) { return {value: [p.x, p.y, p.r || 0], name: p.n, itemStyle: p.sel ? {color: "#e08a2e", borderColor: "#fff", borderWidth: 2, opacity: 1} : (p.c ? {color: p.c} : {})}; }
      var top = D.pts.slice().sort(function (a, b) { return (b.x * b.y) - (a.x * a.y); }).slice(0, 5).map(function (p) { return p.n; });
      return base(t, {grid: {left: 10, right: 24, top: 34, bottom: 22, containLabel: true}, tooltip: {confine: true, backgroundColor: t.dark ? "#1b2433" : "#fff", borderColor: t.line, textStyle: {color: t.ink, fontSize: 12.5}, formatter: function (p) { return "<b>" + esc(p.name) + "</b><br>" + esc(D.ex) + ": " + fm(p.value[0], D.dec || 1) + "<br>" + esc(D.ey) + ": " + fm(p.value[1], D.dec || 1) + (hay ? "<br>" + esc(D.er || "tamaño") + ": " + fm(p.value[2], 0) : ""); }},
        xAxis: eX(t, {type: "value", name: D.ex, nameLocation: "middle", nameGap: 26, nameTextStyle: {color: t.mut, fontSize: 12}, splitLine: {lineStyle: {color: t.line, opacity: .5}}, scale: true}), yAxis: eY(t, {type: "value", name: D.ey, nameTextStyle: {color: t.mut, fontSize: 12, align: "left"}, scale: true}),
        series: [{type: "scatter", data: D.pts.map(pt), symbolSize: function (v) { return hay ? 8 + 26 * Math.sqrt(Math.max(0, (v[2] || 0) - r0) / ((mr - r0) || 1)) : 11; }, itemStyle: {color: "#3b82c4", opacity: .72}, emphasis: {focus: "self"}, label: {show: true, position: "right", color: t.ink, fontSize: 11, formatter: function (p) { return (p.data.itemStyle && p.data.itemStyle.color === "#e08a2e") || top.indexOf(p.name) >= 0 ? p.name : ""; }}}]});
    }},
    matriz: {t: "Matriz", f: function (D, t) {
      var xs = D.pts.map(function (p) { return p.x; }), ys = D.pts.map(function (p) { return p.y; }), n = 5, x0 = Math.min.apply(0, xs), x1 = Math.max.apply(0, xs), y0 = Math.min.apply(0, ys), y1 = Math.max.apply(0, ys), wx = (x1 - x0) / n || 1, wy = (y1 - y0) / n || 1, M = [], i, j;
      for (i = 0; i < n; i++) { M.push([]); for (j = 0; j < n; j++) M[i].push(0); }
      D.pts.forEach(function (p) { M[Math.min(n - 1, Math.floor((p.y - y0) / wy))][Math.min(n - 1, Math.floor((p.x - x0) / wx))]++; });
      var dat = [], mx = 0; for (i = 0; i < n; i++) for (j = 0; j < n; j++) { dat.push([j, i, M[i][j]]); mx = Math.max(mx, M[i][j]); }
      var s = D.pts.filter(function (p) { return p.sel; })[0], sj = s ? Math.min(n - 1, Math.floor((s.x - x0) / wx)) : -1, si = s ? Math.min(n - 1, Math.floor((s.y - y0) / wy)) : -1;
      function r(v) { return fm(v, D.dec || 1); }
      return base(t, {grid: {left: 6, right: 52, top: 14, bottom: 26, containLabel: true}, tooltip: {confine: true, backgroundColor: t.dark ? "#1b2433" : "#fff", borderColor: t.line, textStyle: {color: t.ink, fontSize: 12.5}, formatter: function (p) { return "<b>" + p.value[2] + "</b> unidades<br>" + esc(D.ex) + ": " + r(x0 + p.value[0] * wx) + "–" + r(x0 + (p.value[0] + 1) * wx) + "<br>" + esc(D.ey) + ": " + r(y0 + p.value[1] * wy) + "–" + r(y0 + (p.value[1] + 1) * wy); }},
        xAxis: eX(t, {type: "category", data: M[0].map(function (_, k) { return r(x0 + k * wx); }), name: D.ex, nameLocation: "middle", nameGap: 26, nameTextStyle: {color: t.mut, fontSize: 12}}), yAxis: eY(t, {type: "category", data: M.map(function (_, k) { return r(y0 + k * wy); }), name: D.ey, nameTextStyle: {color: t.mut, fontSize: 12, align: "left"}, splitLine: {show: false}}),
        visualMap: {min: 0, max: mx || 1, calculable: false, orient: "vertical", right: 0, top: "middle", itemHeight: 110, itemWidth: 10, textStyle: {color: t.mut, fontSize: 11}, inRange: {color: [t.dark ? "#1b2433" : "#f1f5fa", "#8fb3dc", "#3b82c4", "#1b3f73"]}},
        series: [{type: "heatmap", data: dat.map(function (d) { return {value: d, itemStyle: d[0] === sj && d[1] === si ? {borderColor: "#e08a2e", borderWidth: 3} : {borderColor: t.card, borderWidth: 2}}; }), label: {show: true, color: t.ink, fontSize: 12, formatter: function (p) { return p.value[2] || ""; }}, itemStyle: {borderRadius: 3}}]});
    }},
    barras: {t: "Barras", f: function (D, t) {
      var top = D.pts.slice().sort(function (a, b) { return (b.x + b.y) - (a.x + a.y); }).slice(0, 12).reverse();
      return base(t, {legend: {top: 0, textStyle: {color: t.mut}}, grid: {left: 6, right: 40, top: 28, bottom: 6, containLabel: true}, tooltip: {trigger: "axis", axisPointer: {type: "shadow"}, confine: true, backgroundColor: t.dark ? "#1b2433" : "#fff", borderColor: t.line, textStyle: {color: t.ink, fontSize: 12.5}, valueFormatter: function (v) { return fm(v, D.dec || 1); }},
        xAxis: eX(t, {type: "value", splitLine: {lineStyle: {color: t.line, opacity: .7}}}), yAxis: eY(t, {type: "category", data: top.map(function (p) { return p.n; }), splitLine: {show: false}, axisLabel: {color: t.ink, fontSize: 12}}),
        series: [{type: "bar", name: D.ex, data: top.map(function (p) { return p.x; }), itemStyle: {color: PAL[0], borderRadius: [0, 3, 3, 0]}, barMaxWidth: 12}, {type: "bar", name: D.ey, data: top.map(function (p) { return p.y; }), itemStyle: {color: PAL[1], borderRadius: [0, 3, 3, 0]}, barMaxWidth: 12}]});
    }}
  };

  /* ───────── gráficas modernas: mismas cifras, otra forma de verlas (a elección en «Ver como») ───────── */
  var RAMPA = ["#3f6fc4", "#3aa6bd", "#4cb88a", "#c9cf4a", "#f0a23b", "#e0613f", "#a8305f"], MAPAS = {};
  function h2r(h) { h = String(h).replace("#", ""); if (h.length === 3) h = h.replace(/./g, "$&$&"); return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)]; }
  function r2h(r) { return "#" + r.map(function (v) { v = Math.max(0, Math.min(255, Math.round(v))); return (v < 16 ? "0" : "") + v.toString(16); }).join(""); }
  function mezcla(a, b, k) { var A = h2r(a), B = h2r(b); return r2h([A[0] + (B[0] - A[0]) * k, A[1] + (B[1] - A[1]) * k, A[2] + (B[2] - A[2]) * k]); }
  function rgba(h, a) { var c = h2r(h); return "rgba(" + c[0] + "," + c[1] + "," + c[2] + "," + a + ")"; }
  function rampa(f) { var n = RAMPA.length - 1, x = Math.max(0, Math.min(1, f)) * n, i = Math.min(n - 1, Math.floor(x)); return mezcla(RAMPA[i], RAMPA[i + 1], x - i); }
  function sobre(c) { var q = h2r(c); return (.299 * q[0] + .587 * q[1] + .114 * q[2]) / 255 > .64 ? "#10233d" : "#ffffff"; }
  function secu(t, c, f) { return mezcla(t.dark ? "#26354a" : "#e6edf6", c, .16 + .84 * Math.max(0, Math.min(1, f))); }
  function ttp(t, o) { var r = {confine: true, backgroundColor: t.dark ? "#1b2433" : "#fff", borderColor: t.line, textStyle: {color: t.ink, fontSize: 12.5}}; Object.keys(o || {}).forEach(function (k) { r[k] = o[k]; }); return r; }
  function leyV(t, o) { var r = {orient: "vertical", right: 0, top: "middle", textStyle: {color: t.mut, fontSize: 12}, itemWidth: 10, itemHeight: 10, type: "scroll"}; Object.keys(o || {}).forEach(function (k) { r[k] = o[k]; }); return r; }
  function marcaHoy(D, t) { return D.marca && D.x[D.marca.i] != null ? {silent: true, symbol: "none", lineStyle: {color: t.mut, type: "dotted", width: 1.5}, label: {formatter: D.marca.t || "hoy", color: t.mut, fontSize: 11, position: "insideEndTop"}, data: [{xAxis: D.x[D.marca.i]}]} : undefined; }

  /* cat: rosa de Nightingale · palitos · cuadros (100 unidades) · anillos concéntricos */
  V.cat.rosa = {t: "Rosa", ok: function (D) { var tot = D.items.reduce(function (s, x) { return s + x.v; }, 0) || 1; return D.items.length >= 3 && Math.max.apply(0, D.items.map(function (x) { return x.v; })) / tot <= .62; }, f: function (D, t) {
    var it = D.items.slice().sort(function (a, b) { return b.v - a.v; }).slice(0, 12), tot = it.reduce(function (s, x) { return s + x.v; }, 0) || 1;
    return base(t, {tooltip: ttp(t, {trigger: "item", formatter: function (p) { return esc(p.name) + ": <b>" + fm(p.value, D.dec || 0) + "</b>" + unid(D) + " (" + fm(100 * p.value / tot, 0) + " %)"; }}), legend: leyV(t),
      series: [{type: "pie", roseType: "area", radius: ["12%", "78%"], center: ["36%", "52%"], itemStyle: {borderColor: t.card, borderWidth: 2, borderRadius: 6}, labelLine: {show: false}, emphasis: {scale: true, scaleSize: 6},
        label: {show: true, position: "inside", fontSize: 11.5, fontWeight: 700, formatter: function (p) { return p.percent >= 7 ? fm(p.value, D.dec || 0) : ""; }},
        data: it.map(function (x, i) { var c = x.c || PAL[i % PAL.length]; return {name: x.n, value: x.v, itemStyle: {color: c}, label: {color: sobre(c)}}; })}]});
  }};
  V.cat.lolli = {t: "Palitos", f: function (D, t) {
    var it = D.items.slice().sort(function (a, b) { return b.v - a.v; }).slice(0, 12).reverse();
    return base(t, {grid: {left: 6, right: 54, top: 8, bottom: 6, containLabel: true}, tooltip: ttp(t, {trigger: "item", formatter: function (p) { return esc(p.data.n) + ": <b>" + fm(p.data.v, D.dec || 0) + "</b>" + unid(D); }}),
      xAxis: eX(t, {type: "value", splitLine: {lineStyle: {color: t.line, opacity: .7}}}), yAxis: eY(t, {type: "category", data: it.map(function (x) { return x.n; }), splitLine: {show: false}, axisLabel: {color: t.ink, fontSize: 12}}),
      series: [{type: "bar", barWidth: 3, silent: true, z: 1, data: it.map(function (x, i) { return {value: x.v, itemStyle: {color: mezcla(x.c || PAL[(it.length - 1 - i) % PAL.length], t.card, .4), borderRadius: 2}}; })},
        {type: "scatter", z: 3, symbolSize: 17, data: it.map(function (x, i) { return {value: [x.v, x.n], n: x.n, v: x.v, itemStyle: {color: x.c || PAL[(it.length - 1 - i) % PAL.length], borderColor: t.card, borderWidth: 2}}; }), label: {show: true, position: "right", distance: 9, color: t.ink, fontSize: 11.5, formatter: function (p) { return fm(p.data.v, D.dec || 0); }}}]});
  }};
  V.cat.waffle = {t: "Cuadros", ok: function (D) { return D.items.length >= 2 && D.items.length <= 8; }, f: function (D, t) {
    var it = D.items.slice().sort(function (a, b) { return b.v - a.v; }), tot = it.reduce(function (s, x) { return s + x.v; }, 0) || 1, cu = it.map(function (x) { return Math.floor(100 * x.v / tot); }), rest = 100 - cu.reduce(function (a, b) { return a + b; }, 0), ser = [], k = 0;
    it.map(function (x, i) { return [100 * x.v / tot - cu[i], i]; }).sort(function (a, b) { return b[0] - a[0]; }).forEach(function (r) { if (rest > 0) { cu[r[1]]++; rest--; } });
    it.forEach(function (x, i) {
      var pts = []; for (var j = 0; j < cu[i]; j++, k++) pts.push([k % 10, Math.floor(k / 10)]);
      ser.push({type: "custom", name: x.n, data: pts, silent: false, itemStyle: {color: x.c || PAL[i % PAL.length]}, renderItem: function (p, api) {
        var W = api.getWidth(), H = api.getHeight(), c = Math.min(W * .56, H * .92) / 10, x0 = W * .03 + (W * .56 - c * 10) / 2, y0 = (H - c * 10) / 2;
        return {type: "rect", shape: {x: x0 + api.value(0) * c + c * .08, y: y0 + api.value(1) * c + c * .08, width: c * .84, height: c * .84, r: Math.max(2, c * .17)}, style: api.style()};
      }});
    });
    return base(t, {grid: {left: 0, right: 0, top: 0, bottom: 0}, xAxis: {type: "value", min: 0, max: 10, show: false}, yAxis: {type: "value", min: 0, max: 10, show: false},
      legend: leyV(t, {formatter: function (n) { var x = it.filter(function (q) { return q.n === n; })[0]; return n + " · " + fm(100 * x.v / tot, 0) + " %"; }}),
      tooltip: ttp(t, {trigger: "item", formatter: function (p) { var x = it.filter(function (q) { return q.n === p.seriesName; })[0]; return esc(p.seriesName) + ": <b>" + fm(x.v, D.dec || 0) + "</b>" + unid(D) + " (" + fm(100 * x.v / tot, 0) + " %)<br><span style=\"color:" + t.mut + "\">Cada cuadro = 1 de cada 100</span>"; }}), series: ser});
  }};
  V.cat.radial = {t: "Anillos", ok: function (D) { return D.items.length >= 2 && D.items.length <= 10; }, f: function (D, t) {
    var it = D.items.slice().sort(function (a, b) { return b.v - a.v; }).slice(0, 10), mx = it[0].v || 1, rev = it.slice().reverse();
    return base(t, {tooltip: ttp(t, {trigger: "item", formatter: function (p) { return esc(p.seriesName) + ": <b>" + fm(p.value, D.dec || 0) + "</b>" + unid(D); }}),
      legend: leyV(t, {data: it.map(function (x) { return x.n; }), formatter: function (n) { var x = it.filter(function (q) { return q.n === n; })[0]; return n + " · " + fm(x.v, D.dec || 0); }}),
      polar: {radius: ["16%", "92%"], center: ["34%", "52%"]}, angleAxis: {max: mx * 1.28, startAngle: 90, clockwise: true, show: false},
      radiusAxis: {type: "category", data: rev.map(function (x) { return x.n; }), axisLine: {show: false}, axisTick: {show: false}, axisLabel: {show: false}},
      series: rev.map(function (x, i) { var d = rev.map(function () { return null; }); d[i] = x.v; return {type: "bar", coordinateSystem: "polar", name: x.n, stack: "r", roundCap: true, barCategoryGap: "26%", showBackground: true, backgroundStyle: {color: t.dark ? "rgba(255,255,255,.06)" : "rgba(15,27,45,.06)"}, data: d, itemStyle: {color: x.c || PAL[(it.length - 1 - i) % PAL.length]}}; })});
  }};

  /* mes: rueda estacional (12 sectores, color = intensidad) */
  V.mes.rueda = {t: "Rueda", ok: function (D) { return sMes(D).length === 1; }, f: function (D, t) {
    var s = sMes(D)[0], mx = Math.max.apply(0, s.v) || 1, pk = s.v.indexOf(mx);
    return base(t, {tooltip: ttp(t, {trigger: "item", formatter: function (p) { return esc(p.name) + ": <b>" + fm(p.data.v, D.dec || 0) + "</b>" + unid(D); }}),
      graphic: [{type: "text", left: "center", top: "41%", style: {text: MESES[pk], fill: t.ink, font: "700 28px Inter,system-ui,sans-serif", textAlign: "center"}}, {type: "text", left: "center", top: "55%", style: {text: "mes con más", fill: t.mut, font: "12px Inter,system-ui,sans-serif", textAlign: "center"}}],
      series: [{type: "pie", radius: ["40%", "82%"], center: ["50%", "52%"], startAngle: 90 + 15, clockwise: true, silent: false, itemStyle: {borderColor: t.card, borderWidth: 3, borderRadius: 7}, labelLine: {show: false}, emphasis: {scale: true, scaleSize: 5}, label: {show: true, position: "inside", fontSize: 11.5, fontWeight: 700, formatter: function (p) { return p.name + "\n" + fm(p.data.v, D.dec || 0); }},
        data: MESES.map(function (m, i) { var c = s.v[i] ? rampa(s.v[i] / mx) : (t.dark ? "#2a3646" : "#dfe6f0"); return {name: m, value: 1, v: s.v[i], itemStyle: {color: c}, label: {color: s.v[i] ? sobre(c) : t.mut}}; })}]});
  }};
  /* la rosa polar mensual pasa a ser coloreada por intensidad cuando hay una sola serie */
  (function () {
    var f0 = V.mes.polar.f;
    V.mes.polar.f = function (D, t) {
      var ss = sMes(D), o = f0(D, t); if (ss.length !== 1) return o; var mx = Math.max.apply(0, ss[0].v) || 1;
      o.series[0].data = ss[0].v.map(function (v) { return {value: v, itemStyle: {color: v ? rampa(v / mx) : (t.dark ? "#2a3646" : "#dfe6f0"), opacity: .96, borderRadius: 3}}; });
      return o;
    };
  })();

  /* serie: franjas · acumulado · banda de referencia · barras por nivel · palitos */
  V.serie.rayas = {t: "Franjas", ok: function (D) { return D.x.length >= 10 && D.series.length >= 1; }, f: function (D, t) {
    var s = D.series[0], vs = s.v.filter(function (v) { return v != null; }), mn = Math.min.apply(0, vs), mx = Math.max.apply(0, vs), div = D.signo || mn < 0, ab = Math.max(Math.abs(mn), Math.abs(mx)) || 1;
    return base(t, {grid: {left: 6, right: 62, top: 12, bottom: 34, containLabel: true}, tooltip: ttp(t, {formatter: function (p) { return esc(D.x[p.value[0]]) + ": <b>" + fm(p.value[2], D.dec || 0) + "</b>" + unid(D); }}),
      xAxis: eX(t, {type: "category", data: D.x, axisLabel: {color: t.mut, fontSize: 11, hideOverlap: true}}), yAxis: {type: "category", data: [""], show: false},
      visualMap: {min: div ? -ab : mn, max: div ? ab : mx, calculable: false, orient: "vertical", right: 0, top: "middle", itemHeight: 120, itemWidth: 10, text: D.polos || [fm(div ? ab : mx, D.dec || 0), fm(div ? -ab : mn, D.dec || 0)], textStyle: {color: t.mut, fontSize: 11}, inRange: {color: div ? ["#b91c1c", "#e08a2e", "#efece0", "#6aa9dd", "#1d4e9c"] : RAMPA}},
      series: [{type: "heatmap", data: s.v.map(function (v, i) { return v == null ? null : [i, 0, v]; }).filter(Boolean), itemStyle: {borderWidth: 0}}]});
  }};
  V.serie.acum = {t: "Acumulado", ok: function (D) { return !!D.acumulable && D.series.length === 1 && D.x.length >= 4; }, f: function (D, t) {
    var s = D.series[0], c = s.c || PAL[0], acc = 0, cum = s.v.map(function (v) { acc += v || 0; return acc; });
    return base(t, {tooltip: ttp(t, {trigger: "axis", formatter: function (p) { var i = p[0].dataIndex; return esc(D.x[i]) + "<br>Acumulado: <b>" + fm(cum[i], 0) + "</b>" + unid(D) + "<br>En el periodo: " + fm(s.v[i] || 0, D.dec || 0); }}),
      grid: {left: 6, right: 44, top: 34, bottom: 6, containLabel: true}, xAxis: eX(t, {type: "category", data: D.x, boundaryGap: false}), yAxis: eY(t, {type: "value", name: "acumulado", nameTextStyle: {color: t.mut, fontSize: 11, align: "left"}}),
      series: [{type: "line", data: cum, showSymbol: false, lineStyle: {width: 3, color: c}, itemStyle: {color: c}, areaStyle: {color: {type: "linear", x: 0, y: 0, x2: 0, y2: 1, colorStops: [{offset: 0, color: rgba(c, .42)}, {offset: 1, color: rgba(c, .03)}]}}, endLabel: {show: true, color: t.ink, fontSize: 12, fontWeight: 700, formatter: function (p) { return fm(p.value, 0); }}}]});
  }};
  V.serie.banda = {t: "Con banda", ok: function (D) { return !!D.banda && D.series.length > Math.max(D.banda[0], D.banda[1]); }, f: function (D, t) {
    var lo = D.series[D.banda[0]], hi = D.series[D.banda[1]], q = D.series[0], c0 = q.c || PAL[0], bn = "Entre " + lo.n + " y " + hi.n;
    return base(t, {legend: {top: 0, textStyle: {color: t.mut, fontSize: 12}, data: [{name: q.n}, {name: lo.n}, {name: bn, icon: "roundRect"}]}, tooltip: ttp(t, {trigger: "axis", formatter: function (p) { var i = p[0].dataIndex; return esc(D.x[i]) + "<br><b style=\"color:" + c0 + "\">" + esc(q.n) + ": " + fm(q.v[i], D.dec || 0) + "</b>" + unid(D) + "<br>" + esc(lo.n) + ": " + fm(lo.v[i], D.dec || 0) + "<br>" + esc(hi.n) + ": " + fm(hi.v[i], D.dec || 0); }}),
      xAxis: eX(t, {type: "category", data: D.x, boundaryGap: false}), yAxis: eY(t, {type: "value", name: D.unidad || "", nameTextStyle: {color: t.mut, fontSize: 11, align: "left"}}),
      series: [{name: "_base", type: "line", data: lo.v, stack: "bd", symbol: "none", silent: true, lineStyle: {opacity: 0}, tooltip: {show: false}},
        {name: bn, type: "line", data: hi.v.map(function (h, i) { return h == null || lo.v[i] == null ? null : Math.max(0, h - lo.v[i]); }), stack: "bd", symbol: "none", silent: true, lineStyle: {opacity: 0}, itemStyle: {color: hi.c || "#c2455a"}, areaStyle: {color: hi.c || "#c2455a", opacity: .2}},
        {name: lo.n, type: "line", data: lo.v, symbol: "none", lineStyle: {type: "dashed", width: 1.7, color: lo.c || t.mut}, itemStyle: {color: lo.c || t.mut}},
        {name: q.n, type: "line", data: q.v, smooth: .22, showSymbol: false, lineStyle: {width: 3.2, color: c0}, itemStyle: {color: c0}, markLine: marcaHoy(D, t)}]});
  }};
  V.serie.nivel = {t: "Por nivel", ok: function (D) { return !!D.banda && D.series.length > Math.max(D.banda[0], D.banda[1]); }, f: function (D, t) {
    var lo = D.series[D.banda[0]], hi = D.series[D.banda[1]], q = D.series[0], CL = [["Bajo la mediana", "#4f8fd6"], ["Habitual", "#3fae7b"], ["Sobre el " + hi.n, "#d9482b"]], cs = [[], [], []];
    q.v.forEach(function (v, i) { var k = v == null ? -1 : v < lo.v[i] ? 0 : v < hi.v[i] ? 1 : 2; for (var j = 0; j < 3; j++) cs[j].push(j === k ? v : null); });
    return base(t, {legend: {top: 0, textStyle: {color: t.mut, fontSize: 12}}, tooltip: ttp(t, {trigger: "axis", axisPointer: {type: "shadow"}, valueFormatter: function (v) { return fm(v, D.dec || 0) + unid(D); }}),
      xAxis: eX(t, {type: "category", data: D.x}), yAxis: eY(t, {type: "value", name: D.unidad || "", nameTextStyle: {color: t.mut, fontSize: 11, align: "left"}}),
      series: CL.map(function (c, j) { return {type: "bar", name: c[0], stack: "n", data: cs[j], barMaxWidth: 20, itemStyle: {color: c[1], borderRadius: [3, 3, 0, 0]}, markLine: j === 0 ? marcaHoy(D, t) : undefined}; })});
  }};
  V.serie.palitos = {t: "Palitos", ok: function (D) { return D.x.length >= 2 && D.x.length <= 14 && D.series.length === 1; }, f: function (D, t) {
    var s = D.series[0], c = function (v) { return D.umbrales ? colorUm(v, D.umbrales, PAL[0]) : (s.c || PAL[0]); };
    return base(t, {grid: {left: 6, right: 20, top: 30, bottom: 6, containLabel: true}, tooltip: ttp(t, {trigger: "axis", valueFormatter: function (v) { return fm(v, D.dec || 0) + unid(D); }}),
      xAxis: eX(t, {type: "category", data: D.x}), yAxis: eY(t, {type: "value", scale: !!D.escala, name: D.unidad || "", nameTextStyle: {color: t.mut, fontSize: 11, align: "left"}}),
      series: [{type: "bar", barWidth: 3, silent: true, z: 1, data: s.v.map(function (v) { return {value: v, itemStyle: {color: mezcla(c(v), t.card, .35), borderRadius: 2}}; })},
        {type: "scatter", z: 3, symbolSize: 20, data: s.v.map(function (v) { return {value: v, itemStyle: {color: c(v), borderColor: t.card, borderWidth: 2}}; }), label: {show: true, position: "top", distance: 8, color: t.ink, fontSize: 12, fontWeight: 700, formatter: function (p) { return fm(p.value, D.dec || 0); }},
          markLine: D.ref && D.ref.length ? {silent: true, symbol: "none", data: D.ref.map(function (r) { return {yAxis: r.y, lineStyle: {color: r.c || t.mut, type: "dashed", opacity: .8}, label: {formatter: r.t, color: r.c || t.mut, fontSize: 11, position: "insideEndTop"}}; })} : undefined}]});
  }};

  /* medidor: arco de progreso */
  V.medidor.arco = {t: "Arco", f: function (D, t) {
    var b = bandaDe(D, D.v);
    return base(t, {series: [{type: "gauge", min: D.min, max: D.max, startAngle: 225, endAngle: -45, radius: "92%", center: ["50%", "56%"], pointer: {show: false}, axisTick: {show: false}, splitLine: {show: false}, axisLabel: {show: false},
      axisLine: {roundCap: true, lineStyle: {width: 20, color: [[1, t.dark ? "rgba(255,255,255,.09)" : "rgba(15,27,45,.09)"]]}}, progress: {show: true, roundCap: true, width: 20, itemStyle: {color: b.c}},
      title: {show: true, offsetCenter: [0, "26%"], color: b.c, fontSize: 14, fontWeight: 700}, detail: {valueAnimation: true, offsetCenter: [0, "-6%"], fontSize: 34, fontWeight: 760, color: t.ink, formatter: function (v) { return fm(v, D.dec || 0); }},
      data: [{value: D.v, name: b.t || ""}]},
      {type: "gauge", min: D.min, max: D.max, startAngle: 225, endAngle: -45, radius: "92%", center: ["50%", "56%"], pointer: {show: false}, axisLine: {show: false}, splitLine: {show: false}, axisTick: {show: false}, axisLabel: {show: true, distance: 30, color: t.mut, fontSize: 11, formatter: function (v) { return v === D.min || v === D.max ? fm(v, D.dec || 0) : ""; }}, splitNumber: 1, detail: {show: false}, title: {show: false}, data: [{value: D.v}]}]});
  }};

  /* rank: mapa por municipio · palitos · árbol */
  V.rank.lolli = {t: "Palitos", f: function (D, t) {
    var top = D.items.slice().sort(function (a, b) { return b.v - a.v; }).slice(0, 14), s = selDe(D), col = D.color || PAL[0];
    if (s && top.indexOf(s) < 0) top.push(s); top = top.reverse();
    return base(t, {grid: {left: 6, right: 54, top: 8, bottom: 6, containLabel: true}, tooltip: ttp(t, {trigger: "item", formatter: function (p) { return esc(p.data.n) + ": <b>" + fm(p.data.v, D.dec || 0) + "</b>" + unid(D); }}),
      xAxis: eX(t, {type: "value", splitLine: {lineStyle: {color: t.line, opacity: .7}}}), yAxis: eY(t, {type: "category", data: top.map(function (x) { return x.n; }), splitLine: {show: false}, axisLabel: {color: t.ink, fontSize: 12}}),
      series: [{type: "bar", barWidth: 3, silent: true, z: 1, data: top.map(function (x) { return {value: x.v, itemStyle: {color: x.sel ? "#e08a2e" : mezcla(col, t.card, .4), borderRadius: 2}}; })},
        {type: "scatter", z: 3, symbolSize: 16, data: top.map(function (x) { return {value: [x.v, x.n], n: x.n, v: x.v, itemStyle: {color: x.sel ? "#e08a2e" : col, borderColor: t.card, borderWidth: 2}}; }), label: {show: true, position: "right", distance: 9, color: t.ink, fontSize: 11.5, formatter: function (p) { return fm(p.data.v, D.dec || 0); }}}]});
  }};
  V.rank.arbol = {t: "Árbol", ok: function (D) { return D.items.length >= 3; }, f: function (D, t) {
    var it = D.items.filter(function (x) { return x.v > 0; }).sort(function (a, b) { return b.v - a.v; }).slice(0, 30), mx = it.length ? it[0].v : 1, col = D.color;
    return base(t, {tooltip: ttp(t, {formatter: function (p) { return esc(p.name) + ": <b>" + fm(p.value, D.dec || 0) + "</b>" + unid(D); }}),
      series: [{type: "treemap", roam: false, nodeClick: false, breadcrumb: {show: false}, top: 4, bottom: 4, left: 4, right: 4, itemStyle: {borderColor: t.card, borderWidth: 2, gapWidth: 2, borderRadius: 4},
        label: {fontSize: 12, fontWeight: 600, formatter: function (p) { return p.name + "\n" + fm(p.value, D.dec || 0); }},
        data: it.map(function (x) { var c = x.sel ? "#e08a2e" : (col ? secu(t, col, .25 + .75 * x.v / mx) : rampa(.12 + .8 * x.v / mx)); return {name: x.n, value: x.v, itemStyle: {color: c, borderColor: x.sel ? "#fff" : t.card, borderWidth: x.sel ? 3 : 2}, label: {color: sobre(c)}}; })}]});
  }};
  V.rank.mapa = {t: "Mapa", ok: function (D) { return !!(D.geo && D.geo.features && D.geo.features.length && D.todos && D.todos.length); }, f: function (D, t) {
    var nm = "igm-" + (D.geoId || "x"), col0 = D.color || "#3b82c4", nombre = {}, vals = D.todos.map(function (x) { return x.v; }), pos = vals.filter(function (v) { return v > 0; }).sort(function (a, b) { return a - b; }), sel = D.todos.filter(function (x) { return x.sel; })[0];
    if (!MAPAS[nm]) { echarts.registerMap(nm, D.geo); MAPAS[nm] = 1; }
    D.todos.forEach(function (x) { nombre[x.k] = x.n; });
    var K = Math.min(4, new Set(pos).size), edges = [], i, hayCero = vals.some(function (v) { return v <= 0; }), ent = (D.dec || 0) === 0;
    for (i = 1; i <= K; i++) edges.push(pos[Math.min(pos.length - 1, Math.ceil(pos.length * i / K) - 1)]);
    edges = edges.filter(function (c, j) { return j === 0 || c > edges[j - 1]; });
    var piezas = hayCero ? [{value: 0, label: D.cero || "Sin registros", color: t.dark ? "#2a3646" : "#e4eaf2"}] : [];
    edges.forEach(function (c, j) {
      var prev = j ? edges[j - 1] : null, lo = j ? (ent ? Math.floor(prev) + 1 : prev) : pos[0], et = (lo === c || (ent && lo >= c)) ? fm(c, D.dec || 0) : fm(lo, D.dec || 0) + "–" + fm(c, D.dec || 0), col = secu(t, col0, (j + 1) / edges.length);
      piezas.push(j ? {gt: prev, lte: c, label: et, color: col} : {gte: pos[0], lte: c, label: et, color: col});
    });
    var bb = D.bbox || [0, -16, 0, -16], asp = Math.cos(((bb[1] + bb[3]) / 2) * Math.PI / 180);
    return base(t, {tooltip: ttp(t, {trigger: "item", formatter: function (p) { return esc(nombre[p.name] || p.name) + ": <b>" + fm(p.value || 0, D.dec || 0) + "</b>" + unid(D); }}),
      visualMap: {type: "piecewise", pieces: piezas, orient: "vertical", right: 0, top: "middle", itemWidth: 14, itemHeight: 14, itemGap: 6, textStyle: {color: t.mut, fontSize: 11}, showLabel: true},
      series: [{type: "map", map: nm, roam: false, aspectScale: asp, left: 6, right: 100, top: 6, bottom: 6, label: {show: false}, itemStyle: {borderColor: t.card, borderWidth: .8, areaColor: t.dark ? "#2a3646" : "#e4eaf2"}, emphasis: {label: {show: false}, itemStyle: {areaColor: undefined, borderColor: t.ink, borderWidth: 1.5}},
        data: D.todos.map(function (x) { return {name: x.k, value: x.v}; })},
        sel ? {type: "map", map: nm, roam: false, silent: true, aspectScale: asp, left: 6, right: 100, top: 6, bottom: 6, label: {show: false}, itemStyle: {areaColor: "rgba(0,0,0,0)", borderColor: "rgba(0,0,0,0)"}, data: [{name: sel.k, value: sel.v, itemStyle: {areaColor: "rgba(0,0,0,0)", borderColor: "#e08a2e", borderWidth: 3}}]} : {type: "map", map: nm, silent: true, data: []}]});
  }};

  /* xy: cuadrantes */
  V.xy.cuadrantes = {t: "Cuadrantes", ok: function (D) { return D.pts.length >= 4; }, f: function (D, t) {
    var xs = D.pts.map(function (p) { return p.x; }), ys = D.pts.map(function (p) { return p.y; }), C = D.cuad || {}, cx = C.x != null ? C.x : quant(xs, .5), cy = C.y != null ? C.y : quant(ys, .5),
      px = (Math.max.apply(0, xs) - Math.min.apply(0, xs)) * .08 || 1, py = (Math.max.apply(0, ys) - Math.min.apply(0, ys)) * .08 || 1,
      x0 = C.x0 != null ? C.x0 : Math.min.apply(0, xs) - px, x1 = C.x1 != null ? C.x1 : Math.max.apply(0, xs) + px, y0 = C.y0 != null ? C.y0 : Math.min.apply(0, ys) - py, y1 = C.y1 != null ? C.y1 : Math.max.apply(0, ys) + py,
      nm = C.n || ["Ambas bajas", "Solo " + D.ey.toLowerCase() + " alta", "Solo " + D.ex.toLowerCase() + " alta", "Ambas altas"], mr = Math.max.apply(0, D.pts.map(function (p) { return p.r || 0; })) || 1, hay = D.pts.some(function (p) { return p.r; }),
      Q = [[x0, y0, cx, cy, "#2e9e5b", nm[0], "insideBottomLeft"], [x0, cy, cx, y1, "#e0a82e", nm[1], "insideTopLeft"], [cx, y0, x1, cy, "#e0a82e", nm[2], "insideBottomRight"], [cx, cy, x1, y1, "#d7263d", nm[3], "insideTopRight"]];
    function qc(p) { return Q[(p.y >= cy ? 1 : 0) + (p.x >= cx ? 2 : 0)][4]; }
    var top = D.pts.slice().sort(function (a, b) { return (b.x * b.y) - (a.x * a.y); }).slice(0, 4).map(function (p) { return p.n; });
    return base(t, {grid: {left: 10, right: 24, top: 34, bottom: 22, containLabel: true}, tooltip: ttp(t, {formatter: function (p) { return "<b>" + esc(p.name) + "</b><br>" + esc(D.ex) + ": " + fm(p.value[0], D.dec || 1) + "<br>" + esc(D.ey) + ": " + fm(p.value[1], D.dec || 1) + (hay ? "<br>" + esc(D.er || "tamaño") + ": " + fm(p.value[2], 0) : ""); }}),
      xAxis: eX(t, {type: "value", min: x0, max: x1, name: D.ex, nameLocation: "middle", nameGap: 26, nameTextStyle: {color: t.mut, fontSize: 12}, splitLine: {show: false}}), yAxis: eY(t, {type: "value", min: y0, max: y1, name: D.ey, nameTextStyle: {color: t.mut, fontSize: 12, align: "left"}, splitLine: {show: false}}),
      series: [{type: "scatter", data: D.pts.map(function (p) { return {value: [p.x, p.y, p.r || 0], name: p.n, itemStyle: p.sel ? {color: "#e08a2e", borderColor: "#fff", borderWidth: 2, opacity: 1} : {color: p.c || qc(p), opacity: .82, borderColor: t.card, borderWidth: 1}}; }),
        symbolSize: function (v) { return hay ? 9 + 24 * Math.sqrt((v[2] || 0) / mr) : 12; }, z: 4, label: {show: true, position: "right", color: t.ink, fontSize: 11, formatter: function (p) { return p.data.itemStyle.color === "#e08a2e" || top.indexOf(p.name) >= 0 ? p.name : ""; }},
        markArea: {silent: true, data: Q.map(function (q) { return [{xAxis: q[0], yAxis: q[1], itemStyle: {color: rgba(q[4], t.dark ? .13 : .09)}, label: {show: true, position: q[6], formatter: q[5], color: q[4], fontSize: 11, fontWeight: 700, distance: 6}}, {xAxis: q[2], yAxis: q[3]}]; })},
        markLine: {silent: true, symbol: "none", lineStyle: {color: t.mut, type: "dashed", opacity: .7}, label: {show: false}, data: [{xAxis: cx}, {yAxis: cy}]}}]});
  }};

  var ORD = {serie: ["linea", "barras", "area", "rayas", "calor", "acum"], cat: ["barras", "rosa", "rosca", "arbol", "waffle"], mes: ["rueda", "barras", "polar", "linea", "radar"], medidor: ["velocimetro", "arco", "barra", "termometro", "anillo"], rank: ["barras", "mapa", "lolli", "arbol", "caja", "hist"], xy: ["burbujas", "cuadrantes", "matriz", "barras"]};
  var IC = {
    linea: '<path d="M2 12l4-5 3 3 5-7"/><path d="M2 14h12" opacity=".4"/>', barras: '<path d="M3 14V8M7 14V3M11 14V6" stroke-width="2.6"/>', area: '<path d="M2 13V9l4-3 3 2 5-5v10z" fill="currentColor" opacity=".35"/><path d="M2 9l4-3 3 2 5-5"/>', calor: '<path d="M2 3h3v3H2zM6.5 3h3v3h-3zM11 3h3v3h-3zM2 8h3v3H2zM6.5 8h3v3h-3zM11 8h3v3h-3z" fill="currentColor" opacity=".55" stroke="none"/>',
    rosca: '<circle cx="8" cy="8" r="5" stroke-width="3.2"/>', arbol: '<path d="M2 2h7v7H2zM10 2h4v4h-4zM10 7h4v7h-4zM2 10h7v4H2z" fill="currentColor" opacity=".4"/>', radar: '<path d="M8 2l5.5 4-2 6.5h-7l-2-6.5z"/>', polar: '<path d="M8 8V2M8 8l5-2M8 8l3 5M8 8l-3 5M8 8l-5-2" stroke-width="2.4"/>',
    velocimetro: '<path d="M2.5 11a6 6 0 1 1 11 0"/><path d="M8 11l3-4" stroke-width="2"/>', barra: '<path d="M2 8h12" stroke-width="5" opacity=".5"/><path d="M9 4v8" stroke-width="2"/>', termometro: '<path d="M8 2v9"/><circle cx="8" cy="12" r="2.2" fill="currentColor"/>', anillo: '<circle cx="8" cy="8" r="5"/><path d="M8 3a5 5 0 0 1 5 5" stroke-width="3"/>',
    puntos: '<circle cx="3.5" cy="9" r="1.3" fill="currentColor"/><circle cx="7" cy="6" r="1.3" fill="currentColor"/><circle cx="10" cy="10" r="1.3" fill="currentColor"/><circle cx="13" cy="5" r="1.3" fill="currentColor"/>', caja: '<path d="M5 4h6v8H5zM3 8h2M11 8h2M8 4v8"/>', hist: '<path d="M2 14V9h3v5M6.5 14V3h3v11M11 14V7h3v7" stroke-width="1.6"/>',
    rosa: '<path d="M8 8V2.2A5.8 5.8 0 0 1 13.2 5.4z" fill="currentColor" opacity=".5"/><path d="M8 8l5.2-2.6A5.8 5.8 0 0 1 12 12z" fill="currentColor" opacity=".8"/><path d="M8 8L12 12A5.8 5.8 0 0 1 4 12z" fill="currentColor" opacity=".35"/><path d="M8 8L4 12A5.8 5.8 0 0 1 2.4 6z" fill="currentColor" opacity=".65"/>', lolli: '<path d="M2 4h7M2 8h4M2 12h9"/><circle cx="10" cy="4" r="1.7" fill="currentColor"/><circle cx="7" cy="8" r="1.7" fill="currentColor"/><circle cx="12.5" cy="12" r="1.7" fill="currentColor"/>',
    waffle: '<path d="M2.5 2.5h3v3h-3zM6.5 2.5h3v3h-3zM10.5 2.5h3v3h-3zM2.5 6.5h3v3h-3zM6.5 6.5h3v3h-3zM2.5 10.5h3v3h-3z" fill="currentColor" opacity=".6" stroke="none"/>', radial: '<path d="M8 2.5a5.5 5.5 0 1 1-5.5 5.5" stroke-width="2.2"/><path d="M8 5.5A2.5 2.5 0 1 1 5.5 8" stroke-width="2.2"/>', rueda: '<circle cx="8" cy="8" r="5.6"/><circle cx="8" cy="8" r="2"/><path d="M8 2.4v3.6M8 10v3.6M2.4 8H6M10 8h3.6"/>',
    rayas: '<path d="M3 3v10M6 3v10M9 3v10M12 3v10" stroke-width="2.2" opacity=".75"/>', acum: '<path d="M2 13.5h3.2V10H8.5V7h3V3h2.5"/>', banda: '<path d="M2 10.5l4-3 3 1.2 5-3.7v4.5l-5 3.3-3-1.2-4 3z" fill="currentColor" opacity=".3" stroke="none"/><path d="M2 9.5l4-2.4 3 1.2 5-3"/>', nivel: '<path d="M3 13V9M6 13V4M9 13V7M12 13V10" stroke-width="2.6"/>', palitos: '<path d="M4 13V8M8 13V4M12 13V9"/><circle cx="4" cy="7" r="1.6" fill="currentColor"/><circle cx="8" cy="3" r="1.6" fill="currentColor"/><circle cx="12" cy="8" r="1.6" fill="currentColor"/>',
    arco: '<path d="M3.2 12a6 6 0 1 1 9.6 0" stroke-width="2.6"/>', mapa: '<path d="M2 4l4-1.5 4 1.5 4-1.5v9.5l-4 1.5-4-1.5-4 1.5z"/><path d="M6 2.5V12M10 4v9.5" opacity=".6"/>', cuadrantes: '<path d="M2 2h12v12H2zM8 2v12M2 8h12" opacity=".7"/><circle cx="11" cy="5" r="1.6" fill="currentColor"/><circle cx="5" cy="10.5" r="1.2" fill="currentColor"/>', cronologia: '<path d="M2 2v12h12" opacity=".55"/><circle cx="5" cy="5" r="1.3" fill="currentColor"/><circle cx="8.5" cy="10" r="2.1" fill="currentColor"/><circle cx="12" cy="7" r="1.1" fill="currentColor"/>', apil: '<path d="M3 14V6M7 14V2M11 14V8" stroke-width="3"/><path d="M3 10v4M7 8v6M11 11v3" stroke-width="3" opacity=".45"/>',
    burbujas: '<circle cx="5" cy="10" r="2.5"/><circle cx="11" cy="6" r="3.2"/>', matriz: '<path d="M2 2h12v12H2zM6 2v12M10 2v12M2 6h12M2 10h12" opacity=".7"/>'
  };
  function icono(id) { return '<svg viewBox="0 0 16 16" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + (IC[id] || IC.barras) + '</svg>'; }

  function css() {
    if (document.getElementById("ig-css")) return;
    var s = document.createElement("style"); s.id = "ig-css";
    s.textContent = [
      ".ig{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px 16px 12px;min-width:0;display:flex;flex-direction:column;gap:8px}",
      ".ig-h{display:flex;gap:12px;align-items:flex-start;justify-content:space-between}",
      ".ig-tt h4{margin:0;font-size:15px;font-weight:720;line-height:1.25}.ig-tt p{margin:3px 0 0;font-size:12.5px;color:var(--mut);line-height:1.4}",
      ".ig-v{text-align:right;flex:none;max-width:42%}.ig-v b{display:block;font-size:25px;font-weight:760;line-height:1.05;color:var(--c,var(--ink))}.ig-v small{display:block;font-size:11.5px;color:var(--mut);margin-top:2px;line-height:1.25}",
      ".ig-m{display:flex;flex-wrap:wrap;gap:5px;align-items:center}.ig-m>span{font-size:11px;font-weight:700;letter-spacing:.05em;text-transform:uppercase;color:var(--mut);margin-right:2px}",
      ".ig-m button{display:inline-flex;align-items:center;gap:4px;height:28px;padding:0 9px;border-radius:999px;border:1px solid var(--line);background:transparent;color:var(--ink);font:600 12px/1 inherit;cursor:pointer}",
      ".ig-m button:hover{border-color:var(--brand2)}.ig-m button[aria-pressed=true]{background:var(--brand2);border-color:var(--brand2);color:#06182d}",
      ".ig-m button:focus-visible{outline:2px solid var(--brand2);outline-offset:2px}.ig-m i{font-style:normal}",
      ".ig-ic button:not([aria-pressed=true]){padding:0 8px}.ig-ic button:not([aria-pressed=true]) .ig-t{display:none}",
      ".ig-c{width:100%;min-width:0;min-height:230px;overflow:hidden;position:relative}",
      ".ig-l{margin:0;font-size:12.5px;line-height:1.45;color:var(--ink)}",
      ".ig-f{font-size:12px;color:var(--mut)}.ig-f summary{cursor:pointer;font-weight:650}.ig-f dl{margin:6px 0 0;display:grid;grid-template-columns:auto 1fr;gap:3px 10px}.ig-f dt{font-weight:700}.ig-f dd{margin:0}",
      ".ig-vacio{padding:26px 8px;text-align:center;color:var(--mut);font-size:13px}",
      ".ig-inf{padding:10px 12px 8px;gap:6px;break-inside:avoid}.ig-inf .ig-c{min-height:0}.ig-src{margin:0;font-size:11px;line-height:1.35;color:var(--mut)}",
      "@media print{.ig-m{display:none}.ig{break-inside:avoid}}"
    ].join("\n");
    document.head.appendChild(s);
  }

  function vistasDe(spec) {
    var ids = (spec.vistas || ORD[spec.forma] || []).slice(), tabla = V[spec.forma] || {}, out = [];
    ids.forEach(function (id) { var v = (spec.extra && spec.extra[id]) || tabla[id]; if (!v) return; if (v.ok && !v.ok(spec.datos)) return; out.push({id: id, t: v.t, f: v.f}); });
    if (spec.extra) Object.keys(spec.extra).forEach(function (id) { if (ids.indexOf(id) < 0) out.push({id: id, t: spec.extra[id].t, f: spec.extra[id].f}); });
    return out;
  }
  var RO = null, IO = null;
  function obsRO() {   /* ajusta cada gráfico cuando cambia el ancho de su tarjeta (ventana, menú lateral, cuadrícula, secciones que se abren) */
    if (RO || !window.ResizeObserver) return RO;
    RO = new ResizeObserver(function (es) {
      es.forEach(function (e) {
        ACT.forEach(function (a) {
          if (a.cont !== e.target) return;
          var w = e.target.clientWidth, h = e.target.clientHeight;
          if (Math.abs(w - (a.w || 0)) < 2 && Math.abs(h - (a.h || 0)) < 2) return;
          a.w = w; a.h = h; try { a.c.resize(); } catch (x) {}
        });
      });
    });
    return RO;
  }
  function obsIO() {   /* dibujo diferido: un gráfico nace cuando su tarjeta entra (o está por entrar) en pantalla */
    if (IO || !window.IntersectionObserver) return IO;
    IO = new IntersectionObserver(function (es) {
      es.forEach(function (e) { if (e.isIntersecting) { IO.unobserve(e.target); if (e.target.__igGo) e.target.__igGo(); } });
    }, {rootMargin: "320px 0px"});
    return IO;
  }
  function todos() {   /* fuerza el dibujo de los gráficos pendientes (impresión, informes) */
    [].forEach.call(document.querySelectorAll(".ig-c"), function (c) { if (c.__igGo) c.__igGo(); });
    ACT.forEach(function (a) { try { a.c.resize(); } catch (e) {} });
  }
  function guarda(k, v) { try { localStorage.setItem("sala:iv:" + k, v); } catch (e) {} }
  function lee(k) { try { return localStorage.getItem("sala:iv:" + k); } catch (e) { return null; } }

  /* Dibuja un indicador dentro de host (un elemento). spec: {id,t,sub,forma,datos,vistas?,extra?,valor?:{v,t,c},lectura?,meta?:{def,fuente,periodo,unidad,limite},alto?} */
  function tarjeta(host, spec, opts) {
    css(); opts = opts || {}; var inf = !!opts.informe;
    var vs = vistasDe(spec), el = document.createElement("section"); el.className = "ig" + (inf ? " ig-inf" : "") + (opts.ancha ? " ig-w" : ""); el.id = "ig-" + spec.id; el.setAttribute("data-ig", spec.id);
    var val = spec.valor ? '<div class="ig-v"' + (spec.valor.c ? ' style="--c:' + esc(spec.valor.c) + '"' : "") + '><b>' + esc(spec.valor.v) + '</b><small>' + esc(spec.valor.t || "") + '</small></div>' : "";
    var meta = spec.meta && inf ? '<p class="ig-src">Fuente: ' + esc(spec.meta.fuente || "") + (spec.meta.periodo ? " · " + esc(spec.meta.periodo) : "") + '</p>' : spec.meta ? '<details class="ig-f"><summary>Fuente y método</summary><dl>' + [["Definición", spec.meta.def], ["Fuente", spec.meta.fuente], ["Periodo", spec.meta.periodo], ["Unidad", spec.meta.unidad], ["Límites", spec.meta.limite]].filter(function (x) { return x[1]; }).map(function (x) { return "<dt>" + x[0] + "</dt><dd>" + esc(x[1]) + "</dd>"; }).join("") + '</dl></details>' : "";
    el.innerHTML = '<div class="ig-h"><div class="ig-tt"><h4>' + esc(spec.t) + '</h4>' + (spec.sub ? '<p>' + esc(spec.sub) + '</p>' : "") + '</div>' + val + '</div>' +
      (vs.length > 1 && !inf ? '<div class="ig-m' + (vs.length > 4 ? ' ig-ic' : '') + '" role="group" aria-label="Forma de ver este indicador: ' + esc(spec.t) + '"><span>Ver como</span>' + vs.map(function (v) { return '<button type="button" data-v="' + v.id + '" aria-pressed="false" title="' + esc(v.t) + '" aria-label="' + esc(v.t) + '">' + icono(v.id) + '<i class="ig-t">' + esc(v.t) + '</i></button>'; }).join("") + '</div>' : "") +
      '<div class="ig-c" role="img" aria-label="' + esc(spec.t + (spec.sub ? ". " + spec.sub : "")) + '" style="height:' + (spec.alto || 260) + 'px"></div>' + (spec.lectura ? '<p class="ig-l">' + esc(spec.lectura) + '</p>' : "") + meta;
    host.appendChild(el);
    var cont = el.querySelector(".ig-c"), actual = null, hecho = false, inst = {el: el, spec: spec, vistas: vs.map(function (v) { return v.id; })};
    function ver(id) {
      hecho = true; cont.__igGo = null;
      var v = vs.filter(function (x) { return x.id === id; })[0] || vs[0]; if (!v) { cont.innerHTML = '<p class="ig-vacio">Sin datos suficientes para este indicador.</p>'; return; }
      actual = v.id; inst.actual = v.id;
      [].forEach.call(el.querySelectorAll(".ig-m button"), function (b) { b.setAttribute("aria-pressed", b.getAttribute("data-v") === v.id ? "true" : "false"); });
      try { var old = echarts.getInstanceByDom(cont); if (old) old.dispose(); } catch (e) {}
      ACT = ACT.filter(function (a) { return a.cont !== cont; });
      var c = echarts.init(cont, null, {renderer: inf ? "svg" : "canvas"}); c.setOption(v.f(spec.datos, tk())); ACT.push({cont: cont, c: c, f: v.f, D: spec.datos, w: cont.clientWidth, h: cont.clientHeight});
      var ro = obsRO(); if (ro) ro.observe(cont);
    }
    [].forEach.call(el.querySelectorAll(".ig-m button"), function (b) { b.onclick = function () { var id = b.getAttribute("data-v"); guarda(spec.id, id); ver(id); }; });
    /* El gráfico se dibuja solo cuando su tarjeta es visible y ya tiene su ancho definitivo (la cuadrícula termina de acomodarse después de insertar las tarjetas);
       así no nacen decenas de gráficos de golpe con un tamaño provisional y se ahorra trabajo en páginas largas. */
    function arranca() { if (hecho || !cont.isConnected) return; var pref = lee(spec.id); ver(pref && vs.some(function (x) { return x.id === pref; }) ? pref : (vs[0] && vs[0].id)); }
    cont.__igGo = arranca;
    if (inf) arranca(); else { var io = obsIO(); if (io) io.observe(cont); else window.requestAnimationFrame(arranca); }
    inst.ver = ver; inst.arranca = arranca; return inst;
  }
  function limpiar(host) {
    [].forEach.call(host.querySelectorAll(".ig-c"), function (c) { c.__igGo = null; try { if (IO) IO.unobserve(c); if (RO) RO.unobserve(c); } catch (e) {} });
    ACT = ACT.filter(function (a) { if (host.contains(a.cont)) { try { a.c.dispose(); } catch (e) {} return false; } return true; });
  }
  function redibuja() { ACT.forEach(function (a) { try { a.c.setOption(a.f(a.D, tk()), true); } catch (e) {} }); }
  window.addEventListener("beforeprint", todos);
  window.addEventListener("resize", function () { ACT.forEach(function (a) { try { a.c.resize(); } catch (e) {} }); });
  try { new MutationObserver(redibuja).observe(document.documentElement, {attributes: true, attributeFilter: ["data-theme"]}); } catch (e) {}

  return {H: {base: base, eX: eX, eY: eY, ttp: ttp, rampa: rampa, RAMPA: RAMPA, mezcla: mezcla, rgba: rgba, sobre: sobre, secu: secu, leyV: leyV}, tarjeta: tarjeta, limpiar: limpiar, redibuja: redibuja, todos: todos, V: V, ORD: ORD, fm: fm, esc: esc, PAL: PAL, MESES: MESES, quant: quant, activos: function () { return ACT.length; }};
})();
