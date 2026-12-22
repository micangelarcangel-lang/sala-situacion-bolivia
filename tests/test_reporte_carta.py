# -*- coding: utf-8 -*-
"""Reporte PDF «a la carta» (docs/reporter.js): el usuario elige amenazas y partes (con/sin mapa, antecedentes, indicadores…)
y la hoja A4 trae SOLO lo elegido. Estas pruebas cuidan: la dirección (URL) del reporte, que panel y hoja compartan una sola definición,
que el panel no choque con estilos de las páginas, que lo que se ve en pantalla coincida con lo que se imprime (ancho, saltos de página,
gráficos que no se cortan) y, si hay navegador disponible, el recorrido completo en un Chromium real.
Se ejecutan con «python -m unittest» (como en GitHub Actions) y también con pytest."""
import functools
import json
import os
import re
import shutil
import subprocess
import threading
import unittest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(RAIZ, "docs")
NODE = shutil.which("node")
TODAS = ["res", "mapa", "his", "ind", "act", "met"]


def _leer(n):
    with open(os.path.join(DOCS, n), encoding="utf-8") as f:
        return f.read()


def _rt(expr):
    """Evalúa una expresión JS sobre el módulo RT (parse/url/dicho no tocan el DOM) y devuelve su JSON."""
    prueba = "const RT = require(%s); console.log(JSON.stringify(%s));" % (json.dumps(os.path.join(DOCS, "reporter.js")), expr)
    out = subprocess.run([NODE, "-e", prueba], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr[-600:]
    return json.loads(out.stdout.strip().splitlines()[-1])


# ───────────── dirección del reporte ─────────────
@unittest.skipUnless(NODE, "node no disponible")
class Direccion(unittest.TestCase):
    def test_sin_partes_elegidas_el_reporte_las_incluye_todas_en_orden(self):
        o = _rt('RT.parse("terr=1&dep=La%20Paz")')
        self.assertEqual(o["sec"], TODAS)
        self.assertEqual((o["hz"], o["per"], o["d"], o["mn"]), ([], "30", "La Paz", ""))

    def test_el_ejemplo_del_usuario_granizo_con_mapa_y_antecedentes_sin_indicadores(self):
        o = _rt('RT.parse("terr=1&dep=La%20Paz&sec=mapa,his&hz=granizo&per=30")')
        self.assertEqual(o["sec"], ["mapa", "his"])
        self.assertEqual(o["hz"], ["granizo"])

    def test_se_descarta_lo_desconocido_lo_repetido_y_se_normaliza(self):
        o = _rt('RT.parse("dep=Beni&sec=his,zzz,mapa,his&hz=granizo,xx,ri,granizo&per=999&tit=%20%20Mi%20%20%20reporte%20&nota=%20hola%20", ["ri","granizo","helada"])')
        self.assertEqual(o["sec"], ["mapa", "his"], "las partes salen en el orden del reporte, sin repetir ni desconocidas")
        self.assertEqual(o["hz"], ["granizo", "ri"], "se descartan amenazas desconocidas y repetidas")
        self.assertEqual(o["per"], "30", "un período inválido vuelve al valor por defecto")
        self.assertEqual((o["tit"], o["nota"]), ("Mi reporte", "hola"))
        self.assertEqual(_rt('RT.parse("sec=nada,otra").sec'), TODAS, "si ninguna parte es válida se incluyen todas")
        for p in ("7", "30", "90", "365"):
            self.assertEqual(_rt('RT.parse("per=%s").per' % p), p)

    def test_titulo_y_nota_tienen_limite(self):
        o = _rt('RT.parse("tit=" + "a".repeat(500) + "&nota=" + "b".repeat(2000))')
        self.assertEqual((len(o["tit"]), len(o["nota"])), (120, 600))

    def test_la_direccion_va_y_vuelve_sin_perder_nada(self):
        o = _rt('(() => { const o = {d: "Santa Cruz", mn: "Pailón", sec: ["mapa","his","met"], hz: ["ri","granizo"], per: "90", tit: "Ñandú & «prueba» = 1", nota: "línea 1; línea 2, ¿ok?"};'
                'const u = RT.url(o); return {u: u, back: RT.parse(u.split("?")[1]), o: o}; })()')
        self.assertTrue(o["u"].startswith("reporte.html?terr=1&dep=Santa%20Cruz&mun=Pail%C3%B3n&sec=mapa,his,met&hz=ri,granizo&per=90"), o["u"])
        self.assertEqual(o["back"], o["o"])

    def test_la_direccion_omite_lo_que_no_se_pidio(self):
        u = _rt('RT.url({d: "La Paz", mn: "", sec: ["res"], hz: [], per: "30", tit: "", nota: ""})')
        self.assertTrue(u.startswith("reporte.html?terr=1&dep=La%20Paz&sec=res&hz=&per=30"), u)
        for k in ("tit=", "nota=", "mun="):
            self.assertNotIn(k, u)

    def test_dicho_enumera_lo_que_incluye_y_lo_que_no(self):
        d = _rt('RT.dicho({sec: ["mapa","his"], hz: ["granizo","zz"]}, {granizo: "Granizo, tormentas y vientos fuertes"})')
        self.assertEqual(d["amenazas"], ["Granizo, tormentas y vientos fuertes", "zz"], "una amenaza sin nombre conocido se muestra con su clave")
        self.assertEqual(d["incluye"], ["mapa", "antecedentes históricos"])
        self.assertEqual(len(d["incluye"]) + len(d["excluye"]), len(TODAS))
        self.assertIn("indicadores", d["excluye"])

    def test_partes_periodos_y_atajos_son_coherentes(self):
        partes = _rt("RT.PARTES.map(p => p[0])")
        self.assertEqual(partes, TODAS)
        for nombre, claves in _rt("RT.PRESETS"):
            self.assertTrue(claves and all(k in partes for k in claves), "el atajo «%s» usa una parte que no existe" % nombre)
        self.assertEqual([p[0] for p in _rt("RT.PERS")], ["7", "30", "90", "365"])


# ───────────── una sola definición y sin choques ─────────────
class Coherencia(unittest.TestCase):
    def test_panel_y_hoja_se_cargan_en_el_orden_correcto(self):
        for pag in ("departamento.html", "municipio.html"):
            h = _leer(pag)
            orden = [h.find(s) for s in ("territorio.js", "perfilr.js", "reporter.js")]
            self.assertTrue(all(i > 0 for i in orden) and orden == sorted(orden), "%s: reporter.js debe cargarse después de territorio.js y perfilr.js" % pag)
            self.assertTrue(re.search(r'<script (?:defer )?src="reporter\.js\?v=[0-9a-f]+', h), "%s: reporter.js sin versión (?v=) — ejecute marca.py" % pag)
        r = _leer("reporte.html")
        pos = {s: r.find(s) for s in ("territorio.js", "indgraf.js", "perfilr.js", "reporter.js")}
        self.assertTrue(all(i > 0 for i in pos.values()), pos)
        self.assertTrue(pos["reporter.js"] > max(pos["territorio.js"], pos["indgraf.js"], pos["perfilr.js"]), "reporte.html debe cargar reporter.js al final")
        self.assertTrue('P.get("terr")' in r and "RT.render(" in r, "reporte.html debe despachar el reporte territorial con RT.render")

    def test_la_ficha_usa_el_panel_y_expone_lo_que_la_hoja_necesita(self):
        t = _leer("territorio.js")
        self.assertTrue('id="rtHost"' in t and "RT.panel(" in t)
        self.assertTrue("svgMapa" in t and "fichaSpecs" in t, "TERR.api debe exponer svgMapa y fichaSpecs")
        exp = re.search(r"return\s*\{([^}]*)\};\s*\}\)\(\);?\s*$", _leer("perfilr.js"))
        self.assertTrue(exp, "no se encontró la exportación de PRF (return {…} al final del módulo)")
        for k in ("perfil", "indicadores", "recs", "why", "dest", "HZ"):
            self.assertTrue(re.search(r"\b%s\b" % k, exp.group(1)), "PRF debe exportar «%s»" % k)

    def test_la_clase_del_panel_no_choca_con_estilos_de_las_paginas(self):
        """Error visto: la clase «rt» ya existía en departamento/municipio (barra de 10 px con overflow oculto) y el panel quedaba de 34 px."""
        js = _leer("reporter.js")
        self.assertIn('class="card noimp rtp"', js)
        clases = {c for v in re.findall(r'class="([^"]*)"', js) for c in v.split()}
        self.assertNotIn("rt", clases, "ninguna clase del panel puede llamarse «rt»")
        for pag in ("departamento.html", "municipio.html"):
            ya = re.findall(r"\.(rtp|rt-[a-z]+)\s*\{", _leer(pag))
            self.assertEqual(ya, [], "%s ya define %s: chocaría con el panel" % (pag, ya))

    def test_un_solo_boton_para_generar_el_reporte(self):
        js = _leer("reporter.js")
        self.assertEqual(js.count('id="rpGo"'), 1, "el panel debe tener un único botón de generar (sin duplicados con la misma función)")
        self.assertEqual(js.count('name="rtm"'), 2, "dos modos: reporte por defecto y «Armar mi reporte»")

    def test_el_reporte_por_defecto_conserva_su_direccion_anterior(self):
        self.assertTrue(re.search(r"reporte\.html\?dep=", _leer("reporter.js")), "el reporte por defecto debe seguir usando reporte.html?dep=…&per=…")


# ───────────── lo que se ve = lo que se imprime ─────────────
class Impresion(unittest.TestCase):
    def test_el_ancho_de_la_hoja_en_pantalla_es_el_de_la_impresion(self):
        """Error visto: los gráficos (SVG de tamaño fijo) se dibujaban con el ancho de pantalla y al imprimir sobraban en el borde derecho."""
        h = _leer("reporte.html")
        pad = re.search(r"\.hoja\{[^}]*padding:\s*(\d+)mm\s+(\d+)mm\s+(\d+)mm", h)
        pag = re.search(r"@page\{[^}]*margin:\s*(\d+)mm", h)
        self.assertTrue(pad and pag, "faltan el relleno de .hoja o el margen de @page")
        self.assertEqual(int(pad.group(2)), int(pag.group(1)), "el relleno lateral de la hoja en pantalla debe igualar el margen de @page")
        self.assertIn("210mm", h)

    def test_los_saltos_de_pagina_no_dejan_titulos_huerfanos_ni_mapas_partidos(self):
        h = _leer("reporte.html")
        imp = h[h.index("@media print"):]
        self.assertTrue(re.search(r"h2,h3\.hzh,\.pq\{break-after:avoid\}", imp), "los títulos deben ir con lo que sigue")
        self.assertTrue(re.search(r"\.mapu\{break-inside:avoid\}", imp), "cada mapa va completo con su nota")
        self.assertIn("break-inside:avoid", _leer("indgraf.js"), "las tarjetas de indicador no se parten entre páginas")

    def test_las_tarjetas_anchas_nacen_con_su_ancho_definitivo(self):
        """Las tarjetas anchas (series, ranking, dispersión) deben tener su clase ANTES de dibujar el gráfico, no después."""
        js, ig = _leer("reporter.js"), _leer("indgraf.js")
        self.assertNotIn('classList.add("ig-w")', js, "agregar ig-w después de dibujar deja el gráfico con el ancho de una tarjeta angosta")
        self.assertTrue(re.search(r"ancha:\s*!!sp\.ancha", js))
        self.assertIn('opts.ancha ? " ig-w" : ""', ig)

    def test_los_mapas_del_reporte_llevan_leyenda_html_y_no_dentro_del_dibujo(self):
        js, t = _leer("reporter.js"), _leer("territorio.js")
        self.assertTrue(js.count("sinLey: true") >= 2 and "cfg.sinLey" in t, "la leyenda dentro del SVG queda de 5 px al imprimir: debe ser HTML")
        self.assertTrue("disp: DISP" in js or "disp:DISP" in js)
        self.assertTrue(re.search(r"cfg\.disp", t), "las etiquetas del mapa deben escalarse al tamaño con que se imprime")

    def test_el_texto_del_reporte_respeta_el_minimo_de_11_px(self):
        for n in ("reporter.js", "reporte.html"):
            for px in re.findall(r"font-size:\s*(\d+(?:\.\d+)?)px", _leer(n)):
                self.assertGreaterEqual(float(px), 11, "tamaño de letra menor a 11 px en %s (%s px)" % (n, px))


# ───────────── recorrido real en un navegador (si hay) ─────────────
class _Quieto(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Navegador(unittest.TestCase):
    """Chromium real (Playwright) contra docs/ servido en local. Sin Playwright o sin Chromium se omite (en GitHub Actions no corre)."""

    @classmethod
    def setUpClass(cls):
        try:
            from playwright.sync_api import sync_playwright
        except Exception:
            raise unittest.SkipTest("playwright no instalado")
        cls._pw = sync_playwright().start()
        try:
            cls._nav = cls._pw.chromium.launch(args=["--no-sandbox"])
        except Exception as e:
            cls._pw.stop()
            raise unittest.SkipTest("no hay Chromium: %s" % str(e)[:80])
        cls._srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Quieto, directory=DOCS))
        threading.Thread(target=cls._srv.serve_forever, daemon=True).start()
        cls.sitio = "http://127.0.0.1:%d/" % cls._srv.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls._srv.shutdown()
        cls._srv.server_close()
        cls._nav.close()
        cls._pw.stop()

    def _abre(self, ruta, espera):
        ctx = self._nav.new_context(viewport={"width": 1280, "height": 1000})
        self.addCleanup(ctx.close)
        pg = ctx.new_page()
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)[:200]))
        pg.goto(self.sitio + ruta, wait_until="domcontentloaded")
        pg.wait_for_selector(espera, timeout=90000, state="attached")
        pg.wait_for_timeout(800)
        return pg, errores

    def test_reporte_de_granizo_con_mapa_y_antecedentes_sin_indicadores(self):
        pg, errores = self._abre("reporte.html?terr=1&dep=La%20Paz&sec=mapa,his&hz=granizo&per=30", "body[data-rt=listo]")
        self.assertEqual(errores, [])
        h2 = [t.strip().lower() for t in pg.eval_on_selector_all(".hoja h2", "els => els.map(e => e.textContent)")]
        self.assertTrue(len(h2) == 2 and h2[0].startswith("1. mapa") and h2[1].startswith("2. antecedentes"), h2)
        self.assertEqual(pg.locator(".mapg").count(), 1, "un mapa (granizo) y ninguno del riesgo integrado")
        self.assertEqual(pg.locator("section.ig").count(), 3, "meses, tipos y años; sin indicadores ni resumen")
        texto = pg.inner_text(".hoja")
        self.assertNotIn("Resumen del territorio", texto)
        self.assertNotIn("Situación actual", texto)
        # ningún gráfico se sale de su tarjeta y la hoja mide lo mismo que al imprimir (186 mm ≈ 703 px)
        malos = pg.evaluate("""() => [].filter.call(document.querySelectorAll('.ig'), c => {
            const s = c.querySelector('.ig-c svg'); if (!s) return true;
            return s.getBoundingClientRect().width > c.querySelector('.ig-c').clientWidth + 1; }).map(c => c.id)""")
        self.assertEqual(malos, [], "gráficos más anchos que su tarjeta")
        ancho = pg.evaluate("""() => { const h = document.querySelector('.hoja'), cs = getComputedStyle(h);
            return h.getBoundingClientRect().width - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight); }""")
        self.assertLessEqual(abs(ancho - 186 * 96 / 25.4), 1.5, ancho)

    def test_panel_de_reporte_en_la_ficha_del_departamento(self):
        pg, errores = self._abre("departamento.html?d=La%20Paz", "#rtPanel")
        self.assertGreater(pg.locator("#rtPanel").bounding_box()["height"], 200, "el panel no debe quedar colapsado")
        self.assertEqual(pg.get_attribute("#rpGo", "href"), "reporte.html?dep=La%20Paz&per=30", "por defecto: el reporte de siempre")
        pg.click("input[name=rtm][value=arm]")
        pg.click("[data-q=none]")
        pg.check("input[data-hz=granizo]")
        pg.click("[data-p='1']")                    # «Mapa y antecedentes» = mapa, antecedentes y fuentes
        pg.uncheck("input[data-sec=met]")
        self.assertEqual(pg.get_attribute("#rpGo", "href"), "reporte.html?terr=1&dep=La%20Paz&sec=mapa,his&hz=granizo&per=30")
        resumen = pg.inner_text("#rtSum").lower()
        for palabra in ("granizo", "mapa", "indicadores"):
            self.assertIn(palabra, resumen)
        for k in TODAS:                              # sin ninguna parte no se puede generar
            if pg.is_checked("input[data-sec=%s]" % k):
                pg.uncheck("input[data-sec=%s]" % k)
        self.assertIn("dis", pg.get_attribute("#rpGo", "class").split())
        self.assertEqual(errores, [])


if __name__ == "__main__":
    unittest.main()
